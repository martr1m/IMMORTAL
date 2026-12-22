import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import sqlite3
import watch
import capture
import paper
import stress
import audit_run
from test_paper import book, T


class AuditTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = capture.connect(self.root/"scratch.db")
        self.addCleanup(self.db.close)

    def test_full_schedule(self):
        self.assertEqual(audit_run.validate(stress.schedule())["slots"],17280)

    def test_tail(self):
        watch.tail_ok(259200,259185,259200000,259185000)
        for args in [(259231,259185,259231000,259185000),
                     (259200,259169,259200000,259185000),
                     (259200,259185,259200000,259169999)]:
            with self.assertRaises(ValueError):
                watch.tail_ok(*args)

    def test_damaged_stream(self):
        rows = list(stress.schedule())
        for i in (0,1,8000,17280,17281):
            with self.assertRaises(ValueError):
                audit_run.validate(rows[:i]+rows[i+1:])
        for change in (dict(received_ms=rows[1]["received_ms"]),dict(elapsed=23),
                       dict(status="HALT"),dict(slots=1)):
            with self.assertRaises(ValueError):
                audit_run.validate(rows[:2]+[dict(rows[2],**change)]+rows[3:])

    def test_restart_limit(self):
        rows = list(stress.schedule())
        bad = dict(rows[0],status="timeout")
        self.assertEqual(audit_run.validate(rows[:1]+3*[bad]+rows[1:])["restarts"],3)
        with self.assertRaises(ValueError):
            audit_run.validate(rows[:1]+4*[bad]+rows[1:])

    def test_commit_before_ack(self):
        def crash(db, source):
            book(db,T+1)
            raise InterruptedError
        with patch.object(capture,"collect",side_effect=crash) as fetch:
            with patch.object(capture,"now",return_value=T), self.assertRaises(InterruptedError):
                watch.request_slot(self.db,0)
            with patch.object(capture,"now",return_value=T+2):
                watch.request_slot(self.db,0)
            self.assertEqual(fetch.call_count,1)

    def test_interrupted_reservation(self):
        def crash(db, source):
            capture.reserve(db,source,T,12)
            raise InterruptedError
        with patch.object(capture,"collect",side_effect=crash) as fetch:
            with self.assertRaises(InterruptedError):
                watch.request_slot(self.db,0)
            with self.assertRaisesRegex(ValueError,"ambiguous"):
                watch.request_slot(self.db,0)
            self.assertEqual(fetch.call_count,1)

    def test_terminal(self):
        path = self.root/"test"
        with patch.object(watch,"supervise",side_effect=ValueError("fixture")):
            with self.assertRaises(ValueError):
                watch.run(path)
        with self.assertRaisesRegex(ValueError,"terminal latch"):
            watch.worker(path,0)
        self.assertIn("STALE",(path/"health.html").read_text())

    def test_expired_legacy(self):
        book(self.db,T-29999)
        with self.assertRaisesRegex(ValueError,"expired"):
            paper.quote(self.db,T+1)

    def test_mutated_journal(self):
        with patch.object(audit_run,"COUNT",4):
            stress.stress(self.root)
            db = sqlite3.connect(self.root/"run.db")
            with db:
                db.execute("DELETE FROM journal WHERE n=3")
            db.close()
            with self.assertRaisesRegex(ValueError,"chain"):
                audit_run.audit(self.root)
