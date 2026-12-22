"""Diagnostic only. No order transport, private endpoints or brokerage client."""
import argparse
import json
import time
from pathlib import Path
from decimal import Decimal as D, ROUND_DOWN
import capture as cap

DAY=86400000
FEE=D(".009")
SLIP=D(".0005")
STOP_EXTRA=D(".01")
LOT=D(".00000001")
TTL=30000
LATENCY=1000
CONFIG="diagnostic-v2:90/5/100:2/8"


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def initial():
    return dict(config=CONFIG, cash="10000",qty="0",high="10000",opening="10000",
                last_equity="10000",day=-1,reserve=-1,exit_day=-1,basis="0",
                pending=None,halt="",last=0,closing="")


def initialize(db):
    with db:
        db.execute("BEGIN IMMEDIATE")
        require(not db.execute("SELECT 1 FROM sqlite_master WHERE name IN ('journal','head')").fetchone(),
                "existing journal")
        db.execute("CREATE TABLE journal(n INTEGER PRIMARY KEY,stamp INTEGER UNIQUE,body TEXT,chain TEXT)")
        db.execute("CREATE TABLE head(singleton INTEGER PRIMARY KEY CHECK(singleton=1), n INTEGER, chain TEXT)")
        db.execute("INSERT INTO head VALUES(1,0,'genesis')")
        append(db,0,"INITIALIZED",initial(),{},0,"genesis")


def append(db,stamp,reason,state,detail,n,prev):
    body=cap.encode(dict(mode="DIAGNOSTIC ONLY",reason=reason,state=state,evidence=detail))
    chain=cap.digest(f"{prev}|{n+1}|{stamp}|{body}".encode())
    db.execute("INSERT INTO journal VALUES(?,?,?,?)",(n+1,stamp,body,chain))
    db.execute("UPDATE head SET n=?,chain=? WHERE singleton=1",(n+1,chain))
    return json.loads(body)


def recover(db):
    n,prev,last=0,"genesis",-1
    state=None
    for idx,stamp,body,chain in db.execute("SELECT * FROM journal ORDER BY n"):
        require(idx==n+1 and stamp>last and chain==cap.digest(f"{prev}|{idx}|{stamp}|{body}".encode()),
                "journal mismatch")
        state=json.loads(body)["state"]
        require(state["config"]==CONFIG and state["last"]==stamp and D(state["cash"])>=0
                and D(state["qty"])>=0,"state mismatch")
        n,prev,last=idx,chain,stamp
    require(n and db.execute("SELECT n,chain FROM head WHERE singleton=1").fetchone()==(n,prev),
            "head mismatch")
    return state,n,prev


def latest(db,source,t,age):
    item=db.execute("SELECT received,status,id FROM fetch WHERE source=? ORDER BY id DESC LIMIT 1",
                    (source,)).fetchone()
    require(item and item[1]=="ok" and 0<t-item[0]<=age,"outage or stale "+source)
    return item[2]


def quote(db,t,*,strict_levels=True):
    fid=latest(db,"kraken_book",t,TTL)
    row=db.execute("""SELECT received,body,hash FROM events WHERE source='kraken_book'
                       AND available<? AND received<? AND fetch_id=? ORDER BY id DESC LIMIT 1""",(t,t,fid)).fetchone()
    require(row and 0<t-row[0]<=TTL,"stale quote")
    book=json.loads(row[1])
    require(cap.digest(cap.encode([None,book]).encode())==row[2],"book hash")
    bid,bsize=map(D,book["bids"][0])
    ask,asize=map(D,book["asks"][0])
    for side in ("bid","ask"):
        require(0 < book[side+"_updated_ms"] <= row[0],"future level")
        if strict_levels:
            require(t-book[side+"_updated_ms"]<=TTL,"expired level")
    started=db.execute("SELECT started FROM fetch WHERE id=?",(fid,)).fetchone()[0]
    require(0 <= started <= row[0] and t-started<=TTL,"stale request")
    require(ask>bid>0 and bsize>0 and asize>0,"invalid book")
    return row[0],bid,ask,bsize,asize


