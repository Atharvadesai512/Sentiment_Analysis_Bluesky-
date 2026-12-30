"""Maintain a rolling hourly VADER feed. Store only aggregate counts."""
import argparse
from datetime import UTC, datetime, timedelta
from http.client import HTTPException
import json
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

TOPICS = ("weather", "news", "game", "work", "life", "art")
URL = "https://api.bsky.app/xrpc/app.bsky.feed.searchPosts"
HOUR = timedelta(hours=1)
MINUTE = timedelta(minutes=1)
FEED = Path("docs/data/hourly.json")
MAX_REQUESTS_PER_RUN = 36


def utc():
    return datetime.now(UTC)


def summarize(response, hour, fetched, polarity):
    posts = response["posts"]
    if not isinstance(posts, list):
        raise ValueError("Missing post list")
    eligible = {}
    for item in posts:
        if not isinstance(item, dict) or not isinstance(item.get("record"), dict):
            continue
        record = item["record"]
        uri, text = item.get("uri"), record.get("text")
        if not isinstance(uri, str) or not isinstance(text, str):
            continue
        try:
            created = datetime.fromisoformat(record["createdAt"])
            if created.tzinfo is None or not hour <= created < hour + MINUTE:
                continue
        except (KeyError, TypeError, ValueError):
            continue
        langs = record.get("langs") or []
        if not isinstance(langs, list) or (langs and not any(
            str(tag).split("-", 1)[0].casefold() == "en" for tag in langs
        )):
            continue
        text = text.strip()
        reason = item.get("reason")
        if len(text) >= 10 and not (isinstance(reason, dict) and
                                   str(reason.get("$type", "")).endswith("reasonRepost")):
            eligible.setdefault(uri, (created, uri, text))

    seen = set()
    counts = [0, 0, 0]
    partial = bool(response.get("cursor")) or len(posts) >= 100
    for _, _, text in sorted(eligible.values()):
        if text in seen:
            continue
        seen.add(text)
        if not partial and len(seen) <= 12:
            score = polarity(text)
            counts[0 if score <= -.05 else 2 if score >= .05 else 1] += 1
    return dict(fetched_at=fetched.isoformat(), backfilled=fetched >= hour + HOUR,
                status="partial" if partial else "complete", usable=0 if partial else len(seen),
                counts=counts if not partial and len(seen) >= 12 else None)


def fetch(topic, hour, polarity):
    params = dict(q=topic, lang="en", sort="latest", limit=100,
                  since=hour.isoformat(), until=(hour + MINUTE).isoformat())
    request = Request(URL + "?" + urlencode(params), headers={"User-Agent": "BlueskySentimentResearch/1.0"})
    with urlopen(request, timeout=12) as response:
        payload = json.load(response)
    return summarize(payload, hour, utc(), polarity)


def pending(feed, current):
    first = datetime.fromisoformat(feed["start"])
    existing = {(r["topic"], r["hour"]) for r in feed["rows"]}
    # Check the newest slot and retry gaps in the last six hours.
    scheduled = 0
    for age in range(10 * 24):
        hour = current - age * HOUR
        if hour >= first:
            for topic in TOPICS:
                if (topic, hour.isoformat()) not in existing:
                    yield topic, hour
                scheduled += 1
                if scheduled >= MAX_REQUESTS_PER_RUN:
                    return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--feed", type=Path, default=FEED)
    args = parser.parse_args()
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

    analyzer = SentimentIntensityAnalyzer()
    stamp = utc()
    current = (stamp - 5 * MINUTE).replace(minute=0, second=0, microsecond=0)
    path = args.feed
    feed = json.loads(path.read_text(encoding="utf8")) if path.exists() else {
        "version": 1, "start": current.isoformat(), "rows": []
    }
    if feed["version"] != 1:
        raise ValueError("Unexpected feed version")
    added = 0
    for topic, hour in pending(feed, current):
        try:
            time.sleep(.55)
            row = fetch(topic, hour, lambda text: analyzer.polarity_scores(text)["compound"])
        except HTTPError as exc:
            print(f"Search failed for {topic} {hour.isoformat()} (HTTP {exc.code})", flush=True)
            if exc.code == 429:
                break  # Defer this and remaining slots to the next scheduled run.
            continue
        except (OSError, ValueError, KeyError, HTTPException) as exc:
            print(f"Search failed for {topic} {hour.isoformat()} ({type(exc).__name__})", flush=True)
            continue
        feed["rows"].append(dict(topic=topic, hour=hour.isoformat(), **row))
        added += 1
    if added:
        # Keep a bounded ten-day monitoring window for the live dashboard.
        floor = (current - timedelta(days=10)).isoformat()
        feed["rows"] = sorted((r for r in feed["rows"] if r["hour"] > floor),
                              key=lambda r: (r["hour"], r["topic"]))
        # Append genuine next-hour forecasts using only samples already collected.
        from live_forecasts import append_forecasts
        append_forecasts(feed, utc())
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(feed, separators=(",", ":")) + "\n", encoding="utf8")
        temp.replace(path)
    print(f"Saved {added} hourly aggregates")
    if not feed["rows"]:
        raise SystemExit("No search results saved. Check Bluesky access and retry.")


if __name__ == "__main__":
    main()
