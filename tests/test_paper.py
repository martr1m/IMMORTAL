import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import capture as c
import paper as p
import market

T=20000*p.DAY+2000


def bars(db,t):
    for source in ["btc_daily","eth_daily"]:
        data=[]
        for i in range(32,0,-1):
            value=100-i
            data.append([(T//p.DAY-i)*86400,value,value,value,value,value,1,1])
        data.append([T//p.DAY*86400,50,50,50,50,50,1,1])
        body={"error":[],"result":{"XXBTZUSD" if source=="btc_daily" else "XETHZUSD":data}}
        assert c.ingest(db,source,"fixture",t-1,t,json.dumps(body).encode(),market.parse,lambda:t)=="ok"


def book(db,t,price=100,size="100"):
    blob={"error":[],"result":{"XXBTZUSD":{"bids":[[str(price),size,t//1000]],
          "asks":[[str(price+1),size,t//1000]]}}}
    assert c.ingest(db,"kraken_book","fixture",t-1,t,json.dumps(blob).encode(),market.parse,lambda:t)=="ok"


class PaperTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"fake.db"
        self.db=c.connect(self.path)
        self.addCleanup(lambda:self.db.close())
        p.initialize(self.db)

    def start(self):
        bars(self.db,T-1)
        book(self.db,T-1)
        return p.tick(self.db,T)

    def test_end_to_end(self):
        self.assertEqual(self.start()["reason"],"intent legacy momentum")
        self.assertEqual(p.tick(self.db,T+100)["reason"],"await post-latency quote")
        self.db.close()
        self.db=c.connect(self.path)
        book(self.db,T+1100,size="2")
        fill=p.tick(self.db,T+1200)
        self.assertEqual(fill["reason"],"buy partial")
        self.assertEqual(fill["evidence"]["fee"],str(p.D("2.00000000")*p.D("101.0505")*p.FEE))
        with self.assertRaises(ValueError):
            p.tick(self.db,T+1200)
        book(self.db,T+2500,90)
        self.assertEqual(p.tick(self.db,T+2600)["reason"],"intent stop")
        book(self.db,T+3800,89)
        close=p.tick(self.db,T+3900)
        self.assertEqual(close["reason"],"sell filled")
        self.assertEqual(p.D(close["state"]["qty"]),0)
        self.assertLess(p.D(close["evidence"]["price"]),p.D(89)*p.D(".99"))
        self.assertEqual(p.tick(self.db,T+4000)["reason"],"reservation")

    def test_missed(self):
        self.start()
        book(self.db,T+1200,size="0.000000001")
        self.assertEqual(p.tick(self.db,T+1300)["reason"],"buy missed")

    def test_stale_and_kill(self):
        self.start()
        rec=p.tick(self.db,T+33000)
        self.assertTrue(rec["state"]["halt"])
        self.assertIsNone(rec["state"]["pending"])
        self.assertEqual(p.tick(self.db,T+34000)["reason"],rec["reason"])

    def test_kill(self):
        self.start()
        self.assertEqual(p.tick(self.db,T+1,True)["reason"],"kill switch")

    def test_residual_after_gap(self):
        self.start()
        book(self.db,T+1200)
        p.tick(self.db,T+1300)
        book(self.db,T+2600,50)
        rec=p.tick(self.db,T+2700)
        self.assertEqual(rec["reason"],"daily halt")
        self.assertTrue(rec["evidence"]["valuation_incomplete"])

    def test_unavailable_latest(self):
        self.start()
        book(self.db,T+1200)
        with self.db:
            self.db.execute("UPDATE events SET available=? WHERE received=?",(T+1800,T+1200))
        self.assertEqual(p.tick(self.db,T+1300)["reason"],"stale quote")

    def test_mismatch(self):
        self.start()
        with self.db:
            self.db.execute("UPDATE head SET n=99")
        with self.assertRaisesRegex(ValueError,"head mismatch"):
            p.tick(self.db,T+1)

    def test_caps(self):
        state=p.initial()
        with self.assertRaisesRegex(ValueError,"daily"):
            p.risk(state,p.D(9800),1)
        with self.assertRaisesRegex(ValueError,"drawdown"):
            p.risk(state,p.D(9200),1)

    def test_gap_price(self):
        self.start()
        book(self.db,T+1500,300)
        self.assertEqual(p.tick(self.db,T+1600)["reason"],"entry cap after gap")

    def test_new_book_required(self):
        self.assertIn("outage",p.tick(self.db,T)["reason"])

    def test_restart_and_loop(self):
        bars(self.db,T-1)
        book(self.db,T-1)
        with patch.object(c,"collect",return_value="cooldown"), patch.object(c,"now",return_value=T), patch.object(p.time,"sleep"):
            self.assertEqual(p.cycle(self.db,self.path.with_suffix(".STOP"))["reason"],"intent legacy momentum")
