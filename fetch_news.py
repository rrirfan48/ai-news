#!/usr/bin/env python3
"""Fetch the latest AI news from RSS feeds and save them to news.json.

Uses only the Python standard library. A failing feed is skipped and never
crashes the script.
"""

import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

FEEDS = [
    ("OpenAI", "https://openai.com/blog/rss.xml"),
    ("Anthropic", "https://www.anthropic.com/news/rss.xml"),
    ("Google DeepMind", "https://deepmind.google/blog/rss.xml"),
    ("Hugging Face", "https://huggingface.co/blog/feed.xml"),
    ("Mistral", "https://mistral.ai/news/rss.xml"),
]

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; RR AI News Bot/1.0)"}
OUTPUT = "news.json"
ITEMS_PER_FEED = 5


def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()


def _text(node):
    if node is None or node.text is None:
        return ""
    return " ".join(node.text.split())


def parse_time(raw):
    if not raw:
        return ""
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, TypeError, OverflowError):
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S"):
        try:
            dt = datetime.strptime(raw, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            continue
    return raw


def sort_key(item):
    try:
        return datetime.strptime(item["_raw_time"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (ValueError, KeyError):
        return datetime.min.replace(tzinfo=timezone.utc)


def parse_feed(name, data):
    root = ET.fromstring(data)
    items = []

    # RSS <item>
    for item in root.findall(".//item"):
        title = _text(item.find("title"))
        link = _text(item.find("link"))
        summary = _text(item.find("description")) or _text(item.find("summary"))
        raw_time = (
            _text(item.find("pubDate"))
            or _text(item.find("lastBuildDate"))
            or _text(item.find("updated"))
            or _text(item.find("dc:date"))
        )
        if not title and not link:
            continue
        items.append({
            "title": title,
            "link": link,
            "summary": summary,
            "source": name,
            "time": parse_time(raw_time),
            "_raw_time": parse_time(raw_time),
        })

    # Atom <entry>
    ns = {"a": "http://www.w3.org/2005/Atom"}
    for entry in root.findall("a:entry", ns):
        title = _text(entry.find("a:title", ns))
        link_node = entry.find("a:link", ns)
        link = link_node.get("href") if link_node is not None else ""
        summary = _text(entry.find("a:summary", ns)) or _text(entry.find("a:content", ns))
        raw_time = _text(entry.find("a:updated", ns)) or _text(entry.find("a:published", ns))
        if not title and not link:
            continue
        items.append({
            "title": title,
            "link": link,
            "summary": summary,
            "source": name,
            "time": parse_time(raw_time),
            "_raw_time": parse_time(raw_time),
        })

    return items


def main():
    all_items = []

    for name, url in FEEDS:
        try:
            data = fetch(url)
            items = parse_feed(name, data)
            items.sort(key=sort_key, reverse=True)
            all_items.extend(items[:ITEMS_PER_FEED])
        except Exception as exc:
            print("Skipping feed %s (%s): %s" % (name, url, exc))
            continue

    all_items.sort(key=sort_key, reverse=True)

    for item in all_items:
        item.pop("_raw_time", None)

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(all_items, f, ensure_ascii=False, indent=2)

    print("Wrote %d items to %s" % (len(all_items), OUTPUT))


if __name__ == "__main__":
    main()
