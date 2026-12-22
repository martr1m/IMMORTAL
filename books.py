"""Offline fixed BTC/USD schemas. No acquisition or permission inference."""
from decimal import Decimal as D
import hashlib
import json
from depth import estimate
from market import unique, number, check


def analyze(source: str, raw: bytes, received_ms: int, decision_ms: int):
    check(0 < len(raw) <= 8000000 and type(received_ms) is int and type(decision_ms) is int
          and 0 < received_ms < decision_ms <= received_ms+30000)
    obj = json.loads(raw, object_pairs_hook=unique, parse_float=D)
    check(type(obj) is dict)
    if source == "coinbase-l2":
        check(obj.get("auction_mode") is False and type(obj["sequence"]) is int
              and obj["sequence"] > 0)
    elif source == "bitflyer-us":
        number(obj["mid_price"])
    else:
        check(source in ("gemini","bitstamp"))
    levels = []
    for side in ("bids","asks"):
        rows = obj[side]
        check(type(rows) is list and 0 < len(rows) <= 50000)
        pairs = []
        for row in rows:
            if source == "coinbase-l2":
                check(type(row) is list and len(row)==3 and type(row[2]) is int and row[2]>0)
                price, size, _ = row
            elif source == "bitflyer-us":
                price, size = row["price"], row["size"]
            elif source == "gemini":
                price, size = row["price"], row["amount"]
            else:
                check(type(row) is list and len(row)==2)
                price, size = row
            pairs.append((D(number(price)), D(number(size))))
        levels.append(pairs)
    bids, asks = levels
    costs = estimate(bids,asks)
    mid = (bids[0][0]+asks[0][0])/2
    if source == "bitflyer-us":
        check(bids[0][0] <= D(obj["mid_price"]) <= asks[0][0])
    cutoff = mid*D("0.9975")
    return dict(source=source, received_ms=received_ms, sha256=hashlib.sha256(raw).hexdigest(),
                exchange_freshness="UNKNOWN", eligible=False, costs=costs,
                bid_usd_25bp=sum(px*q for px,q in bids if px >= cutoff)
                if bids[-1][0] < cutoff else None)
