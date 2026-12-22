"""External observer. No network calls, strategy imports, or order interfaces."""
import ctypes
import json
import os
from pathlib import Path
import time
from datetime import datetime, timezone


def clocks():
    k = ctypes.windll.kernel32
    k.GetTickCount64.restype = ctypes.c_ulonglong
    awake = ctypes.c_ulonglong()
    before = k.GetTickCount64()
    if not k.QueryUnbiasedInterruptTime(ctypes.byref(awake)):
        raise OSError("awake clock unavailable")
    after = k.GetTickCount64()
    if not 0 <= after-before <= 32:
        raise ValueError("clock sample uncertainty")
    return (time.time_ns()//1000000, after, awake.value//10000)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def continuity(start, previous, current):
    wall, boot, awake = current
    require(all(a >= b for a,b in zip(current, previous)), "reversed clock")
    require(boot-previous[1] <= 3000, "observer gap")
    require(abs(wall-start[0]-(boot-start[1])) <= 1000, "clock shift")
    require(abs(boot-start[1]-(awake-start[2])) <= 100, "possible suspend")


def observe(child, root: Path, start, sample=clocks, pause=time.sleep):
    """Parent must be an owned Popen. Never resume a directory after a failure."""
    previous = start
    last = start[1]
    count = offset = 0
    last_receipt = 0
    done = False
    began = False
    path = root/"events.jsonl"
    evidence = root.parent/"observer.jsonl"
    def write(status, current):
        with evidence.open("a",encoding="utf8") as stream:
            print(json.dumps(dict(status=status, clocks=current, slots=count, run=root.parent.name)),file=stream,flush=True)
            os.fsync(stream.fileno())
    try:
        evidence.touch(exist_ok=False)
        write("armed",start)
        while True:
            exitcode = child.poll()
            current = sample()
            continuity(start,previous,current)
            previous = current
            require(not any((root/name).exists() for name in ("HALTED","STOP")), "stop marker")
            require(current[1]-last <= 30000, "no progress")
            if path.exists():
                with path.open("rb") as log:
                    require(log.seek(0,2) >= offset, "truncated log")
                    log.seek(offset)
                    for _ in range(10):
                        line = log.readline(8193)
                        require(len(line) <= 8192, "oversize event")
                        if not line.endswith(b"\n"):
                            require(not line or exitcode is None,"partial final event")
                            break
                        offset = log.tell()
                        event = json.loads(line)
                        status = event["status"]
                        require(not done,"post terminal activity")
                        if not began:
                            require(status=="starting" and event["slots"]==0,"missing start")
                            began = True
                        elif status=="fresh":
                            receipt = event["received_ms"]
                            require(type(receipt) is int and last_receipt < receipt <= current[0]
                                    and current[0]-receipt <= 30000,"stale receipt")
                            count += 1
                            last_receipt = receipt
                            last = current[1]
                        elif status=="Kraken component ended, independent audit required":
                            require(count==11520 and current[1]-start[1]>=172800000,
                                    "premature terminal")
                            done = True
                        else:
                            require(status=="timeout" or status.startswith("exit "), "monitor error")
                        require(event["slots"]==count,"counter mismatch")
                    else:
                        raise ValueError("observer backlog")
            if exitcode is not None:
                require(exitcode==0 and done, "supervisor exited early")
                write("component ended, separate audit required",current)
                return
            if current[1]-start[1] > 172830000:
                raise ValueError("supervisor overrun")
            write("observing",current)
            pause(1)
    except BaseException as exc:
        if root.is_dir():
            (root/"STOP").touch()
            (root/"HALTED").touch()
        if isinstance(exc,FileExistsError):
            raise
        write("invalid: "+type(exc).__name__+" "+str(exc)[:80],previous)
        raise
