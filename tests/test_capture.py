import unittest
import capture as c
import json


class Journal(unittest.TestCase):
    def setUp(self):
        self.db=c.connect(":memory:")
        self.addCleanup(self.db.close)

    def sample(self,t,body,pub=5):
        return c.ingest(self.db,"fed","fixture",t-1,t,body,
                        lambda *args:[("id",pub,dict(body=body.decode()))],clock=lambda:t+1)

    def test_revision_and_receipt(self):
        self.sample(10,b"before")
        self.sample(12,b"before")
        self.sample(20,b"after")
        self.assertFalse(list(c.asof(self.db,"fed",11)))
        self.assertEqual(list(c.asof(self.db,"fed",21))[0][-1]["body"],"before")
        self.assertEqual(list(c.asof(self.db,"fed",22))[0][-1]["body"],"after")
        self.assertEqual(c.health(self.db)["fed"]["versions"],2)
        c.verify(self.db)

    def test_unknown_and_future(self):
        self.sample(10,b"unverified",None)
        self.sample(15,b"future",100)
        self.assertFalse(list(c.asof(self.db,"fed",20)))

    def test_corruption(self):
        self.sample(10,b"test")
        self.db.execute("UPDATE raw SET data=X'00'")
        with self.assertRaises(ValueError):
            c.verify(self.db)

    def test_late_batch(self):
        self.sample(12,b"new")
        self.assertEqual(self.sample(10,b"old"),"late_batch")
        self.assertEqual(list(c.asof(self.db,"fed",15))[0][-1]["body"],"new")

    def test_failed_fetch(self):
        status=c.ingest(self.db,"feed","fixture",1,2,b"?",lambda *args:[])
        self.assertIn("invalid",status)
        self.assertEqual(c.health(self.db)["feed"]["versions"],0)

    def test_gaps_and_reservation(self):
        self.assertTrue(c.reserve(self.db,"trades",0,30))
        self.assertFalse(c.reserve(self.db,"trades",1,30))
        c.ingest(self.db,"trades","fixture",9,10,b"trades",
                 lambda *args:[("1",1,{}),("3",3,{})])
        self.assertEqual(c.health(self.db)["trades"]["issues"]["possible_gap"],1)

    def test_interest(self):
        row={"report_date_as_yyyy_mm_dd":"2025-01-07T00:00:00.000",
             "cftc_contract_market_code":"133741","open_interest_all":"12"}
        self.assertEqual(next(c.open_interest("oi",json.dumps([row]).encode(),20))[2]["contracts"],12)
