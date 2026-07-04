"""Agent decision-making using Cerebras Llama 3.3 70B.

Cerebras uses the OpenAI-compatible API — same interface as Groq.
Two API keys supported (CEREBRAS_API_KEY, CEREBRAS_API_KEY_2) for rate limit headroom.
Free tier: very generous daily limits, fast inference.
"""

from __future__ import annotations
import logging
import os
import re
import time
import threading

logger = logging.getLogger(__name__)

MODEL = "llama-3.3-70b"
MAX_TOKENS = 400
TEMPERATURE = 0.8

# Rate limiter: max 28 RPM per key (leaving headroom under the 30 RPM limit)
RPM_LIMIT = 28
_lock = threading.Lock()
_call_times: dict[str, list[float]] = {"1": [], "2": []}


def _rate_limit(key_slot: str):
    """Block if we've made >= RPM_LIMIT calls in the last 60s."""
    with _lock:
        now = time.time()
        window = [t for t in _call_times[key_slot] if now - t < 60]
        if len(window) >= RPM_LIMIT:
            wait = 60 - (now - window[0]) + 0.5
            logger.info("Rate limit pause %.1fs for key%s", wait, key_slot)
            time.sleep(wait)
            window = [t for t in _call_times[key_slot] if time.time() - t < 60]
        _call_times[key_slot] = window + [time.time()]


_clients: dict[str, object] = {}

def _get_client(key_slot: str = "1"):
    if key_slot not in _clients:
        from openai import OpenAI
        env_var = "CEREBRAS_API_KEY" if key_slot == "1" else "CEREBRAS_API_KEY_2"
        api_key = os.getenv(env_var) or os.getenv("CEREBRAS_API_KEY")
        if not api_key:
            raise ValueError(f"{env_var} not set in environment")
        _clients[key_slot] = OpenAI(
            api_key=api_key,
            base_url="https://api.cerebras.ai/v1",
        )
    return _clients[key_slot]


def build_prompt(persona: dict, event: dict, portfolio_summary: dict,
                 group_messages: list[dict], orve_data: dict | None) -> str:

    positions_str = ""
    if portfolio_summary.get("positions"):
        lines = []
        for sym, pos in portfolio_summary["positions"].items():
            lines.append(
                f"  {sym}: {pos['shares']:.1f} shares @ ₹{pos['avg_price']:.0f} "
                f"(now ₹{pos['current_price']:.0f}, {pos['pnl_pct']:+.1f}%)"
            )
        positions_str = "Current holdings:\n" + "\n".join(lines)
    else:
        positions_str = "No positions held."

    group_str = ""
    if group_messages:
        lines = [f"  {m['sender'].capitalize()}: \"{m['content']}\"" for m in group_messages[-3:]]
        group_str = "Friend group chat today:\n" + "\n".join(lines)

    orve_str = ""
    if orve_data:
        flags = ""
        if orve_data.get("red_flags"):
            flags += "\n  Red flags: " + "; ".join(orve_data["red_flags"][:3])
        if orve_data.get("green_flags"):
            flags += "\n  Green flags: " + "; ".join(orve_data["green_flags"][:3])
        orve_str = (
            f"\nORVE Terminal shows for {orve_data.get('ticker', '')}:\n"
            f"  Score: {orve_data.get('orve_score', '?')}/100\n"
            f"  Verdict: {orve_data.get('verdict', '?')}\n"
            f"  Margin of Safety: {orve_data.get('margin_of_safety_pct', '?')}%\n"
            f"  Thesis: {orve_data.get('thesis', '')[:200]}"
            f"{flags}"
        )

    prompt = f"""You are {persona['name']}, {persona['age']} years old from {persona['city']}.

Background: {persona['backstory']}

Your personality: {persona['personality']}

Your investing style: {persona['investing_behavior']}

Portfolio: ₹{portfolio_summary['cash']:,.0f} cash | Total value: ₹{portfolio_summary['total']:,.0f}
{positions_str}

{group_str}

{orve_str}

Today's market event: {event.get('description', event.get('type', ''))}
Event type: {event['type']}
Stock involved: {event.get('stock', 'N/A')}
Date: {event['day']}

Stay completely in character. Make a realistic decision this person would actually make.

Reply in EXACTLY this format — no extra text:
DECISION: BUY or SELL or HOLD or IGNORE
STOCK: (ticker symbol, or NONE)
AMOUNT: (₹ amount as integer, or 0)
REASONING: (1-2 sentences in your character's voice — be specific and emotional)
MESSAGE_TO_GROUP: (WhatsApp message to share with friends, or NONE)
ORVE_CHECKED: YES or NO"""

    return prompt


def parse_response(text: str) -> dict:
    result = {
        "decision": "IGNORE",
        "stock": None,
        "amount": 0,
        "reasoning": "",
        "message_to_group": None,
        "orve_checked": False,
    }
    for line in text.strip().split("\n"):
        line = line.strip()
        if line.startswith("DECISION:"):
            val = line.split(":", 1)[1].strip().upper()
            if val in ("BUY", "SELL", "HOLD", "IGNORE"):
                result["decision"] = val
        elif line.startswith("STOCK:"):
            val = line.split(":", 1)[1].strip()
            result["stock"] = val if val and val.upper() != "NONE" else None
        elif line.startswith("AMOUNT:"):
            val = line.split(":", 1)[1].strip()
            nums = re.findall(r"\d+", val.replace(",", ""))
            result["amount"] = int(nums[0]) if nums else 0
        elif line.startswith("REASONING:"):
            result["reasoning"] = line.split(":", 1)[1].strip()
        elif line.startswith("MESSAGE_TO_GROUP:"):
            val = line.split(":", 1)[1].strip()
            result["message_to_group"] = val if val and val.upper() != "NONE" else None
        elif line.startswith("ORVE_CHECKED:"):
            result["orve_checked"] = "YES" in line.upper()
    return result


def decide(persona: dict, event: dict, portfolio_summary: dict,
           group_messages: list[dict], orve_data: dict | None,
           retries: int = 2, key_slot: str = "1") -> dict:
    """Call Cerebras and return a parsed decision dict."""
    prompt = build_prompt(persona, event, portfolio_summary, group_messages, orve_data)

    for attempt in range(retries + 1):
        try:
            _rate_limit(key_slot)
            client = _get_client(key_slot)
            response = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=MAX_TOKENS,
                temperature=TEMPERATURE,
            )
            text = response.choices[0].message.content
            result = parse_response(text)
            result["raw"] = text
            return result
        except Exception as e:
            err = str(e)
            if "429" in err or "quota" in err.lower() or "rate" in err.lower():
                wait = 65 * (attempt + 1)
                logger.warning("Cerebras rate limit key%s, waiting %ds", key_slot, wait)
                time.sleep(wait)
            elif attempt < retries:
                time.sleep(2 ** attempt)
            else:
                logger.warning("Cerebras call failed for %s: %s", persona["name"], e)
                return {
                    "decision": "IGNORE", "stock": None, "amount": 0,
                    "reasoning": "Could not process event.", "message_to_group": None,
                    "orve_checked": False, "raw": str(e),
                }
