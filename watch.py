"""Diagnostic only. One fresh journal per rehearsal. No signals or order path."""
import json
import subprocess
import sys
import time
from pathlib import Path
from html import escape
from datetime import datetime, timezone
import capture as c
import market
import paper as p

STEP = 15
SLOTS = 17280


def pulse(db, slot, stamp, stop=False):
    with db:
        db.execute("BEGIN IMMEDIATE")
        state, n, prev = p.recover(db)
        p.require(n == slot+1 and state["last"] < stamp, "replay or missing slot")
        p.require(not state["halt"] and not state["pending"] and state["qty"] == "0"
                  and state["cash"] == "10000", "not a flat diagnostic")
        detail = {"slot": slot}
        try:
            p.require(not stop, "STOP")
            p.require(not slot or stamp-state["last"] <= p.TTL, "monitor gap")
            received, bid, ask, _, _ = p.quote(db, stamp)
            fid = p.latest(db, "kraken_book", stamp, p.TTL)
            h, raw, body, arrival, available = db.execute("""
                SELECT f.hash,r.data,e.body,e.received,e.available FROM fetch f
                JOIN raw r ON r.hash=f.hash JOIN events e ON e.fetch_id=f.id
                WHERE f.id=? AND e.source='kraken_book'""", (fid,)).fetchone()
            parsed = market.parse("kraken_book", raw, received)[0][2]
            p.require(c.digest(raw) == h and arrival == received and received <= available < stamp
                      and parsed == json.loads(body), "raw mismatch")
            for side in ("bid", "ask"):
                p.require(0 <= stamp-parsed[side+"_updated_ms"] <= p.TTL, "expired level")
            detail.update(received=received, spread=str(ask-bid), raw=h)
        except (ValueError, ArithmeticError, TypeError, IndexError, KeyError) as exc:
            state["halt"] = str(exc) or "invalid feed"
        state["last"] = stamp
        return p.append(db, stamp, state["halt"] or "flat heartbeat", state, detail, n, prev)


def worker(root, slot):
    path = root/"run.db"
    p.require(path.is_file(), "missing journal")
    db = c.connect(path)
    try:
        state, n, _ = p.recover(db)
        if n == slot+2:
            # Recovery after commit and before acknowledgement.
            body = json.loads(db.execute("SELECT body FROM journal WHERE n=?", (n,)).fetchone()[0])
            p.require(body["evidence"]["slot"] == slot, "wrong slot")
            return body
        p.require(n == slot+1 and not state["halt"], "halt or rollback")
        stop = root/"STOP"
        if not stop.exists():
            status = c.collect(db, "kraken_book")
            p.require(status == "ok", "feed "+status)
            time.sleep(.01)
        return pulse(db, slot, c.now(), stop.exists())
    finally:
        db.close()


def supervise(command, log, retries, deadline):
    while True:
        remaining = deadline-time.monotonic()
        p.require(remaining > 0, "worker deadline")
        try:
            result = subprocess.run(command, timeout=min(10, remaining), capture_output=True,
                                    text=True, check=False)
            if result.returncode == 0:
                return json.loads(result.stdout), retries
            p.require(result.returncode != 42, "worker rejected "+result.stdout.strip())
            error = "exit "+str(result.returncode)
        except subprocess.TimeoutExpired:
            error = "timeout"
        log(error)
        p.require(retries > 0, "restart budget")
        retries -= 1
        time.sleep(.1)


def run(root):
    # Kraken component only. No automatic start or inference of acceptance.
    root.mkdir(exist_ok=False)
    start = time.monotonic()
    utc = c.now()
    good = 0
    retries = 3
    last = None
    errors = []

    def log(msg):
        nonlocal last
        now = datetime.now(timezone.utc).isoformat()
        if msg not in ("fresh", "starting") and not msg.startswith("Kraken component ended"):
            errors.append(now+" "+msg)
        data = dict(utc=now, elapsed=time.monotonic()-start, slots=good,
                    received_ms=last, status=msg)
        with (root/"events.jsonl").open("a", encoding="utf8") as f:
            print(c.encode(data), file=f, flush=True)
        temp = root/"page.tmp"
        temp.write_text('<meta name="viewport" content="width=device-width"><meta http-equiv="refresh" content="15">'
                        '<style>body{background:#10080b;color:white;font:18px system-ui}pre{white-space:pre-wrap}</style>'
                        '<h1>Diagnostic only / Kraken</h1>Snapshot expires after 30 seconds<pre>'+
                        escape(json.dumps(dict(data, errors=errors), indent=2))+'</pre>', encoding="utf8")
        temp.replace(root/"health.html")

    try:
        log("starting")
        db = c.connect(root/"run.db")
        p.initialize(db)
        db.close()
        prior = start
        for slot in range(SLOTS+1):
            due = start+slot*STEP
            while time.monotonic() < due:
                p.require(not (root/"STOP").exists(), "STOP")
                time.sleep(min(.25, max(0, due-time.monotonic())))
            p.require(not (root/"STOP").exists(), "STOP")
            elapsed = time.monotonic()-start
            p.require(abs(c.now()-utc-1000*elapsed) <= 1000, "clock discontinuity")
            if slot == SLOTS:
                p.require(c.now()-utc >= SLOTS*STEP*1000, "short UTC interval")
                break
            cmd = [sys.executable, "-B", str(Path(__file__).resolve()), "_worker", str(root), str(slot)]
            body, retries = supervise(cmd, log, retries, due+14)
            p.require(not (root/"STOP").exists(), "STOP")
            p.require(not body["state"]["halt"], body["reason"])
            last = body["evidence"]["received"]
            current = time.monotonic()
            p.require(current-due < STEP and current-prior <= 30 and 0 < c.now()-last <= p.TTL,
                      "late heartbeat")
            prior = current
            good += 1
            log("fresh")
        log("Kraken component ended, independent audit required")
    except BaseException as exc:
        log("HALT "+str(exc))
        raise


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "_worker":
        try:
            print(c.encode(worker(Path(sys.argv[2]), int(sys.argv[3]))))
        except Exception as exc:
            print(type(exc).__name__, str(exc))
            sys.exit(42)
    elif len(sys.argv) == 3 and sys.argv[1] == "--kraken-component":
        run(Path(sys.argv[2]).resolve())
    else:
        sys.exit("Requires a new directory and separate operator preflight. See docs/SOAK.md")
