"""Public news and schedule adapters. Input is inert UTF-8 text.

Polling intervals are conservative local choices. SEC requires an identified
client. Do not request it without an appropriate operator contact. Preserve
the parent response for audit and never navigate links in feed content.
"""
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree as ET

SOURCES = {
    "ecb": ("https://www.ecb.europa.eu/rss/press.html", 1800),
    "sec": ("https://www.sec.gov/news/pressreleases.rss", 900),
    "fed": ("https://www.federalreserve.gov/feeds/press_all.xml", 900),
    "exchange": ("https://status.exchange.coinbase.com/history.atom", 300),
    "cpi": ("https://www.bls.gov/feed/cpi.rss", 1800),
    "calendar": ("https://www.bls.gov/schedule/news_release/bls.ics", 21600),
}


def _time(value: str):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        dt = parsedate_to_datetime(value)
    return int(dt.timestamp() * 1000) if dt.tzinfo else None


def _start(field: str, value: str):
    """BLS calendar explicitly uses Eastern Time. Reject ambiguous hours."""
    if value.endswith("Z") or re.search(r"[+-]\d{4}$", value):
        return _time(value)
    if field not in ("DTSTART", "DTSTART;TZID=America/New_York",
                     "DTSTART;TZID=US/Eastern", "DTSTART;TZID=Eastern Standard Time",
                     "DTSTART;TZID=US-Eastern"):
        raise ValueError("unknown calendar timezone")
    dt = datetime.strptime(value, "%Y%m%dT%H%M%S")
    if dt.year < 2007:
        raise ValueError("calendar predates supported US clock rules")
    # Current US Eastern rule, independent of Windows zoneinfo availability.
    march = datetime(dt.year, 3, 8, 2)
    nov = datetime(dt.year, 11, 1, 1)
    spring = march + timedelta(days=6 - march.weekday())
    autumn = nov + timedelta(days=6 - nov.weekday())
    hour = timedelta(hours=1)
    if spring <= dt < spring + hour or autumn <= dt < autumn + hour:
        raise ValueError("nonexistent or ambiguous calendar time")
    offset = -4 if spring < dt < autumn else -5
    return int(dt.replace(tzinfo=timezone(offset * hour)).timestamp() * 1000)


def _events(text: str):
    if not text.startswith("BEGIN:VCALENDAR") or not text.rstrip().endswith("END:VCALENDAR"):
        raise ValueError("invalid calendar envelope")
    event = None
    for line in re.sub(r"\r?\n[ \t]", "", text).splitlines():
        if line == "BEGIN:VEVENT":
            if event is not None:
                raise ValueError("nested event")
            event = {}
        elif line == "END:VEVENT":
            if not event or not event.get("SUMMARY"):
                raise ValueError("missing summary")
            title = event["SUMMARY"]
            uid = event.get("UID") or title
            status = event.get("STATUS")
            if "DTSTART" not in event and status != "CANCELLED":
                raise ValueError("missing schedule")
            # DTSTAMP and DTSTART are not proof of public availability.
            yield uid, None, dict(title=title, scheduled_ms=event.get("DTSTART"),
                                  status=status, sequence=event.get("SEQUENCE"),
                                  description=event.get("DESCRIPTION"))
            event = None
        elif event is not None:
            field, sep, value = line.partition(":")
            name = field.split(";")[0]
            if name in ("RRULE", "RECURRENCE-ID", "RDATE", "EXDATE"):
                raise ValueError("unsupported recurrence")
            if name in ("UID", "SUMMARY", "DTSTART", "STATUS", "SEQUENCE", "DESCRIPTION"):
                if name in event or not sep:
                    raise ValueError("ambiguous calendar field")
                event[name] = _start(field, value) if name == "DTSTART" else value
    if event is not None:
        raise ValueError("truncated event")


def _news(text: str):
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise ValueError("unsupported XML declaration")
    root = ET.fromstring(text)
    for el in root.iter():
        el.tag = el.tag.rsplit("}", 1)[-1]
    if root.tag not in ("rss", "feed", "RDF"):
        raise ValueError("invalid feed")
    for item in root.iter():
        if item.tag not in ("item", "entry"):
            continue
        title = (item.findtext("title") or "").strip()
        link = next((v.get("href") or v.text or "" for v in item.findall("link")
                     if v.get("rel", "alternate") == "alternate"), "").strip()
        uid = (item.findtext("guid") or item.findtext("id") or link).strip()
        if not uid or not title:
            raise ValueError("missing identity or title")
        published = _time(item.findtext("published") or item.findtext("pubDate") or item.findtext("date"))
        updated = _time(item.findtext("updated"))
        body = item.findtext("description") or item.findtext("content") or item.findtext("summary")
        yield uid, published, dict(title=title, link=link, body=body, updated_ms=updated)


def parse(key: str, raw: bytes, received_ms: int):
    """Decode one complete response. Storage must also enforce receipt < decision."""
    if key not in SOURCES or type(received_ms) is not int or received_ms <= 0:
        raise ValueError("bad source or receipt")
    if len(raw) > 4_000_000 or b"\x00" in raw:
        raise ValueError("invalid feed size or encoding")
    text = raw.decode("utf-8-sig")
    seen = {}
    for uid, pub, payload in (_events(text) if key == "calendar" else _news(text)):
        if any(t is not None and t > received_ms for t in [pub, payload.get("updated_ms")]):
            raise ValueError("future publication or revision")
        row = (uid, pub, payload)
        if seen.setdefault(uid, row) != row:
            raise ValueError("conflicting feed identity")
    if not seen:
        raise ValueError("no feed items")
    return list(seen.values())
