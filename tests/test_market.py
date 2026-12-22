import json
import unittest
import market


def decode(key, obj, now=2_000_000):
    return market.parse(key,json.dumps(obj).encode(),now)


def envelope(values):
    return {"error":[], "result":{"XXBTZUSD":values, "last":"123456"}}


class MarketTests(unittest.TestCase):
    def test_quotes(self):
        book=dict(bids=[["100","0.4",4]],asks=[["101","2",1]],
                  sequence=4,time="1970-01-01T00:02:03.456Z")
        key,ts,b=decode("book",book)[0]
        self.assertEqual((key,ts,b["bids"]),("4",123456,[["100","0.4"]]))
        k,ts,b=decode("kraken_book",envelope(book))[0]
        self.assertEqual((k,ts,b["bid_updated_ms"]),("2000000",None,4000))
        for ask in ([],[["99","1",2]],[["102","0",3]],[["NaN","1",2]]):
            with self.assertRaises(ValueError):
                decode("book",dict(book,asks=ask))

    def test_trades(self):
        row=dict(trade_id=3,time="1970-01-01T00:00:10Z",price="1",size="2",side="sell")
        self.assertEqual(decode("trades",[row])[0][2]["maker_side"],"sell")
        with self.assertRaises(ValueError):
            decode("trades",[row,row])
        trade=["101.01","0.2",1234.56,"b","l","",10]
        k,t,p=decode("kraken_trades",envelope([trade]))[0]
        self.assertEqual((k,t,p["cursor"]),("10",1234560,"123456"))

    def test_candles(self):
        bar=[900,99,103,100,102,10]
        self.assertEqual(len(decode("candles",[[1800]+bar[1:],bar])),1)
        for rows in ([bar,bar], [[900,99,103,100,90,1]], [[1800]+bar[1:]]):
            with self.assertRaises(ValueError):
                decode("candles",rows)
        kr=[[i*900,"100","103","99","102","101","10",1] for i in range(3)]
        kr[1][-1]=0
        result=decode("kraken_candles",envelope(kr),4_000_000)
        self.assertEqual([p[0] for p in result],["0"])

    def test_factors(self):
        obj=dict(product_id=market.CONTRACT,product_type="FUTURE",
                 future_product_details=dict(open_interest="42",funding_rate="-0.001"))
        _,t,p=decode("factors",obj)[0]
        self.assertEqual((t,p["funding_rate"]),(None,"-0.001"))
        with self.assertRaises(ValueError):
            decode("factors",dict(obj,product_id="OTHER"))
