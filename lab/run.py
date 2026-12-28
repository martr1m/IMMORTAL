"""Prospective single-market paper research. Fixed configuration and bounded storage."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from contextlib import closing

BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent))
from lab import feed, study

H=study.H
STATE=Path('/var/lib/paper-scout')
NAMES=('run.py','study.py','feed.py','crosscheck.py')
def sha(b):
    return hashlib.sha256(b).hexdigest()

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False,default=str)

def check(ok,message):
    if not ok:
        raise ValueError(message)

def fingerprint():
    return sha(''.join(sha((BASE/f).read_bytes()) for f in NAMES).encode())

def guard():
    check(os.getuid()!=0 and sys.flags.isolated, 'unprivileged isolated execution required')
    cg=Path('/sys/fs/cgroup')/Path('/proc/self/cgroup').read_text().strip().split('::')[-1].lstrip('/')
    q,t=map(int,(cg/'cpu.max').read_text().split())
    check(0<20*q<=t and int((cg/'memory.max').read_text())<=50331648
          and int((cg/'memory.swap.max').read_text())==0 and int((cg/'pids.max').read_text())<=4,'limits')
    space=os.statvfs('/var/lib' if sys.argv[1:] in (['probe'],['offline-check']) else STATE)
    ram=int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])
    check(ram>=327680 and os.getloadavg()[0]<.5 and space.f_bavail*space.f_frsize>=2**32
          and space.f_favail>=10000,'resources')
    for key,cap in [('memory',.1),('io',1),('cpu',5)]:
        check(float(Path('/proc/pressure',key).read_text().split('avg300=')[1].split()[0])<cap,'pressure')

def connect(path):
    db=sqlite3.connect(path,timeout=1)
    db.execute('PRAGMA cache_size=-512')
    db.execute('PRAGMA max_page_count=8192')
    db.execute('PRAGMA synchronous=FULL')
    db.execute('CREATE TABLE IF NOT EXISTS events(h INTEGER PRIMARY KEY, body TEXT NOT NULL, digest TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL)')
    return db

def add(db, now, collect):
    h=now//H
    check(0<=now-h*H<=115000,'outside window')
    with db:
        db.execute('BEGIN IMMEDIATE')
        first,last=db.execute('SELECT min(h),max(h) FROM events').fetchone()
        pin=fingerprint()
        if last is None:
            db.execute("INSERT INTO meta VALUES ('version',?)",(pin,))
            first=h
        else:
            check(db.execute("SELECT v FROM meta WHERE k='version'").fetchone()==(pin,),'changed code')
            check(db.execute("SELECT v FROM meta WHERE k='head'").fetchone()==
                  db.execute('SELECT digest FROM events WHERE h=?',(last,)).fetchone(),'history truncated')
            check(h>=last,'clock reversal')
            if last==h or h>((first+71)//48)*48+study.N*48-24:
                return 'no-op'
            pin=db.execute('SELECT digest FROM events WHERE h=?',(last,)).fetchone()[0]
        try:
            r=collect()
            feed.validate(r)
            check(now<=r['start_ms']<=h*H+120000,'capture window')
            body=canonical(r)
        except (ValueError,OSError,TimeoutError):
            body='null'
        digest=sha(f'{pin}|{h}|{body}'.encode())
        db.execute('INSERT INTO events VALUES(?,?,?)',(h,body,digest))
        db.execute("INSERT OR REPLACE INTO meta VALUES('head',?)",(digest,))
        return 'failed' if body=='null' else 'recorded'

def review(db,full=True,asof=None):
    pin=fingerprint()
    check(db.execute("SELECT v FROM meta WHERE k='version'").fetchone()==(pin,),'changed code')
    first=last=None
    bad=missing=0
    for h,body,digest in db.execute('SELECT h,body,digest FROM events ORDER BY h'):
        if first is None:
            first=h
        else:
            missing+=h-last-1
        bad+=body=='null'
        check(sha(f'{pin}|{h}|{body}'.encode())==digest,'history mismatch')
        pin=digest
        last=h
    check(last is not None and db.execute("SELECT v FROM meta WHERE k='head'").fetchone()==(pin,),'history truncated')
    def get(h):
        row=db.execute('SELECT body FROM events WHERE h=?',(h,)).fetchone()
        return json.loads(row[0]) if row else None
    r=dict(first_hour=first,last_hour=last,chain=pin,failed=bad,missing=missing,
           observations=last-first+1-bad-missing,market='Kraken BTC/USD',paper=True)
    # Same-quote spread and friction only. No future return observation.
    from decimal import Decimal as D
    estimates=[]
    shallow=0
    for h in range(max(first,last-23),last+1):
        q=study.read(get,h)
        if q is None:
            continue
        buy=study.executable(q,True,1)[1]
        sell=study.executable(q,False,1)[1]
        estimates.append(10000*(buy-sell)/study.mid(q))
        shallow+=min(D(q['bid_size']),D(q['ask_size']))*buy < 2500
    if estimates:
        avg=sum(estimates)/len(estimates)
        r['cost_snapshot']=dict(hours=len(estimates),under_reference_size=shallow,
            assumed_round_trip_bp=avg,three_times_bp=3*avg,initial_dollar_hurdle=3*avg/4)
    if full:
        horizon=((first+71)//48)*48+study.N*48-24
        if asof is not None and asof>horizon and last<horizon:
            r['missing']+=horizon-last
            r['trailing_gap']=horizon-last
            r['study']=dict(last_exit_hour=horizon,status='BLOCKED',reason='missed final capture',
                            formal=False,approved=False)
        else:
            r['study']=study.screen(get,first,last)
    return r

def main():
    import fcntl
    guard()
    if sys.argv[1:]==['probe']:
        feed.validate(feed.collect())
        print('Public quote validated. No observation retained.')
        return
    if sys.argv[1:]==['offline-check']:
        check(os.listdir('/sys/class/net')==['lo'],'unexpected network')
        with closing(connect(':memory:')) as db:
            check(db.execute('SELECT count(*) FROM events').fetchone()==(0,),'database')
        print('Isolation checked')
        return
    with (STATE/'lock').open('a') as lock, closing(connect(STATE/'journal.db')) as db:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if sys.argv[1:]==['collect']:
            status=add(db,time.time_ns()//1000000,feed.collect)
            print(status)
            if status=='failed':
                raise SystemExit(75)
        elif sys.argv[1:]==['report']:
            old=STATE/'report.json'
            if old.exists():
                previous=json.loads(old.read_bytes())
                if previous['last_hour']>=previous['study']['last_exit_hour']:
                    check(review(db,False)['chain']==previous['chain'],'closed journal changed')
                    print('closed')
                    return
            r=review(db,asof=time.time_ns()//1000000//H)
            temp=STATE/'next.json'
            temp.write_text(canonical(r))
            temp.replace(STATE/'report.json')
            print(canonical({k:r[k] for k in ('last_hour','failed','missing','observations')}))
        else:
            raise SystemExit('invalid mode')

if __name__=='__main__':
    main()
