"""Edge-case and property tests for the risk score.
Run with either:  python tests/test_risk_score.py   or   pytest -q
(plain asserts, so no extra packages are needed)"""
import itertools, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from risk_score import score, segment, band, contract_points, tenure_points, ticket_points, MAX_SCORE

CONTRACTS = ["Month-to-Month", "One Year", "Two Year"]

EDGE_CASES = [  # (description, (contract, tenure, tickets), expected total, expected band)
    ("brand-new month-to-month, no tickets", ("Month-to-Month", 0, 0), 70, "High"),
    ("month-to-month, 6 months, 4 tickets", ("Month-to-Month", 6, 4), 90, "High"),
    ("tenure boundary: 6 months", ("Month-to-Month", 6, 0), 70, "High"),
    ("tenure boundary: 7 months (exactly on High cut-off)", ("Month-to-Month", 7, 0), 60, "High"),
    ("tenure boundary: 12 months", ("Month-to-Month", 12, 0), 60, "High"),
    ("tenure boundary: 13 months", ("Month-to-Month", 13, 0), 50, "Medium"),
    ("tenure boundary: 24 months", ("Month-to-Month", 24, 0), 50, "Medium"),
    ("tenure boundary: 25 months (month-to-month floor)", ("Month-to-Month", 25, 0), 40, "Medium"),
    ("lowest possible score", ("Two Year", 100, 0), 0, "Low"),
    ("two-year, 1 month, no tickets", ("Two Year", 1, 0), 30, "Low"),
    ("stress case: two-year, brand new, 10 tickets", ("Two Year", 0, 10), 60, "High"),
    ("one-year, 12 months, 2 tickets", ("One Year", 12, 2), 40, "Medium"),
    ("one-year, 13 months, 2 tickets (crosses tenure boundary)", ("One Year", 13, 2), 30, "Low"),
    ("ticket boundary: 2 tickets", ("One Year", 30, 2), 20, "Low"),
    ("ticket boundary: 3 tickets", ("One Year", 30, 3), 30, "Low"),
    ("ticket boundary: 5 tickets", ("One Year", 30, 5), 40, "Medium"),
    ("ticket points capped (50 tickets)", ("One Year", 30, 50), 40, "Medium"),
    ("highest possible score", ("Month-to-Month", 0, 99), 100, "High"),
    ("tolerates case, spaces, whole-number floats", (" month-to-month ", 6.0, 4.0), 90, "High"),
    ("accepts 'Month to Month' and fractional tenure", ("Month to Month", 6.5, 3), 80, "High"),
]
BAD_INPUTS = [("unknown contract", ("Quarterly", 5, 1)), ("negative tenure", ("One Year", -1, 1)), ("negative tickets", ("One Year", 5, -1)),
              ("fractional tickets", ("One Year", 5, 2.5)), ("missing contract", (None, 5, 1)), ("missing tenure", ("One Year", None, 1)),
              ("NaN tenure", ("One Year", float("nan"), 1)), ("infinite tenure", ("One Year", float("inf"), 1)), ("tenure as text", ("One Year", "5", 1)),
              ("boolean tenure", ("One Year", True, 1)), ("numeric contract", (5, 5, 1))]

def test_edge_cases():
    for desc, args, total, exp_band in EDGE_CASES:
        r = score(*args)
        assert r["risk_score"] == total and r["risk_band"] == exp_band, f"{desc}: got {r}"

def test_invalid_inputs_raise():
    for desc, bad in BAD_INPUTS:
        try: score(*bad)
        except ValueError: continue
        raise AssertionError(f"{desc}: expected ValueError for {bad!r}")

def test_bounded_and_monotone():
    for c in CONTRACTS:
        prev = None
        for t in range(0, 61):
            row = [score(c, t, k)["risk_score"] for k in range(0, 12)]
            assert all(0 <= v <= MAX_SCORE for v in row)
            assert row == sorted(row), "more tickets must never lower risk"
            if prev is not None: assert all(a >= b for a, b in zip(prev, row)), "longer tenure must never raise risk"
            prev = row
    for t, k in itertools.product(range(0, 61), range(0, 12)):
        a, b, c = (score(x, t, k)["risk_score"] for x in CONTRACTS)
        assert a >= b >= c, "Month-to-Month >= One Year >= Two Year"

def test_band_is_monotone_in_score():
    order = {"Low": 0, "Medium": 1, "High": 2}
    bands = [order[band(s)] for s in range(0, 101)]
    assert bands == sorted(bands)

def test_min_and_max():
    assert contract_points("Month-to-Month") + tenure_points(0) + ticket_points(5) == 100
    assert contract_points("Two Year") + tenure_points(25) + ticket_points(0) == 0

def test_segments_are_exhaustive_and_boundaries_hold():
    seen = {segment(c, t, k) for c, t, k in itertools.product(CONTRACTS, range(0, 61), range(0, 12))}
    assert seen == {"New & High-Friction", "Established Month-to-Month", "Committed Mid-Term", "Committed Long-Term"}
    assert segment("Month-to-Month", 6, 4) == "New & High-Friction"
    assert segment("Month-to-Month", 6, 3) == "Established Month-to-Month"
    assert segment("Month-to-Month", 7, 9) == "Established Month-to-Month"
    assert segment("One Year", 23, 0) == "Committed Mid-Term"
    assert segment("Two Year", 24, 0) == "Committed Long-Term"

if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests: t(); print("PASS", t.__name__)
    print(f"{len(tests)} test groups passed")
