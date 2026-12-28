"""Single unauthenticated Kraken BTC/USD top-of-book observation, no order path.
https://docs.kraken.com/exchange/guides/general/historical-data
Use no more than once per second across the host. Polls are not a sequenced
stream. Level timestamps date price levels, not necessarily the response.
"""
from datetime import timezone
from decimal import Decimal
from email.utils import parsedate_to_datetime
import http.client
import json
import re
import time

HOST = "api.kraken.com"
PATH = "/0/public/Depth?pair=XBTUSD&count=1"
MAX_BYTES = 4096
FIELDS = {"start_ms", "recv_ms", "server_ms", "bid_ms", "ask_ms", "seq",
          "bid", "ask", "bid_size", "ask_size"}
FIXED = re.compile(r"(?:0|[1-9][0-9]{0,11})(?:[.][0-9]{1,12})?")


def _need(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def validate(row: dict) -> None:
    """Structural and clock checks only. No implied fill or provenance proof."""
    _need(type(row) is dict and set(row) == FIELDS and row["seq"] is None, "fields")
    for key in ("start_ms", "recv_ms", "server_ms", "bid_ms", "ask_ms"):
        t = row[key]
        _need(type(t) is int and 1_000_000_000_000 <= t < 10_000_000_000_000, "clock units")
    start, end = row["start_ms"], row["recv_ms"]
    _need(0 <= end-start <= 5000, "receipt delay")
    server = row["server_ms"]
    _need(server % 1000 == 0 and start-2000 <= server <= end+2000, "HTTP clock")
    for key in ("bid_ms", "ask_ms"):
        _need(row[key] % 1000 == 0 and row[key] <= end+2000, "level clock")
    for key in ("bid", "ask", "bid_size", "ask_size"):
        v = row[key]
        _need(type(v) is str and FIXED.fullmatch(v) and Decimal(v) > 0, "price or size")
    _need(Decimal(row["bid"]) < Decimal(row["ask"]), "locked or crossed")


def _unique(pairs):
    obj = dict(pairs)
    _need(len(obj) == len(pairs), "duplicate field")
    return obj


def _decode(raw: bytes, start: int, end: int, server: int) -> dict:
    _need(0 < len(raw) <= MAX_BYTES, "payload length")
    try:
        msg = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        _need(type(msg) is dict and set(msg) == {"error", "result"} and msg["error"] == [], "API response")
        data = msg["result"]
        _need(type(data) is dict and set(data) == {"XXBTZUSD"}, "market")
        book = data["XXBTZUSD"]
        _need(type(book) is dict and set(book) == {"asks", "bids"}, "book")
        row = dict(start_ms=start, recv_ms=end, server_ms=server, seq=None)
        for side in ("ask", "bid"):
            levels = book[side+"s"]
            _need(type(levels) is list and len(levels) == 1, "missing or extra level")
            level = levels[0]
            _need(type(level) is list and len(level) == 3 and type(level[2]) is int, "level")
            row[side], row[side+"_size"], stamp = level
            row[side+"_ms"] = stamp*1000
    except (RecursionError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("malformed response") from exc
    validate(row)
    return row


def collect() -> dict:
    """One bounded HTTPS GET, no retries, redirect following, or user data."""
    conn = http.client.HTTPSConnection(HOST, timeout=4)
    try:
        start = time.time_ns() // 1_000_000
        tick = time.monotonic_ns()
        conn.request("GET", PATH, headers={"Accept": "application/json",
                                          "User-Agent": "OfflineLab/1", "Cache-Control": "no-cache"})
        resp = conn.getresponse()
        _need(resp.status == 200, "HTTP status")
        _need(resp.headers.get_content_type() == "application/json", "content type")
        _need(resp.headers.get("Content-Encoding", "identity") == "identity", "encoding")
        _need(resp.headers.get("Age", "0") == "0", "cached response")
        dates = resp.headers.get_all("Date", [])
        _need(len(dates) == 1, "missing or duplicate HTTP date")
        stamp = parsedate_to_datetime(dates[0])
        _need(stamp.tzinfo == timezone.utc, "UTC required")
        raw = resp.read(MAX_BYTES+1)
        end = time.time_ns() // 1_000_000
        elapsed = (time.monotonic_ns()-tick)//1_000_000
        _need(0 <= elapsed <= 5000 and abs(end-start-elapsed) <= 100, "clock jump")
        if resp.headers.get("Content-Length") is not None:
            _need(resp.headers.get_all("Content-Length") == [str(len(raw))], "content length")
        return _decode(raw, start, end, int(stamp.timestamp())*1000)
    except (OSError, http.client.HTTPException, OverflowError, TypeError) as exc:
        raise ValueError("transport or date") from exc
    finally:
        conn.close()
