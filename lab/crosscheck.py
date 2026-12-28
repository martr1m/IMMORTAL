"""Independent quote-currency reconciliation for long-only paper fills.

Checks the supplied economics and chronology. Market and signal provenance
must be validated separately. Entry and exit consume half-open time intervals.
"""
from decimal import Context, Decimal, DecimalException, Inexact, localcontext
import re


def _number(value: object) -> Decimal:
    if (type(value) is not str or len(value) > 128
            or not re.fullmatch(r"-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[Ee][+-]?[0-9]{1,3})?", value)):
        raise ValueError("expected decimal string")
    result = Decimal(value)
    if abs(result.as_tuple().exponent) > 128:
        raise ValueError("decimal out of range")
    return result


def verify(fills: list[dict], final: Decimal | str) -> Decimal:
    """Rebuild USD cash from 10,000. Fee and slip are per-side fractions."""
    if type(fills) is not list:
        raise ValueError("expected ordered fills")
    if type(final) is not Decimal:
        final = _number(final)
    if not final.is_finite():
        raise ValueError("invalid final equity")
    cash = Decimal(10000)
    last = 0
    with localcontext(Context(prec=2048)) as ctx:
        ctx.traps[Inexact] = True
        for i, row in enumerate(fills):
            try:
                if type(row) is not dict:
                    raise ValueError("invalid fill")
                start, end = row["entry_ms"], row["exit_ms"]
                if type(start) is not int or type(end) is not int or not last <= start < end:
                    raise ValueError("overlap or invalid time")
                last = end
                ask, bid, qty, fee, slip, net = (
                    _number(row[k]) for k in ("ask", "bid", "qty", "fee", "slip", "net")
                )
                if min(ask, bid, qty) <= 0 or not (0 <= fee < 1 and 0 <= slip < 1):
                    raise ValueError("invalid size, price or cost")
                buy = ask * qty
                sell = bid * qty
                buy += buy * slip
                sell -= sell * slip
                entry_fee, exit_fee = fee * buy, fee * sell
                if 4 * (buy + entry_fee) > cash:
                    raise ValueError("allocation exceeds 25 percent")
                if sell - buy - entry_fee - exit_fee != net:
                    raise ValueError("net mismatch")
                cash -= buy + entry_fee
                cash += sell - exit_fee
            except (KeyError, DecimalException, ValueError) as exc:
                raise ValueError(f"fill {i}: {exc}") from exc
    if cash != final:
        raise ValueError("final equity mismatch")
    return cash
