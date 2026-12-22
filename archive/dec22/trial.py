"""Windows-only, Kraken-only, diagnostic only. No network on import."""
import ctypes
import datetime as dt
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import urllib.request as url
import uuid
import audit_run
import capture
import guard
import market
import watch
from guard import require

HERE=Path(__file__).resolve().parent
HOST="api.kraken.com"


def time_bound(before,after,second):
    require(type(second) is int and 0<=after-before<1000 and
            max(abs(second*1000-after),abs((second+1)*1000-before))<=1000,"clock uncertainty")


def check_host():
    require(shutil.disk_usage(HERE).free>=10*1024**3,"disk")
    power=(ctypes.c_ubyte*12)()
    require(ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(power)) and power[0]==1,"AC required")
    guard.clocks()
    socket.getaddrinfo(HOST,443,type=socket.SOCK_STREAM)
    system=ctypes.create_unicode_buffer(1024)
    require(0<ctypes.windll.kernel32.GetSystemDirectoryW(system,len(system))<len(system),"system path")
    status=subprocess.run([str(Path(system.value)/"w32tm.exe"),"/query","/status"],capture_output=True,timeout=6)
    require(status.returncode==0 and b"Leap Indicator: 0" in status.stdout,"clock status unavailable")
    opener=url.build_opener(url.ProxyHandler({}),capture.NoRedirect())
    def get(endpoint):
        with opener.open("https://"+HOST+"/0/public/"+endpoint,timeout=5) as stream:
            raw=stream.read(65537)
            require(len(raw)<=65536 and stream.status==200,"response")
            return raw
    before=capture.now()
    info=json.loads(get("Time"))
    after=capture.now()
    require(info["error"]==[],"server time")
    time_bound(before,after,info["result"]["unixtime"])
    time.sleep(2.1)
    raw=get("Depth?pair=XBTUSD&count=1")
    received=capture.now()
    book=market.parse("kraken_book",raw,received)[0][2]
    require(all(0<=received-book[k+"_updated_ms"]<=30000 for k in ("bid","ask")),"stale levels")
    return dict(time_before=before,time_after=after,server_time=info["result"]["unixtime"],
                book_received=received,book_hash=capture.digest(raw))


def verify(folder):
    root=folder/"component"
    require(not (root/"STOP").exists() and not (root/"HALTED").exists(),"invalid run")
    events=root/"events.jsonl"
    lines=events.read_text().splitlines()
    times=[round(dt.datetime.fromisoformat(json.loads(v)["utc"]).timestamp()*1000) for v in (lines[0],lines[-1])]
    initial=prev=None
    count=0
    complete=False
    with (folder/"observer.jsonl").open() as f:
        for line in f:
            row=json.loads(line)
            require(not complete and row["run"]==folder.name,"wrong observer")
            clocks=row["clocks"]
            if initial is None:
                initial=prev=clocks
                require(row["status"]=="armed" and row["slots"]==0 and 0<=times[0]-clocks[0]<=10000,"start")
            else:
                guard.continuity(initial,prev,clocks)
                require(count<=row["slots"]<=count+1,"lost slots")
                complete=row["status"]=="component ended, separate audit required"
                require(complete or row["status"]=="observing","halt")
            count=row["slots"]
            prev=clocks
    require(complete and count==11520 and prev[1]-initial[1]>=172800000 and
            0<=prev[0]-times[1]<=5000,"incomplete observer")
    return audit_run.audit(root)


def component(root):
    for _ in range(100):
        if (root.parent/"observer.jsonl").exists() and (root.parent/"observer.jsonl").stat().st_size:
            watch.lease(root)
            return watch.run(root)
        time.sleep(.05)
    raise ValueError("observer failed to arm")


def start():
    evidence=check_host()
    time.sleep(2.1)
    folder=HERE/("trial-"+uuid.uuid4().hex)
    folder.mkdir()
    (folder/"preflight.json").write_text(json.dumps(evidence))
    root=folder/"component"
    print("Diagnostic component only. Folder",folder.name,flush=True)
    origin=guard.clocks()
    with subprocess.Popen([sys.executable,"-B",str(Path(__file__).resolve()),"_component",str(root)]) as child:
        guard.observe(child,root,origin)
    result=verify(folder)
    (folder/"component-review.json").write_text(json.dumps(result))
    print(result)


if __name__=="__main__":
    if sys.argv[1:]==["--check"]:
        print(check_host())
    elif sys.argv[1:]==["--authorized-kraken-trial"]:
        start()
    elif len(sys.argv)==3 and sys.argv[1]=="_component":
        component(Path(sys.argv[2]))
    else:
        sys.exit("Read README.md. No action taken.")
