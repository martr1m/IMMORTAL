import json
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import URLError
import capture as c
import paper as p
import watch as w
import depth
from test_paper import book, T


class Drill(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root/"run.db"
        self.db = c.connect(self.path)
        self.addCleanup(self.db.close)
        p.initialize(self.db)

    def test_kill_uncommitted_and_recover(self):
        book(self.db,T-1)
        script = """
import os,signal,sys,sqlite3
from pathlib import Path
import capture as c, watch
path=Path(sys.argv[1])
db=c.connect(path)
flag=path.with_suffix('.once')
if not flag.exists():
    flag.touch()
    db.execute('BEGIN IMMEDIATE')
    db.execute('DELETE FROM head')
    os.kill(os.getpid(),signal.SIGKILL if hasattr(signal,'SIGKILL') else signal.SIGTERM)
print(c.encode(watch.pulse(db,0,int(sys.argv[2]))))
"""
        log = []
        start = time.monotonic()
        result, budget = w.supervise([sys.executable,"-B","-c",script,str(self.path),str(T)],
                                     log.append,3,start+14)
        self.assertEqual((len(log),budget,result["reason"]),(1,2,"flat heartbeat"))
        self.assertEqual(w.worker(self.root,0),result)
        self.assertEqual(p.recover(self.db)[1],2)
        print("isolated crash",log,"recovery seconds",round(time.monotonic()-start,4))

    def test_disconnect(self):
        book(self.db,T-1)
        with patch.object(c,"build_opener") as opener, patch.object(c,"now",return_value=T):
            opener.return_value.open.side_effect = URLError("offline")
            with self.assertRaisesRegex(ValueError,"URLError"):
                w.worker(self.root,0)
        self.assertEqual(self.db.execute("SELECT kind FROM issues").fetchone()[0],"outage")
        self.assertIn("outage",w.pulse(self.db,0,T+2)["state"]["halt"])

    def test_expired_level_at_decision(self):
        book(self.db,T-29999)
        self.assertEqual(w.pulse(self.db,0,T+1)["reason"],"expired level")

    def test_switch_latched(self):
        (self.root/"STOP").touch()
        with patch.object(c,"collect",side_effect=AssertionError):
            self.assertEqual(w.worker(self.root,0)["reason"],"STOP")
            with self.assertRaises(ValueError):
                w.worker(self.root,1)

    def test_no_lookahead(self):
        book(self.db,T)
        self.assertTrue(w.pulse(self.db,0,T)["state"]["halt"])

    def test_no_signal_at_midnight(self):
        book(self.db,T-1)
        with patch.object(p,"trend",side_effect=AssertionError):
            self.assertEqual(w.pulse(self.db,0,T)["reason"],"flat heartbeat")
        with self.assertRaises(ValueError):
            w.pulse(self.db,0,T+1)

    def test_restart_duplicate_fill(self):
        state,n,h = p.recover(self.db)
        state.update(last=T,pending=dict(at=T,side="buy",qty="1",reason="fixture"))
        with self.db:
            p.append(self.db,T,"fixture",state,{},n,h)
        book(self.db,T+1100)
        self.assertEqual(p.tick(self.db,T+1200)["reason"],"buy filled")
        self.db.close()
        db = c.connect(self.path)
        self.addCleanup(db.close)
        with self.assertRaises(ValueError):
            p.tick(db,T+1200)
        self.assertEqual(p.D(p.recover(db)[0]["qty"]),1)

    def test_raw_corrupt(self):
        book(self.db,T-1)
        with self.db:
            self.db.execute("UPDATE raw SET data=?",(b"{}",))
        self.assertTrue(w.pulse(self.db,0,T)["state"]["halt"])

    def test_depth(self):
        values = depth.estimate([(99,1),(98,9)],[(101,1),(102,9)])
        self.assertEqual(values["spread_bp"],200)
        for side in ("buy","sell"):
            self.assertEqual(values[side]["100"]["friction_usd"],1)
            self.assertEqual(values[side]["1000"]["walk_usd"],9)
            self.assertEqual(values[side]["1000"]["friction_usd"],19)
            self.assertIsNone(values[side]["10000"])
        for bad in ([],[(101,2)],[(99,2),(99,1)],[(99,0)]):
            with self.assertRaises(ValueError):
                depth.estimate(bad,[(101,1)])

    def test_supervisor_integrated(self):
        root = self.root/"component"
        clock = [0.0]

        def advance(seconds):
            clock[0] += seconds

        def collect(db, source):
            self.assertEqual(source, "kraken_book")
            book(db,c.now())
            return "ok"

        def invoke(cmd, log, retries, deadline):
            return w.worker(root,int(cmd[-1])),retries

        with patch.object(w,"SLOTS",3), patch.object(w,"supervise",invoke), \
             patch.object(c,"collect",collect), patch.object(c,"now",lambda:T+round(clock[0]*1000)), \
             patch.object(time,"monotonic",lambda:clock[0]), patch.object(time,"sleep",advance):
            w.run(root)
        rows = [json.loads(line) for line in (root/"events.jsonl").read_text().splitlines()]
        self.assertEqual([r["slots"] for r in rows],[0,1,2,3,3])
        self.assertEqual(rows[-1]["elapsed"],45)
        self.assertIn("audit required",(root/"health.html").read_text())