def trend(db,t,detail):
    day=t//DAY
    ok=True
    for source in ("btc_daily","eth_daily"):
        latest(db,source,t,1200000)
        closes={int(k):D(v["close"]) for k,p,r,v in cap.asof(db,source,t)}
        require(all((day-i)*DAY in closes for i in range(2,33)),"missing daily bars")
        a,b=closes[(day-32)*DAY],closes[(day-2)*DAY]
        detail[source]=[str(a),str(b)]
        ok=ok and b>a
    return ok


def execution(side,requested,px,size,stop=False):
    """Top level only. Never sweep missing levels. Unfilled remainder cancels."""
    require(side in ("buy","sell") and min(requested,px,size)>=0 and px>0,"bad order")
    filled=min(requested,size).quantize(LOT,rounding=ROUND_DOWN)
    price=px*(1+SLIP if side=="buy" else 1-SLIP-STOP_EXTRA*int(stop))
    fee=filled*price*FEE
    status="missed" if not filled else "partial" if filled<requested else "filled"
    return filled,price,fee,status


def risk(s,equity,day):
    if day!=s["day"]:
        s["day"]=day
        s["opening"]=s["last_equity"]
    s["high"]=str(max(equity,D(s["high"])))
    s["last_equity"]=str(equity)
    require(equity>D(s["high"])*D(".92"),"drawdown halt")
    require(equity>D(s["opening"])*D(".98"),"daily halt")


def decide(db,s,t,detail):
    day=t//DAY
    ts,bid,ask,bsize,asize=quote(db,t,strict_levels=False)
    detail.update(quote_received=ts,bid=str(bid),ask=str(ask),spread=str(ask-bid))
    cash,qty=D(s["cash"]),D(s["qty"])
    equity=cash+qty*bid*(1-FEE-SLIP)
    risk(s,equity,day)
    if qty*bid>equity*D(".25"):
        raise ValueError("position limit")
    if s["pending"]:
        order=s["pending"]
        if t-order["at"]>TTL:
            raise ValueError("expired intent")
        if ts<order["at"]+LATENCY:
            return "await post-latency quote"
        buy=order["side"]=="buy"
        px,size=(ask,asize) if buy else (bid,bsize)
        requested=D(order["qty"])
        if buy and requested*ask*(1+SLIP)*(1+FEE)>cash*D(".25"):
            raise ValueError("entry cap after gap")
        q,price,fee,status=execution(order["side"],requested,px,size,order["reason"]=="stop")
        if buy:
            cash-=q*price+fee
            qty+=q
            s["basis"]=str(price) if q else "0"
        else:
            cash+=q*price-fee
            qty-=q
            if not qty:
                s["closing"]=""
                s["basis"]="0"
        require(min(cash,qty)>=0,"insufficient funds")
        s.update(pending=None,cash=str(cash),qty=str(qty))
        detail.update(intent=order,fill=str(q),price=str(price),fee=str(fee),status=status)
        risk(s,cash+qty*bid*(1-FEE-SLIP),day)
        return order["side"]+" "+status
    if qty:
        if bid<=D(s["basis"])*D(".92"):
            s["closing"]="stop"
        elif day>=s["exit_day"] and not s["closing"]:
            s["closing"]="time"
        if not s["closing"]:
            return "hold"
        reason=s["closing"]
        side="sell"
        requested=qty
    else:
        if day<s["reserve"]:
            return "reservation"
        if t%DAY>=60000:
            return "outside UTC entry minute"
        if not trend(db,t,detail):
            return "trend absent"
        side,reason="buy","legacy momentum"
        fraction=min(D(".25"),D(".01")/(D(".08")+2*(FEE+SLIP)))
        requested=(cash*fraction/ask).quantize(LOT,rounding=ROUND_DOWN)
        require(requested>0,"dust")
        s.update(reserve=day+8,exit_day=day+7)
    s["pending"]=dict(at=t,side=side,qty=str(requested),reason=reason)
    return "intent "+reason



def needs_exit(state):
    return D(state["qty"])>0 and not state.get("killed") and not state.get("blocked")


def resting_stop(entry, low, opening):
    """Offline scenario only. Trigger-level proxy, or worse reopening gap."""
    require(all(x.is_finite() and x>0 for x in (entry,low,opening)) and low<=opening,"bar")
    trigger=entry*D(".92")
    return min(opening,trigger) if low<=trigger else None


