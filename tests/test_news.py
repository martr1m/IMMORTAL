import unittest
from datetime import datetime, timezone
from news import parse


def stamp(month, hour):
    return int(datetime(2026, month, 9, hour, 30, tzinfo=timezone.utc).timestamp()*1000)


def calendar(time):
    return ("BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:synthetic\r\nSUMMARY:Test\r\n"
            " release\r\nDTSTART;TZID=America/New_York:" + time +
            "\r\nEND:VEVENT\r\nEND:VCALENDAR").encode()


class TestFeeds(unittest.TestCase):
    def test_rss(self):
        item = (b"<item><guid>A</guid><title>Example</title>"
                b"<pubDate>Fri, 09 Jan 2026 13:30:00 GMT</pubDate></item>")
        raw = b"<rss><channel>"+item*2+b"</channel></rss>"
        rows = parse("sec", raw, stamp(1, 14))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][1], stamp(1, 13))
        with self.assertRaises(ValueError):
            parse("fed", raw, stamp(1, 12))

    def test_atom(self):
        feed = (b'<feed xmlns="urn:example"><entry><id>A</id><title>Notice</title>'
                b'<updated>2026-01-09T13:30:00Z</updated></entry></feed>')
        uid, published, payload = parse("exchange", feed, stamp(1, 14))[0]
        self.assertEqual(uid, "A")
        self.assertIsNone(published)
        self.assertEqual(payload["updated_ms"], stamp(1, 13))

    def test_scheduled_time_is_not_publication(self):
        for when, expected in [("20260109T083000", stamp(1,13)), ("20260609T083000", stamp(6,12))]:
            uid, published, obj = parse("calendar", calendar(when), stamp(1, 1))[0]
            self.assertIsNone(published)
            self.assertEqual(obj["scheduled_ms"], expected)
            self.assertEqual(obj["title"], "Testrelease")
        for when in ("20260308T023000", "20261101T013000"):
            with self.assertRaises(ValueError):
                parse("calendar", calendar(when), stamp(1,1))

    def test_reject_bad_documents(self):
        for raw in [b"<!DOCTYPE rss><rss/>", b"<html/>", b"<rss/>"]:
            with self.assertRaises(ValueError):
                parse("cpi", raw, stamp(1,1))
