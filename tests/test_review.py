import unittest
from unittest.mock import patch
import capture as c
import paper as p
import momentum as m
import calendar_null as cn
import audit_run as audit
import stress
from synthetic import fixture
from test_paper import book, T
from tempfile import TemporaryDirectory
from pathlib import Path


class Review(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.db=c.connect(self.root/"fixture.db")
        self.addCleanup(self.db.close)
        p.initialize(self.db)

    def test_clean_audit_with_real_throttle(self):
        with patch.object(audit,"COUNT",4):
            stress.stress(self.root)
            db=c.connect(self.root/"run.db")
            self.addCleanup(db.close)
            for i in range(4):
                self.assertTrue(c.reserve(db,"host:kraken",T+15000*i,2))
            self.assertFalse(c.reserve(db,"host:kraken",T+45001,2))
            self.assertEqual(audit.audit(self.root)["slots"],4)
            self.assertTrue(c.reserve(db,"host:kraken",T+75001,2))
            self.assertTrue(c.reserve(db,"kraken_book",T,12))
            self.assertTrue(c.reserve(db,"kraken_book",T+25000,12))
            self.assertEqual(audit.audit(self.root)["slots"],4)
            self.assertTrue(c.reserve(db,"kraken_book",T+55001,12))
            with self.assertRaisesRegex(ValueError,"issues"):
                audit.audit(self.root)

    def position(self):
        s,n,h=p.recover(self.db)
        s.update(qty="10",basis="100",last=T,cash="9000",exit_day=T//p.DAY+7)
        with self.db:
            p.append(self.db,T,"holding fixture",s,{},n,h)
        self.assertEqual(p.tick(self.db,T+31000)["state"]["halt"],"monitor gap")

    def test_gap_then_crash(self):
        self.position()
        book(self.db,T+32000,45)
        r=p.tick(self.db,T+32100)
        self.assertEqual(r["reason"],"protective intent")
        self.assertEqual(r["state"]["qty"],"10")
        book(self.db,T+33300,44,"4")
        r=p.tick(self.db,T+33400)
        self.assertEqual(p.D(r["state"]["qty"]),6)
        self.assertTrue(r["state"]["halt"])
        self.assertLess(p.D(r["evidence"]["price"]),44)
        self.assertLess(p.D(r["state"]["last_equity"]),9500)
        book(self.db,T+35000,43)
        r=p.tick(self.db,T+35100)
        self.assertEqual(p.D(r["state"]["qty"]),0)
        self.assertTrue(r["state"]["halt"])
        with self.assertRaises(ValueError):
            p.tick(self.db,T+35100)

    def test_kill_overrides_exit(self):
        self.position()
        p.tick(self.db,T+32000,True)
        for offset in [34000,36000]:
            book(self.db,T+offset,45)
            r=p.tick(self.db,T+offset+1)
            self.assertEqual(r["state"]["qty"],"10")
            self.assertIsNone(r["state"]["pending"])

    def test_control_pool(self):
        observed={}
        real=cn.validate_controls
        def inspect(value,draws,returns,pool,*args):
            observed["pool"]=pool
            return real(value,draws,returns,pool,*args)
        data=fixture()
        with patch.object(cn,"validate_controls",side_effect=inspect):
            m.replay(data,15,with_controls=True)
        expected={i for i in range(m.OFFSET,len(data["BTC"])-7)
                  if all(m.eligible(data[s],i) for s in m.SYMBOLS)}
        self.assertEqual(len(observed["pool"]-expected),0)
        self.assertEqual(observed["pool"],expected)

    def test_restart_time_exit(self):
        self.position()
        due=T+7*p.DAY
        db=c.connect(self.root/"fixture.db")
        self.addCleanup(db.close)
        book(db,due,101)
        self.assertEqual(p.tick(db,due+5)["reason"],"protective intent")
        book(db,due+1500,101)
        self.assertEqual(p.tick(db,due+1510)["state"]["qty"],"0")

    def test_resting_scenario(self):
        d=p.D
        self.assertIsNone(p.offline_stop(*map(d,("100","94","97","2","1"))))
        q,px,fee,status=p.offline_stop(*map(d,("100","40","45","2","1")))
        self.assertEqual((q,status),(1,"partial"))
        self.assertLess(px,45)
        self.assertGreater(fee,0)

    def test_fresh_rest_unchanged_levels(self):
        import json,market
        t=T-1
        raw=json.dumps({"error":[],"result":{"XXBTZUSD":{
            "bids":[["100","1",t//1000-55]],"asks":[["101","2",t//1000-55]]}}}).encode()
        c.ingest(self.db,"kraken_book","fixture",t-1,t,raw,market.parse,lambda:t)
        self.assertEqual(p.quote(self.db,T,strict_levels=False)[1],100)
        with self.assertRaises(ValueError):
            p.quote(self.db,T+30000,strict_levels=False)

    def test_transport_audit(self):
        for delay in (6000,24001,30001):
            ts=T+delay
            c.ingest(self.db,"kraken_book","fixture",T,ts,b"fixture",
                     lambda *args:[(str(ts),None,dict(test=True))],lambda:ts)
        self.assertEqual(self.db.execute("SELECT count(*) FROM issues WHERE kind='transport_ms'").fetchone()[0],1)
