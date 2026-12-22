import json
import unittest
from books import analyze


class Books(unittest.TestCase):
    def test_four_schemas(self):
        for source in ("coinbase-l2","bitflyer-us","gemini","bitstamp"):
            def row(px):
                if source=="coinbase-l2":
                    return [str(px),"1",5]
                if source=="bitflyer-us":
                    return dict(price=px,size=1)
                if source=="gemini":
                    return dict(price=str(px),amount="1")
                return [str(px),"1"]
            obj = dict(bids=[row(999),row(990)],asks=[row(1001)],mid_price=1000,
                       auction_mode=False,sequence=1)
            result=analyze(source,json.dumps(obj).encode(),100,101)
            self.assertEqual(result["bid_usd_25bp"],999)
            self.assertEqual(result["costs"]["buy"]["1000"]["friction_usd"],1)
            self.assertIsNone(result["costs"]["buy"]["10000"])
            self.assertFalse(result["eligible"])

    def test_short_depth_and_time(self):
        raw=b'{"bids":[["999","1"]],"asks":[["1001","1"]]}'
        self.assertIsNone(analyze("bitstamp",raw,100,101)["bid_usd_25bp"])
        for when in (99,100,30101):
            with self.assertRaises(ValueError):
                analyze("bitstamp",raw,100,when)

    def test_auction_and_duplicate(self):
        for raw in (b'{"auction_mode":true}',b'{"a":1,"a":2}'):
            with self.assertRaises(ValueError):
                analyze("coinbase-l2",raw,100,101)
