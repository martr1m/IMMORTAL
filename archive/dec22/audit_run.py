"""Read-only secondary audit of the flat Kraken component. No trading imports."""
import hashlib
import json
import math
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

COUNT = 11520
STEP = 15000


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate(events):
    origin = None
    previous_utc = last_utc = 0
    slot = restarts = 0
    previous = last_receipt = last_tick = worst = 0
    ended = False
    for row in events:
        check(not ended, "trailing activity")
        dt = datetime.fromisoformat(row["utc"])
        check(dt.utcoffset() == timedelta(), "not UTC")
        now = round(dt.timestamp()*1000)
        seconds = row["elapsed"]
        check(type(seconds) in (int,float) and math.isfinite(seconds) and seconds >= 0, "elapsed")
        elapsed = round(seconds*1000)
        status = row["status"]
        receipt = row["received_ms"]
        if origin is None:
            check(status == "starting" and elapsed < 1000 and row["slots"] == 0
                  and receipt is None, "missing start")
            origin = now-elapsed
            previous_utc = now
            last_utc = origin
            previous = elapsed
            continue
        check(now >= previous_utc and elapsed >= previous and abs(now-origin-elapsed) <= 1000, "clock jump")
        previous = elapsed
        previous_utc = now
        if status == "fresh":
            check(type(receipt) is int and last_receipt < receipt < now and now-receipt <= 30000,
                  "receipt reuse or stale")
            check(slot*STEP <= elapsed < (slot+1)*STEP and slot < COUNT, "missed window")
            check(receipt >= origin+slot*STEP-1000, "prior slot data")
            worst = max(worst, elapsed-last_tick, now-last_utc)
            last_utc = now
            last_tick, last_receipt = elapsed, receipt
            slot += 1
        elif status == "Kraken component ended, independent audit required":
            check(slot == COUNT and COUNT*15 <= seconds <= COUNT*15+1
                  and COUNT*STEP <= now-origin <= COUNT*STEP+1000,
                  "incomplete interval")
            worst = max(worst, elapsed-last_tick, now-last_utc)
            last_utc = now
            ended = True
        else:
            check(status == "timeout" or (status.startswith("exit ") and
                  int(status[5:]) not in (0,42)), "halt or unexpected event")
            restarts += 1
            check(restarts <= 3 and slot*STEP <= elapsed < (slot+1)*STEP, "restart limit")
        check(type(row["slots"]) is int and row["slots"] == slot, "counter mismatch")
        check(receipt == last_receipt or (not last_receipt and receipt is None), "receipt mismatch")
    check(ended and worst <= 30000, "unfinished or gap")
    return dict(component="Kraken only", slots=slot, max_gap_ms=worst, restarts=restarts,
                elapsed_ms=previous, acceptance="other venues and external clock unverified")


def audit(root: Path):
    check(not (root/"HALTED").exists(), "terminal latch")
    rows = [json.loads(line) for line in (root/"events.jsonl").read_text("utf8").splitlines()]
    result = validate(rows)
    db = sqlite3.connect((root/"run.db").resolve().as_uri()+"?mode=ro", uri=True)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN")
        check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "database integrity")
        chain, last = "genesis", -1
        ticks = iter(r for r in rows if r["status"] == "fresh")
        n = 0
        for idx, stamp, body, actual in db.execute("SELECT * FROM journal ORDER BY n"):
            n += 1
            chain = digest(f"{chain}|{n}|{stamp}|{body}".encode())
            check(n == idx and actual == chain and stamp > last, "journal chain")
            last = stamp
            record = json.loads(body)
            state = record["state"]
            check(state["last"] == stamp and state["pending"] is None and not state["halt"]
                  and state["qty"] == "0" and state["cash"] == "10000"
                  and record["mode"] == "DIAGNOSTIC ONLY", "nonflat")
            if n == 1:
                check(stamp == 0 and record["reason"] == "INITIALIZED", "genesis")
                continue
            tick = next(ticks, None)
            ev = record["evidence"]
            check(tick and record["reason"] == "flat heartbeat" and ev["slot"] == n-2
                  and ev["received"] == tick["received_ms"], "slot linkage")
            check(0 < stamp-ev["received"] <= 30000 and
                  stamp <= round(datetime.fromisoformat(tick["utc"]).timestamp()*1000), "lookahead")
            data = db.execute("""SELECT r.data,e.available,e.body FROM events e
                JOIN fetch f ON f.id=e.fetch_id JOIN raw r ON r.hash=f.hash
                WHERE e.source='kraken_book' AND f.source=e.source AND e.key=?
                AND f.received=e.received AND f.status='ok' AND f.hash=? AND e.received=?""",
                (str(ev["received"]),ev["raw"],ev["received"])).fetchall()
            check(len(data)==1, "missing book")
            raw, available, normalized = data[0]
            check(ev["received"] <= available < stamp and digest(raw)==ev["raw"], "raw timing")
            import market
            book = market.parse("kraken_book",raw,ev["received"])[0][2]
            check(json.loads(normalized) == book and all(
                0 <= stamp-book[s+"_updated_ms"] <= 30000 for s in ("bid","ask")), "quote age")
        check(n == COUNT+1 and db.execute("SELECT n,chain FROM head").fetchall()==[(n,chain)], "tail")
        check(not db.execute("SELECT 1 FROM issues LIMIT 1").fetchone(), "review capture issues")
        result["chain"] = chain
        return result
    finally:
        db.close()


if __name__ == "__main__":
    import sys
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
