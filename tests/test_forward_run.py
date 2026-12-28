from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from lab import run

H=run.H

def quote(i):
    t=i*H
    return dict(start_ms=t,server_ms=t,recv_ms=t+25,bid_ms=t,ask_ms=t,seq=None,
                bid='10000',ask='10001',ask_size='1',bid_size='2')


class Journal(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'db'
        self.db=run.connect(self.path)
        self.addCleanup(self.db.close)
        self.one(480000)

    def one(self,h):
        return run.add(self.db,h*H,lambda:quote(h))

    def test_restart(self):
        self.db.close()
        self.db=run.connect(self.path)
        self.addCleanup(self.db.close)
        self.assertEqual(self.one(480000),'no-op')
        self.one(480002)
        r=run.review(self.db)
        self.assertEqual(r['observations'],2)
        self.assertEqual(r['missing'],1)
        self.assertGreater(r['cost_snapshot']['three_times_bp'],570)
        self.assertNotIn('base',r['study']['books']['pressure'])

    def test_clock_and_fingerprint(self):
        with self.assertRaises(ValueError): self.one(479999)
        with patch.object(run,'fingerprint',return_value='changed'):
            with self.assertRaises(ValueError): self.one(480001)
        with self.assertRaises(ValueError): run.add(self.db,480001*H+116000,lambda:None)

    def test_failure_record(self):
        def fail():
            raise TimeoutError('offline')
        self.assertEqual(run.add(self.db,480001*H,fail),'failed')
        self.assertEqual(self.one(480001),'no-op')
        self.assertEqual(run.review(self.db)['failed'],1)

    def test_damage(self):
        self.one(480001)
        self.db.execute("UPDATE events SET body='null' WHERE h=480000")
        with self.assertRaises(ValueError):run.review(self.db)
        self.db.rollback()
        self.db.execute('DELETE FROM events WHERE h=480001')
        with self.assertRaises(ValueError):run.review(self.db)

    def test_interrupt(self):
        def stop():raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):run.add(self.db,480001*H,stop)
        self.assertEqual(self.one(480001),'recorded')

    def test_late_close(self):
        r=run.review(self.db,asof=500000)
        self.assertGreater(r['trailing_gap'],0)
        self.assertEqual(r['study']['status'],'BLOCKED')
