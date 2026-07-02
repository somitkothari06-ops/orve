"""Smart DCF defaults based on stock archetype + sector.

Rather than giving every stock the same WACC=11%, growth=10%, these defaults
are calibrated to the sector's risk profile and typical growth trajectory.
A mature FMCG company gets a lower growth rate than a mid-cap IT firm.
A capital-intensive infra business gets a higher WACC than an asset-light IT firm.

These are starting points, not recommendations — the user can always override
them in the Tune tab.
"""
from __future__ import annotations

# Default fallback when nothing more specific matches
_FALLBACK = {
    "wacc": 0.11,
    "initial_growth_rate": 0.10,
    "terminal_growth_rate": 0.04,
    "projection_years": 5,
}

# Keyed by (sector_keyword, industry_keyword) — both are lowercased substrings.
# More specific entries (industry match) should come before sector-only entries
# in lookup order. Tuples are (wacc, initial_growth, terminal_growth, years).
_SECTOR_DEFAULTS: list[tuple[str, str, dict]] = [
    # ── Financial institutions (DCF is disabled anyway — these are informational) ──
    ("financial", "bank",        {"wacc": 0.12, "initial_growth_rate": 0.12, "terminal_growth_rate": 0.05, "projection_years": 5}),
    ("financial", "insurance",   {"wacc": 0.12, "initial_growth_rate": 0.10, "terminal_growth_rate": 0.05, "projection_years": 5}),
    ("financial", "",            {"wacc": 0.12, "initial_growth_rate": 0.10, "terminal_growth_rate": 0.05, "projection_years": 5}),

    # ── IT / Technology ──
    ("technology", "software",   {"wacc": 0.11, "initial_growth_rate": 0.13, "terminal_growth_rate": 0.04, "projection_years": 5}),
    ("technology", "it service", {"wacc": 0.11, "initial_growth_rate": 0.12, "terminal_growth_rate": 0.04, "projection_years": 5}),
    ("technology", "",           {"wacc": 0.11, "initial_growth_rate": 0.13, "terminal_growth_rate": 0.04, "projection_years": 5}),

    # ── Consumer / FMCG ──
    ("consumer",   "beverage",   {"wacc": 0.10, "initial_growth_rate": 0.09, "terminal_growth_rate": 0.04, "projection_years": 5}),
    ("consumer",   "food",       {"wacc": 0.10, "initial_growth_rate": 0.09, "terminal_growth_rate": 0.04, "projection_years": 5}),
    ("consumer",   "tobacco",    {"wacc": 0.10, "initial_growth_rate": 0.07, "terminal_growth_rate": 0.03, "projection_years": 5}),
    ("consumer",   "",           {"wacc": 0.10, "initial_growth_rate": 0.10, "terminal_growth_rate": 0.04, "projection_years": 5}),

    # ── Healthcare / Pharma ──
    ("healthcare", "drug",       {"wacc": 0.11, "initial_growth_rate": 0.12, "terminal_growth_rate": 0.04, "projection_years": 5}),
    ("healthcare", "hospital",   {"wacc": 0.11, "initial_growth_rate": 0.14, "terminal_growth_rate": 0.05, "projection_years": 5}),
    ("healthcare", "",           {"wacc": 0.11, "initial_growth_rate": 0.12, "terminal_growth_rate": 0.04, "projection_years": 5}),

    # ── Energy / Oil & Gas ──
    ("energy",     "refin",      {"wacc": 0.12, "initial_growth_rate": 0.07, "terminal_growth_rate": 0.03, "projection_years": 5}),
    ("energy",     "oil",        {"wacc": 0.12, "initial_growth_rate": 0.07, "terminal_growth_rate": 0.03, "projection_years": 5}),
    ("energy",     "renewable",  {"wacc": 0.11, "initial_growth_rate": 0.15, "terminal_growth_rate": 0.04, "projection_years": 7}),
    ("energy",     "",           {"wacc": 0.12, "initial_growth_rate": 0.07, "terminal_growth_rate": 0.03, "projection_years": 5}),

    # ── Utilities / Infra ──
    ("utilities",  "",           {"wacc": 0.10, "initial_growth_rate": 0.08, "terminal_growth_rate": 0.03, "projection_years": 7}),
    ("industrials","aerospace",  {"wacc": 0.12, "initial_growth_rate": 0.14, "terminal_growth_rate": 0.04, "projection_years": 5}),
    ("industrials","construct",  {"wacc": 0.12, "initial_growth_rate": 0.11, "terminal_growth_rate": 0.04, "projection_years": 5}),
    ("industrials","",           {"wacc": 0.12, "initial_growth_rate": 0.10, "terminal_growth_rate": 0.04, "projection_years": 5}),

    # ── Materials / Metals / Chemicals ──
    ("materials",  "steel",      {"wacc": 0.12, "initial_growth_rate": 0.08, "terminal_growth_rate": 0.03, "projection_years": 5}),
    ("materials",  "cement",     {"wacc": 0.11, "initial_growth_rate": 0.09, "terminal_growth_rate": 0.03, "projection_years": 5}),
    ("materials",  "chemical",   {"wacc": 0.11, "initial_growth_rate": 0.11, "terminal_growth_rate": 0.04, "projection_years": 5}),
    ("materials",  "",           {"wacc": 0.12, "initial_growth_rate": 0.09, "terminal_growth_rate": 0.03, "projection_years": 5}),

    # ── Real Estate ──
    ("real estate","",           {"wacc": 0.13, "initial_growth_rate": 0.10, "terminal_growth_rate": 0.04, "projection_years": 5}),

    # ── Telecom ──
    ("communication","",         {"wacc": 0.11, "initial_growth_rate": 0.09, "terminal_growth_rate": 0.04, "projection_years": 5}),
]


def get_smart_defaults(sector: str | None, industry: str | None) -> dict:
    """Return calibrated DCF defaults for a given sector/industry pair.

    Falls back to conservative all-sector defaults if nothing matches.
    """
    s = (sector or "").lower()
    ind = (industry or "").lower()

    for sec_key, ind_key, defaults in _SECTOR_DEFAULTS:
        if sec_key in s:
            if ind_key == "" or ind_key in ind:
                return defaults

    return _FALLBACK
