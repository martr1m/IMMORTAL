"""Local evidence journal. Only fixed public GETs. No credentials or trading API."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import time
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request
from urllib.error import HTTPError
from datetime import date

LIMIT = 8_000_000
OI_URL = ("https://publicreporting.cftc.gov/resource/6dca-aqww.json?"
          "cftc_contract_market_code=133741&$order=report_date_as_yyyy_mm_dd%20DESC&$limit=8")


def open_interest(source,raw,received):
    for item in json.loads(raw):
        day = date.fromisoformat(item["report_date_as_yyyy_mm_dd"][:10])
        count = int(item["open_interest_all"])
        if item["cftc_contract_market_code"] != "133741" or count < 0:
            raise ValueError("CFTC contract")
        yield day.isoformat(),None,dict(report_day=str(day),contracts=count)


def now():
    return time.time_ns() // 1_000_000


def encode(obj):
    return json.dumps(obj, allow_nan=False, sort_keys=True, separators=(",", ":"))


def digest(raw):
    return sha256(raw).hexdigest()


def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA synchronous=FULL")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS raw(hash TEXT PRIMARY KEY, data BLOB NOT NULL);
    CREATE TABLE IF NOT EXISTS fetch(id INTEGER PRIMARY KEY, source TEXT, url TEXT,
        started INTEGER, received INTEGER, hash TEXT REFERENCES raw, status TEXT);
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, source TEXT, key TEXT,
        published INTEGER, received INTEGER, available INTEGER, body TEXT, hash TEXT,
        fetch_id INTEGER REFERENCES fetch, previous INTEGER REFERENCES events);
    CREATE INDEX IF NOT EXISTS versions ON events(source,key,id);
    CREATE INDEX IF NOT EXISTS arrivals ON events(source,available);
    CREATE TABLE IF NOT EXISTS issues(source TEXT, stamp INTEGER, kind TEXT, info TEXT);
    CREATE TABLE IF NOT EXISTS poll(source TEXT PRIMARY KEY, next INTEGER);
    """)
    return db


def issue(db, source, stamp, kind, info=""):
    db.execute("INSERT INTO issues VALUES(?,?,?,?)",(source,stamp,kind,str(info)))


def reserve(db, source, stamp, period):
    # Transaction closes before I/O. A crash leaves a bounded cooldown.
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT next FROM poll WHERE source=?", (source,)).fetchone()
        if row and stamp < row[0]:
            return False
        # Host reservation is a throttle, not a request schedule.
        threshold = 30000-period*1000 if source=="host:kraken" else period*1000
        if row and stamp-row[0] > threshold:
            issue(db,source,stamp,"poll_gap_ms",stamp-row[0])
        db.execute("INSERT OR REPLACE INTO poll VALUES(?,?)",(source,stamp+period*1000))
    return True


def ingest(db,source,url,started,received,raw,parser,clock=now):
    """Retain bad responses too. Parse first, atomically commit a complete batch."""
    h = digest(raw)
    try:
        rows = list(parser(source,raw,received))
        if not rows or received < started:
            raise ValueError("empty or clock")
        seen = set()
        items = []
        for key,published,payload in rows:
            if not key or key in seen or not isinstance(payload,dict):
                raise ValueError("invalid key or body")
            seen.add(key)
            if published is not None and (type(published) is not int or published < 0):
                raise ValueError("timestamp")
            payload = {k:v for k,v in payload.items() if k!="cursor"}
            body = encode(payload)
            items.append((str(key),published,body,digest(encode([published,payload]).encode())))
        status = "ok"
    except Exception as exc:
        status = "invalid_"+type(exc).__name__
        items = []
    with db:
        db.execute("INSERT OR IGNORE INTO raw VALUES(?,?)",(h,raw))
        previous = db.execute("SELECT max(received) FROM fetch WHERE source=?",(source,)).fetchone()[0]
        if previous is not None and received<=previous:
            status="late_batch"
        fid = db.execute("INSERT INTO fetch(source,url,started,received,hash,status) VALUES(?,?,?,?,?,?)",
                         (source,url,started,received,h,status)).lastrowid
        if status != "ok":
            issue(db,source,received,status)
            return status
        if received-started > 5000:
            issue(db,source,received,"transport_ms",received-started)
        if source in ("candles","trades","kraken_candles","kraken_trades","btc_daily","eth_daily"):
            step = 86400000 if source.endswith("_daily") else 900000 if source.endswith("candles") else 1
            prior = db.execute("SELECT max(CAST(key AS INTEGER)) FROM events WHERE source=?",(source,)).fetchone()[0]
            ids = sorted(int(v[0]) for v in items)
            if prior is not None and ids[0]>prior:
                ids.insert(0,prior)
            for left,right in zip(ids,ids[1:]):
                if right-left != step:
                    issue(db,source,received,"possible_gap",f"{left}..{right}")
        for key,pub,body,eh in items:
            last = db.execute("SELECT id,hash,received FROM events WHERE source=? AND key=? ORDER BY id DESC LIMIT 1",
                              (source,key)).fetchone()
            if last and last[1]==eh:
                continue
            if last:
                issue(db,source,received,"revision",key)
            if pub is not None and pub>received:
                issue(db,source,received,"future_timestamp",key)
            available = max(clock(),received)
            db.execute("""INSERT INTO events(source,key,published,received,available,body,hash,fetch_id,previous)
                       VALUES(?,?,?,?,?,?,?,?,?)""",(source,key,pub,received,available,body,eh,fid,last[0] if last else None))
    return status


