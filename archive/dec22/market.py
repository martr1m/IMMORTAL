"""Pure parsers for public USD observations. Caller enforces permission and polling."""
import json
from datetime import datetime
from decimal import Decimal

BASE = "https://api.exchange.coinbase.com/products/BTC-USD/"
CONTRACT = "BIP-20DEC30-CDE"
KRAKEN = "https://api.kraken.com/0/public/"
SOURCES = {
    "btc_daily": (KRAKEN+"OHLC?pair=XBTUSD&interval=1440", 900),
    "eth_daily": (KRAKEN+"OHLC?pair=ETHUSD&interval=1440", 900),
    "book": (BASE+"book?level=1", 2),
    "trades": (BASE+"trades?limit=100", 5),
    "candles": (BASE+"candles?granularity=900", 60),
    "factors": ("https://api.coinbase.com/api/v3/brokerage/market/products/"+CONTRACT, 300),
    "kraken_book": (KRAKEN+"Depth?pair=XBTUSD&count=1", 4),
    "kraken_trades": (KRAKEN+"Trades?pair=XBTUSD&count=100", 10),
    "kraken_candles": (KRAKEN+"OHLC?pair=XBTUSD&interval=15", 120),
}


def check(ok):
    if not ok:
        raise ValueError("Invalid market observation")


def unique(pairs):
    obj = dict(pairs)
    check(len(obj)==len(pairs))
    return obj


def number(v, *, zero=False, signed=False):
    check(isinstance(v, (int, Decimal, str)) and not isinstance(v, bool))
    x = Decimal(v)
    check(x.is_finite() and abs(x.adjusted()) < 40 and (signed or x>0 or (zero and not x)))
    return format(x, "f")


def stamp(value):
    dt = datetime.fromisoformat(value)
    check(dt.tzinfo is not None)
    return int(dt.timestamp()*1000)


def quote(bids, asks):
    check(len(bids)==len(asks)==1)
    b, a = [[number(side[0][0]), number(side[0][1])] for side in (bids,asks)]
    check(Decimal(b[0]) < Decimal(a[0]))
    return {"bids":[b], "asks":[a]}


def kraken(key, data, received_ms):
    check(data["error"] == [])
    response = data["result"]
    names = set(response) - {"last"}
    check(len(names)==1 and names <= ({"XETHZUSD","ETHUSD"} if key=="eth_daily" else {"XXBTZUSD","XBTUSD"}))
    values = response[names.pop()]
    if key == "kraken_book":
        b, a = values["bids"], values["asks"]
        payload = quote(b,a)
        for name, side in (("bid",b),("ask",a)):
            check(type(side[0][2]) is int and side[0][2]>0)
            payload[name+"_updated_ms"] = side[0][2]*1000
        # No venue snapshot timestamp or sequence. Never infer it from level changes.
        return [(str(received_ms),None,payload)]
    check(type(values) is list and values)
    if key in ("kraken_candles","btc_daily","eth_daily"):
        interval=86400 if key.endswith("_daily") else 900
        # Last candle is uncommitted even if receipt was delayed across a boundary.
        rows=[]
        last=-1
        for t,o,h,l,c,vwap,v,count in values:
            check(type(t) is int and t>last and t%interval==0 and type(count) is int and count>=0)
            last=t
            if count:
                rows.append([t,l,h,o,c,v])
        # Exclude venue-carried zero-count intervals as well. Gaps stay visible.
        rows=[row for row in rows if row[0]!=last]
        return candles(rows[::-1],received_ms,interval)
    cursor=response["last"]
    check(type(cursor) is str and cursor.isdigit())
    result=[]
    previous=0
    for row in values:
        p,v,t,side,kind,misc,i=row
        check(type(i) is int and i>previous and side in ("b","s"))
        previous=i
        stamp_ms=int(Decimal(number(t))*1000)
        result.append((str(i),stamp_ms,dict(trade_id=i,side=side,price=number(p),size=number(v))))
    result[-1][2]["cursor"]=cursor
    return result


def parse(key: str, raw: bytes, received_ms: int):
    """Whole batch validated before return. Spot snapshots are sampled, never a full tape."""
    data = json.loads(raw, parse_float=Decimal, object_pairs_hook=unique)
    check(key in SOURCES and type(received_ms) is int and received_ms>0)
    if key.startswith("kraken_") or key.endswith("_daily"):
        return kraken(key,data,received_ms)
    if key=="book":
        seq = data["sequence"]
        check(type(seq) is int and seq>0 and data.get("auction_mode", False) is False)
        book = quote(data["bids"], data["asks"])
        book["sequence"] = seq
        return [(str(seq), stamp(data["time"]), book)]
    if key=="factors":
        check(data["product_id"]==CONTRACT and data["product_type"]=="FUTURE")
        f = data["future_product_details"]
        payload = dict(contract=CONTRACT, open_interest=number(f["open_interest"], zero=True),
                       funding_rate=number(f["funding_rate"], signed=True), funding_time=f.get("funding_time"))
        check(payload["funding_time"] is None or isinstance(payload["funding_time"], str))
        return [(CONTRACT,None,payload)]
    check(type(data) is list and data)
    if key=="candles":
        return candles(data, received_ms)
    result=[]
    prev=None
    for row in data:
        i = row["trade_id"]
        check(type(i) is int and i>0 and row["side"] in ("buy","sell"))
        result.append((str(i), stamp(row["time"]), dict(trade_id=i, maker_side=row["side"],
                         price=number(row["price"]), size=number(row["size"]))))
        check(prev is None or i<prev)
        prev=i
    return result[::-1]


def candles(data, received_ms, interval=900):
    result=[]
    prev=None
    for t,low,high,o,c,v in data:
        check(type(t) is int and t>=0 and t%interval==0)
        i = t*1000
        lo,hi,opening,close,volume = map(number,(low,high,o,c,v))
        check(Decimal(lo)<=min(Decimal(opening),Decimal(close))
              <=max(Decimal(opening),Decimal(close))<=Decimal(hi))
        if i+interval*1000<=received_ms:
            result.append((str(i),None,dict(start_ms=i,end_ms=i+interval*1000,low=lo,high=hi,
                          open=opening,close=close,volume=volume)))
        check(prev is None or i<prev)
        prev=i
    check(result)
    return result[::-1]
