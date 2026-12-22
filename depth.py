"""Offline displayed liquidity only. Normalized, aggregated price/size levels."""
from decimal import Decimal as D


def estimate(bids, asks, notionals=(100, 1000, 10000)):
    def levels(rows, sign):
        out = [(D(str(px)), D(str(q))) for px, q in rows]
        if not out or any(not v.is_finite() or v <= 0 for row in out for v in row):
            raise ValueError("invalid depth")
        if any(sign*(b[0]-a[0]) <= 0 for a,b in zip(out,out[1:])):
            raise ValueError("unordered depth")
        return out

    bids, asks = levels(bids,-1), levels(asks,1)
    bid, ask = bids[0][0], asks[0][0]
    if bid >= ask:
        raise ValueError("crossed")
    mid = (bid+ask)/2
    result = {"spread_bp": (ask-bid)*10000/mid}
    for side, rows, sign in (("buy",asks,1),("sell",bids,-1)):
        result[side] = costs = {}
        for amount in notionals:
            usd = D(str(amount))
            if not usd.is_finite() or usd <= 0:
                raise ValueError("invalid size")
            remaining, total = usd/mid, D(0)
            target = remaining
            for price, size in rows:
                take = min(size, remaining)
                total += take*price
                remaining -= take
                if not remaining:
                    break
            costs[str(amount)] = None if remaining else {
                "vwap": total/target,
                "half_spread_usd": target*(ask-bid)/2,
                "walk_usd": sign*(total-target*rows[0][0]),
                "friction_usd": sign*(total-usd)}
    return result