def asof(db,source,decision):
    """Last known version by key. Never restore a superseded or future version."""
    query = """SELECT key,published,received,body FROM events WHERE id IN
      (SELECT max(id) FROM events WHERE source=? AND available<? AND received<? GROUP BY key)"""
    for key,pub,received,body in db.execute(query,(source,decision,decision)):
        value = json.loads(body)
        if pub is None and source not in ("candles","kraken_candles","kraken_book","calendar","oi","btc_daily","eth_daily"):
            continue
        if pub is not None and pub>=decision:
            continue
        if source.endswith(("candles","_daily")) and value["end_ms"]>=decision:
            continue
        yield key,pub,received,value


def health(db):
    report = {}
    for source,last in db.execute("SELECT source,max(id) FROM fetch GROUP BY source"):
        received,status = db.execute("SELECT received,status FROM fetch WHERE id=?",(last,)).fetchone()
        n,latest,delay = db.execute("""SELECT count(*),max(received),max(received-published)
            FROM events WHERE source=?""",(source,)).fetchone()
        report[source] = dict(last_result=status,last_poll_ms=received,last_new_ms=latest,
            poll_age_ms=now()-received, overdue=bool(db.execute(
                "SELECT 1 FROM poll WHERE source=? AND next<?",(source,now()-30000)).fetchone()),
            versions=n,max_apparent_delay_ms=delay,issues=dict(db.execute(
                "SELECT kind,count(*) FROM issues WHERE source=? GROUP BY kind",(source,))))
    return report


def verify(db):
    if db.execute("PRAGMA integrity_check").fetchone()!=("ok",) or db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("database integrity")
    for h,b in db.execute("SELECT hash,data FROM raw"):
        if h!=digest(b):
            raise ValueError("raw hash")
    for h,p,b in db.execute("SELECT hash,published,body FROM events"):
        if h!=digest(encode([p,json.loads(b)]).encode()):
            raise ValueError("event hash")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        raise ValueError("redirect blocked")


def collect(db, source, user_agent=None):
    import news,market
    mod = news if source in news.SOURCES else market
    url,period = (OI_URL,21600) if source=="oi" else mod.SOURCES[source]
    if not url.startswith("https://") or source in ("book","trades","candles","factors"):
        raise ValueError("feed disabled for terms review")
    if source=="sec" and not user_agent:
        raise ValueError("SEC requires a locally supplied declared user agent")
    if (source.startswith("kraken_") or source.endswith("_daily")) and not reserve(db,"host:kraken",now(),2):
        return "host cooldown"
    if not reserve(db,source,now(),max(period,12)):
        return "cooldown"
    started = now()
    try:
        request = Request(url,headers={"User-Agent":user_agent or "ImmortalPersonalResearch/1.0"})
        with build_opener(ProxyHandler({}),NoRedirect()).open(request,timeout=8) as resp:
            raw = resp.read(LIMIT+1)
            if len(raw)>LIMIT:
                raise ValueError("response size")
        received = now()
    except (OSError,ValueError,HTTPError) as exc:
        status = type(exc).__name__+str(getattr(exc,"code",""))
        if hasattr(exc,"reason"):
            status += "_"+type(exc.reason).__name__
        received = now()
        with db:
            db.execute("INSERT INTO fetch(source,url,started,received,status) VALUES(?,?,?,?,?)",
                       (source,url,started,received,status))
            issue(db,source,received,"outage",status)
            if getattr(exc,"code",None)==429:
                retry=exc.headers.get("Retry-After","")
                delay=max(3600,int(retry)) if retry.isdecimal() and len(retry)<10 else 86400
                db.execute("UPDATE poll SET next=max(next,?) WHERE source=?",(received+delay*1000,source))
        return status
    return ingest(db,source,url,started,received,raw,open_interest if source=="oi" else mod.parse)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database",type=Path)
    parser.add_argument("--sources",nargs="+",default=[])
    parser.add_argument("--cycles",type=int,default=1,choices=range(1,1001),metavar="1..1000")
    parser.add_argument("--verify",action="store_true")
    args=parser.parse_args()
    db=connect(args.database)
    agent=input("Declared SEC user agent including contact: ") if "sec" in args.sources else None
    for i in range(args.cycles):
        if i: time.sleep(12)
        for source in dict.fromkeys(args.sources):
            print(source,collect(db,source,agent if source=="sec" else None),flush=True)
            if source.startswith("kraken_") or source.endswith("_daily"): time.sleep(2.05)
    if args.verify: verify(db)
    print(encode(health(db)))
    db.close()
