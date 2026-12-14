"""Transparent, rule-based churn-risk score and behaviour segments.

Everything is plain points-and-thresholds so a retention manager can read, audit and change it.
Score (0-100) = contract points (max 40) + tenure points (max 30) + support-ticket points (max 30).
"""
from __future__ import annotations
import math

CONTRACT_POINTS = {"month-to-month": 40, "one year": 10, "two year": 0}
CANONICAL_CONTRACT = {"month-to-month": "Month-to-Month", "one year": "One Year", "two year": "Two Year"}
TENURE_RULES = [(6, 30), (12, 20), (24, 10)]      # tenure <= 6 -> 30, <= 12 -> 20, <= 24 -> 10, otherwise 0
TICKET_RULES = [(5, 30), (3, 20), (1, 10)]        # tickets >= 5 -> 30, >= 3 -> 20, >= 1 -> 10, otherwise 0
HIGH_CUTOFF, MEDIUM_CUTOFF = 60, 35               # High >= 60, Medium 35-59, Low < 35
MAX_SCORE = 100
SEGMENTS = ["New & High-Friction", "Established Month-to-Month", "Committed Mid-Term", "Committed Long-Term"]


def _clean_contract(contract) -> str:
    if not isinstance(contract, str):
        raise ValueError(f"contract_type must be text, got {contract!r}")
    key = contract.strip().lower().replace("_", " ").replace("-", " ")
    key = {"month to month": "month-to-month"}.get(key, key)
    if key not in CONTRACT_POINTS:
        raise ValueError(f"Unknown contract_type {contract!r}; expected Month-to-Month, One Year or Two Year")
    return key


def _clean_number(value, name: str, integer: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or (isinstance(value, float) and not math.isfinite(value)):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if value < 0:
        raise ValueError(f"{name} cannot be negative, got {value!r}")
    if integer and float(value) != int(value):
        raise ValueError(f"{name} must be a whole number, got {value!r}")
    return float(value)


def contract_points(contract) -> int:
    return CONTRACT_POINTS[_clean_contract(contract)]


def tenure_points(tenure_months) -> int:
    t = _clean_number(tenure_months, "tenure_months")
    for limit, pts in TENURE_RULES:
        if t <= limit: return pts
    return 0


def ticket_points(support_tickets) -> int:
    k = _clean_number(support_tickets, "support_tickets", integer=True)
    for limit, pts in TICKET_RULES:
        if k >= limit: return pts
    return 0


def band(total: float) -> str:
    return "High" if total >= HIGH_CUTOFF else "Medium" if total >= MEDIUM_CUTOFF else "Low"


def score(contract, tenure_months, support_tickets) -> dict:
    """Return the points from each factor, the total (0-100), the risk band and the biggest driver."""
    parts = {"contract": contract_points(contract), "tenure": tenure_points(tenure_months), "tickets": ticket_points(support_tickets)}
    total = sum(parts.values())
    driver = "none" if total == 0 else max(parts, key=lambda k: (parts[k], -list(parts).index(k)))   # ties -> contract, tenure, tickets
    return {**{f"pts_{k}": v for k, v in parts.items()}, "risk_score": total, "risk_band": band(total), "top_driver": driver}


def segment(contract, tenure_months, support_tickets) -> str:
    """Behaviour segment; the first matching rule wins."""
    c = _clean_contract(contract); t = _clean_number(tenure_months, "tenure_months"); k = _clean_number(support_tickets, "support_tickets", integer=True)
    if c in ("one year", "two year"):
        return "Committed Long-Term" if t >= 24 else "Committed Mid-Term"
    return "New & High-Friction" if (t <= 6 and k >= 4) else "Established Month-to-Month"


def explain(contract, tenure_months, support_tickets) -> str:
    s = score(contract, tenure_months, support_tickets)
    return (f"{s['risk_score']} ({s['risk_band']}) = contract {s['pts_contract']} + tenure {s['pts_tenure']} + tickets {s['pts_tickets']}")
