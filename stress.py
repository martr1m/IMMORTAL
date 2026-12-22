"""Accelerated evidence fixture. No requests, signals or trading decisions."""
from datetime import datetime,timezone
import json
from pathlib import Path
import tempfile
import time
import statistics
import audit_run as a
import paper as p
import market
import capture as c

BASE = 1728000000000


def event(slot):
    elapsed = slot*15+.2
    return dict(utc=datetime.fromtimestamp(BASE/1000+elapsed,timezone.utc).isoformat(),
                elapsed=elapsed, slots=slot+1, received_ms=BASE+slot*15000+100, status="fresh")


def schedule():
    yield dict(event(0),slots=0,elapsed=0,utc=datetime.fromtimestamp(BASE/1000,timezone.utc).isoformat(),
               received_ms=None,status="starting")
    for i in range(a.COUNT):
        yield event(i)
    yield dict(event(a.COUNT-1),elapsed=a.COUNT*15,utc=datetime.fromtimestamp(
        BASE/1000+a.COUNT*15,timezone.utc).isoformat(),status="Kraken component ended, independent audit required")


def stress(root):
    start = time.monotonic()
    db = c.connect(root/"run.db")
    p.initialize(db)
    state,n,h = p.recover(db)
    with (root/"events.jsonl").open("w") as f:
        for tick in schedule():
            print(c.encode(tick),file=f)
            if tick["status"] != "fresh":
                continue
            t = tick["received_ms"]
            raw = c.encode({"error":[],"result":{"XXBTZUSD":{
                "bids":[["99","2",t//1000]],"asks":[["101","2",t//1000]]}}}).encode()
            if c.ingest(db,"kraken_book","fixture",t-1,t,raw,market.parse,lambda:t+1)!="ok":
                raise ValueError("fixture")
            state["last"] = t+2
            with db:
                p.append(db,t+2,"flat heartbeat",state,dict(received=t,slot=n-1,spread="2",raw=c.digest(raw)),n,h)
                n,h=db.execute("SELECT n,chain FROM head").fetchone()
    times=[]
    for i in range(3):
        t0=time.monotonic()
        p.recover(db)
        times.append(time.monotonic()-t0)
    db.close()
    t0=time.monotonic()
    result=a.audit(root)
    result.update(audit_seconds=time.monotonic()-t0,fixture_wall_seconds=time.monotonic()-start,
                  median_final_recover_seconds=statistics.median(times),mode="SYNTHETIC ONLY",
                  database_bytes=(root/"run.db").stat().st_size)
    return result


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(stress(Path(tmp)),indent=2))
