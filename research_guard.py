"""Necessary checks for synthetic research. No execution or formal scoring."""
from math import isfinite


def validate_controls(observed: float, schedules: list, returns: list,
                      eligible: set[int], trades: int, spacing: int) -> int:
    """Count strict wins on distinct schedules with fixed reservation width.

    Caller must separately reconstruct eligibility, timing, cash and returns.
    Repeated draws may be valid under other sampling designs.
    """
    if type(trades) is not int or trades < 100 or type(spacing) is not int or spacing < 1:
        raise ValueError("invalid design")
    if len(schedules) != 5000 or len(returns) != 5000:
        raise ValueError("incomplete controls")
    if any(type(x) not in (float, int) or not isfinite(x) for x in [observed, *returns]):
        raise ValueError("bad outcome")
    if len(set(returns)) < 2 or any(type(t) is not int for t in eligible):
        raise ValueError("degenerate controls or invalid pool")
    seen = set()
    for row in schedules:
        if len(row) != trades or any(type(i) is not int or i not in eligible for i in row):
            raise ValueError("unmatched sample")
        if any(b - a < spacing for a, b in zip(row, row[1:])):
            raise ValueError("overlap or reversed time")
        key = tuple(row)
        if key in seen:
            raise ValueError("duplicate schedule")
        seen.add(key)
    return sum(r < observed for r in returns)


def check_time(close: int, received: int, decision: int, fill: int, planned: int) -> None:
    """All timestamps in UTC milliseconds with fixed scheduled fill."""
    if any(type(t) is not int for t in (close, received, decision, fill, planned)):
        raise ValueError("integer timestamps required")
    if not 0 <= close <= received <= decision < fill == planned:
        raise ValueError("unavailable observation or shifted fill")