def protect(db,s,t,detail):
    """Reduce-only after a risk or feed halt. No backdated sales."""
    ts,bid,_,size,_=quote(db,t,strict_levels=False)
    qty=D(s["qty"])
    detail.update(quote_received=ts,bid=str(bid))
    require(qty>0 and D(s["basis"])>0,"bad basis")
    s["last_equity"]=str(D(s["cash"])+qty*bid*(1-FEE-SLIP))
    if bid<=D(s["basis"])*D(".92"):
        s["closing"]="stop"
    elif not s["closing"] and (t//DAY>=s["exit_day"] or s["halt"] in
            ("daily halt","drawdown halt","position limit")):
        s["closing"]="risk"
    if not s["closing"]:
        return "halted entry, monitoring exit"
    if "reduce_at" not in s:
        s["reduce_at"]=t
        return "protective intent"
    if ts<s["reduce_at"]+LATENCY:
        return "await protective quote"
    q,price,fee,status=execution("sell",qty,bid,size,s["closing"]=="stop")
    s["cash"]=str(D(s["cash"])+q*price-fee)
    left=qty-q
    s["qty"]=str(left) if left else "0"
    s["last_equity"]=str(D(s["cash"])+left*bid*(1-FEE-SLIP))
    if left:
        s["reduce_at"]=t
    else:
        s.pop("reduce_at")
        s.update(closing="",basis="0")
    detail.update(fill=str(q),price=str(price),fee=str(fee),status=status)
    return "protective "+status


def tick(db,stamp,kill=False):
    with db:
        db.execute("BEGIN IMMEDIATE")
        s,n,prev=recover(db)
        require(stamp>s["last"],"duplicate or reversed clock")
        detail={}
        if kill:
            s["killed"]=True
            s["halt"]="kill switch"
        if s["halt"]:
            reason=s["halt"]
            if needs_exit(s):
                try:
                    reason=protect(db,s,stamp,detail)
                except ValueError as exc:
                    reason="exit unavailable: "+str(exc)
                    if str(exc) in ("book hash","bad basis"):
                        s["blocked"]=True
        else:
            try:
                require(not s["last"] or stamp-s["last"]<=TTL,"monitor gap")
                reason=decide(db,s,stamp,detail)
            except (ValueError,KeyError,ArithmeticError,TypeError,IndexError) as exc:
                s["halt"]=str(exc) if type(exc) is ValueError else "invalid evidence"
                reason=s["halt"]
                if reason in ("invalid evidence","book hash","insufficient funds"):
                    s["blocked"]=True
                if needs_exit(s) and reason in ("monitor gap","daily halt","drawdown halt","position limit"):
                    try:
                        protect(db,s,stamp,detail)
                    except ValueError as missing:
                        detail["exit_unavailable"]=str(missing)
        if s["halt"]:
            detail["cancelled"]=s["pending"]
            detail["residual_btc"]=s["qty"]
            detail["valuation_incomplete"]=D(s["qty"])>0
            s["pending"]=None
        s["last"]=stamp
        return append(db,stamp,reason,s,detail,n,prev)


def offline_stop(entry, low, opening, qty, size):
    """Scenario for the first missed triggering bar, never book as a real fill."""
    px=resting_stop(entry,low,opening)
    return None if px is None else execution("sell",qty,px,size,True)


def cycle(db,killfile):
    if not killfile.exists():
        state,_,_=recover(db)
        due=cap.now()%DAY<60000 and not state["halt"] and not D(state["qty"]) and not state["pending"]
        sources=("btc_daily","eth_daily","kraken_book") if due else ("kraken_book",)
        for source in sources:
            if killfile.exists(): break
            cap.collect(db,source)
            time.sleep(2.05)
    return tick(db,cap.now(),killfile.exists())


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("database",type=Path)
    p.add_argument("--init",action="store_true")
    p.add_argument("--cycles",type=int,default=0,help="bounded polls, e.g. 60000 covers seven days")
    args=p.parse_args()
    require(0<=args.cycles<=86400,"cycle limit")
    db=cap.connect(args.database)
    if args.init: initialize(db)
    cap.verify(db)
    current,_,_=recover(db)
    print(cap.encode(dict(mode="DIAGNOSTIC ONLY",state=current)))
    for i in range(args.cycles):
        if current["halt"] and not needs_exit(current): break
        if i: time.sleep(12.1)
        record=cycle(db,args.database.with_suffix(".STOP"))
        current=record["state"]
        print(cap.encode(record),flush=True)
    db.close()
