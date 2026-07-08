"""You-vs-the-model scorecard (ORVE Engine premium feature #8).

Closes the Journal loop. Every logged decision carries the *model's* verdict at
the time (BUY / WATCH / AVOID) and the user's own action (BUY / SELL / WATCH).
When they disagree, the user "overrode" the model. Using the latest known price
we can grade, descriptively and in hindsight, whether the override paid off:

  "You overrode the model 6 times. It would have been right 4 of those —
   the overrides cost about ₹18,000 versus following the model."

Strictly descriptive / past-tense (SEBI-safe): it grades decisions already made,
never says buy/sell. All rupee figures are hindsight arithmetic on prices the
user themselves entered, not predictions.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict


# What counts as the user contradicting the model. We only grade *clear*
# disagreements — a WATCH on either side is ambiguous and left out of the
# override tally (still counted as a decision).
_BULLISH_ACTIONS = {"BUY"}
_BEARISH_ACTIONS = {"SELL"}


@dataclass
class OverrideCase:
    ticker: str
    company_name: str | None
    action: str                # user action
    model_verdict: str         # model verdict at decision time
    direction: str             # "bullish" | "bearish"
    price_at_decision: float
    current_price: float
    return_pct: float          # signed price move since decision
    user_was_right: bool
    rupee_impact: float | None  # +ve = the override paid off vs following the model


@dataclass
class Scorecard:
    total_decisions: int = 0
    resolved: int = 0                 # decisions with a usable current price
    aligned: int = 0                  # user agreed with the model
    overrides: int = 0                # clear disagreements that we could grade
    overrides_user_right: int = 0
    overrides_model_right: int = 0
    net_override_rupees: float = 0.0  # +ve = your overrides beat the model overall
    win_rate_pct: float | None = None  # of graded overrides, how often the user won
    headline: str = ""
    detail: str = ""
    cases: list = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


def _is_override(action: str, verdict: str) -> str | None:
    """Return 'bullish' / 'bearish' if the user clearly contradicted the model,
    else None. Bullish = user bought what the model said AVOID; bearish = user
    sold what the model said BUY."""
    action = (action or "").upper()
    verdict = (verdict or "").upper()
    if action in _BULLISH_ACTIONS and verdict == "AVOID":
        return "bullish"
    if action in _BEARISH_ACTIONS and verdict == "BUY":
        return "bearish"
    return None


def _is_aligned(action: str, verdict: str) -> bool:
    action = (action or "").upper()
    verdict = (verdict or "").upper()
    return (action == "BUY" and verdict == "BUY") or (action == "SELL" and verdict == "AVOID")


def compute_scorecard(decisions: list[dict], price_map: dict[str, float],
                      currency: str = "₹") -> Scorecard:
    """`decisions` = [{ticker, company_name, action, verdict, price_at_decision,
    quantity}]. `price_map` = {ticker: latest_price}. Pure function."""
    sc = Scorecard()
    sc.total_decisions = len(decisions)

    for d in decisions:
        action = (d.get("action") or "").upper()
        verdict = (d.get("verdict") or "").upper()
        if _is_aligned(action, verdict):
            sc.aligned += 1

        direction = _is_override(action, verdict)
        if direction is None:
            continue

        p0 = d.get("price_at_decision")
        p1 = price_map.get(d.get("ticker"))
        if not p0 or p0 <= 0 or not p1 or p1 <= 0:
            continue  # can't grade without both prices

        sc.resolved += 1
        sc.overrides += 1
        ret = (p1 - p0) / p0 * 100.0

        # Bullish override wins if price rose; bearish wins if price fell.
        user_right = ret > 0 if direction == "bullish" else ret < 0

        qty = d.get("quantity")
        rupee = None
        if qty:
            # Signed so +ve always means the override paid off vs the model.
            move = (p1 - p0) if direction == "bullish" else (p0 - p1)
            rupee = round(move * qty, 2)
            sc.net_override_rupees += rupee

        if user_right:
            sc.overrides_user_right += 1
        else:
            sc.overrides_model_right += 1

        sc.cases.append(OverrideCase(
            ticker=d.get("ticker"), company_name=d.get("company_name"),
            action=action, model_verdict=verdict, direction=direction,
            price_at_decision=round(p0, 2), current_price=round(p1, 2),
            return_pct=round(ret, 1), user_was_right=user_right, rupee_impact=rupee,
        ).__dict__)

    sc.net_override_rupees = round(sc.net_override_rupees, 2)
    if sc.overrides:
        sc.win_rate_pct = round(sc.overrides_user_right / sc.overrides * 100, 0)

    sc.headline, sc.detail = _narrate(sc, currency)
    return sc


def _narrate(sc: Scorecard, cs: str) -> tuple[str, str]:
    if sc.overrides == 0:
        if sc.aligned:
            return ("You've moved with the model so far",
                    f"Of {sc.total_decisions} logged decisions, none clearly contradicted the "
                    f"model's call yet — nothing to grade against it.")
        return ("Not enough graded decisions yet",
                "Log a few BUY/SELL decisions and, once prices move, this will grade your "
                "calls against the model's.")

    net = sc.net_override_rupees
    money = f"{cs}{abs(net):,.0f}"
    if net > 0:
        money_clause = f"your overrides came out ahead by about {money}"
    elif net < 0:
        money_clause = f"the overrides cost about {money} versus following the model"
    else:
        money_clause = "the overrides netted out roughly flat versus the model"

    head = (f"You overrode the model {sc.overrides}× — right {sc.overrides_user_right}, "
            f"wrong {sc.overrides_model_right}")
    detail = (f"Across {sc.total_decisions} logged decisions you clearly went against the model "
              f"{sc.overrides} time(s). In hindsight you were right {sc.overrides_user_right} of "
              f"those and {money_clause}. This grades decisions already made — not advice.")
    return head, detail
