import json
from email.message import Message
from email.utils import formatdate
from unittest import TestCase
from unittest.mock import patch
from lab import feed

T = 1704067200


def raw(bid="10.0", size="1.2", ts=T):
    market = dict(bids=[[bid, size, ts]], asks=[["10.1","0.2",T]])
    return json.dumps(dict(error=[], result={"XXBTZUSD":market})).encode()


class Feed(TestCase):
    def setUp(self):
        self.conn = self.enterContext(patch.object(feed.http.client,"HTTPSConnection"))
        self.http = self.conn.return_value
        self.resp = self.http.getresponse.return_value
        self.resp.status = 200
        self.resp.headers = Message()
        self.resp.headers["Content-Type"] = "application/json; charset=utf-8"
        self.resp.headers["Date"] = formatdate(T, usegmt=True)
        self.resp.read.return_value = raw()

    def run_feed(self, delay=25):
        with patch.object(feed.time,"time_ns",side_effect=[T*10**9,T*10**9+delay*10**6]), \
             patch.object(feed.time,"monotonic_ns",side_effect=[0,25*10**6]):
            return feed.collect()

    def test_ok(self):
        row = self.run_feed()
        self.assertEqual(row,dict(start_ms=T*1000,recv_ms=T*1000+25,server_ms=T*1000,
                                  seq=None,bid_ms=T*1000,ask_ms=T*1000,
                                  bid="10.0",bid_size="1.2",ask="10.1",ask_size="0.2"))
        self.conn.assert_called_once_with("api.kraken.com",timeout=4)
        self.assertEqual(self.http.request.call_args.args,("GET","/0/public/Depth?pair=XBTUSD&count=1"))
        self.resp.read.assert_called_once_with(4097)
        self.http.close.assert_called_once()

    def test_payload(self):
        data=raw()
        for payload in [b'', b' '*4097, b'{}', data.replace(b'XXBTZUSD',b'OTHER'),
                        raw("10.1"),raw("11"),raw("1e1"),raw("NaN"),raw(size="0"),
                        raw(ts=True),raw(ts=T+3),data.replace(b'"error":',b'"error":[], "error":'),
                        data.replace(b'"asks"',b'"absent"'),data.replace(b'[]',b'["error"]')]:
            self.resp.read.return_value=payload
            with self.assertRaises(ValueError):
                self.run_feed()

    def test_no_redirect_or_retry(self):
        for code in (301,401,429,503):
            self.resp.status=code
            with self.assertRaises(ValueError):
                self.run_feed()
        self.assertEqual(self.http.request.call_count,4)
        self.assertEqual(self.http.close.call_count,4)

    def test_outage(self):
        self.http.getresponse.side_effect=TimeoutError
        with self.assertRaises(ValueError):
            self.run_feed()
        self.http.close.assert_called_once()

    def test_timestamp(self):
        for delay in (-1,5001,1000):
            with self.assertRaises(ValueError):
                self.run_feed(delay)
        self.resp.headers.replace_header("Date",formatdate(T-3,usegmt=True))
        with self.assertRaises(ValueError):
            self.run_feed()

    def test_validation(self):
        r=self.run_feed()
        for change in [dict(seq=1),dict(start_ms=T),dict(recv_ms=True),dict(other=1),
                       dict(ask_size="NaN"),dict(ask_ms=(T+3)*1000),dict(bid_size=10)]:
            with self.assertRaises(ValueError):
                feed.validate(dict(r,**change))

    def test_http(self):
        for key,val in [("Age","1"),("Content-Length","2"),("Content-Encoding","gzip"),
                        ("Date",formatdate(T,usegmt=True))]:
            self.resp.headers[key]=val
            with self.assertRaises(ValueError):
                self.run_feed()
            del self.resp.headers[key]
