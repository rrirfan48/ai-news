#!/usr/bin/env python3
"""Fetch AI news from many verified RSS feeds into news.json.
Stdlib only. Skips a failing feed without crashing.
Sources verified live 2026-11-30: all return HTTP 200 + valid XML.
Dead feeds deliberately left OUT: Anthropic news/rss.xml (404),
Mistral news/rss.xml (404), Meta AI blog/rss (404), Microsoft AI (410),
The Verge AI RSS (404), VentureBeat AI (429), Wired AI (404),
Perplexity blog (403), Hugging Face papers RSS (401).
"""
import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

FEEDS = [
    ("OpenAI", "https://openai.com/blog/rss.xml"),
    ("Hugging Face", "https://huggingface.co/blog/feed.xml"),
    ("Google DeepMind", "https://deepmind.google/blog/rss.xml"),
    ("Google AI", "https://blog.google/technology/ai/rss/"),
    ("NVIDIA", "https://blogs.nvidia.com/feed/"),
    ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/"),
    ("MIT Tech Review", "https://www.technologyreview.com/topic/artificial-intelligence/feed/"),
    ("Google News AI", "https://news.google.com/rss/search?q=artificial%20intelligence&hl=en-US&gl=US&ceid=US:en"),
]

PER_FEED = 5
MAX_ITEMS = 30
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) RR-AI-News/1.0"}


def parse_date(text):
    if not text:
        return None
    text = text.strip()
    try:
        dt = parsedate_to_datetime(text)
        if dt is not None:
            return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def text_of(el, tag):
    if el is None:
        return ""
    child = el.find(tag)
    return (child.text or "").strip() if child is not None and child.text else ""


def fetch_feed(source, url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = resp.read()
    root = ET.fromstring(data)
    items = []
    # RSS 2.0: channel/item
    for item in root.findall(".//item")[:PER_FEED]:
        title = text_of(item, "title")
        link = text_of(item, "link")
        summary = text_of(item, "description")
        dt = parse_date(text_of(item, "pubDate"))
        if title and link:
            items.append({
                "title": title,
                "link": link,
                "summary": summary[:300],
                "source": source,
                "time": (dt or datetime.now(timezone.utc)).isoformat().replace("+00:00", "Z"),
                "_dt": dt,
            })
    # Atom: entry (The Verge / Google News use RSS, but keep Atom as fallback)
    if not items:
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for entry in root.findall(".//a:entry", ns)[:PER_FEED]:
            title = text_of(entry, "a:title")
            link_el = entry.find("a:link", ns)
            link = link_el.get("href", "") if link_el is not None else ""
            summary = text_of(entry, "a:summary")
            dt = parse_date(text_of(entry, "a:published") or text_of(entry, "a:updated"))
            if title and link:
                items.append({
                    "title": title,
                    "link": link,
                    "summary": summary[:300],
                    "source": source,
                    "time": (dt or datetime.now(timezone.utc)).isoformat().replace("+00:00", "Z"),
                    "_dt": dt,
                })
    return items


def main():
    all_items = []
    for source, url in FEEDS:
        try:
            got = fetch_feed(source, url)
            print(f"{source}: {len(got)} items")
            all_items.extend(got)
        except Exception as e:
            print(f"{source}: FAILED ({e}) - skipped")
    # Deduplicate by link, keep newest first
    seen = set()
    unique = []
    for it in all_items:
        if it["link"] not in seen:
            seen.add(it["link"])
            unique.append(it)
    unique.sort(key=lambda x: x.get("_dt") or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    out = [{k: v for k, v in it.items() if k != "_dt"} for it in unique[:MAX_ITEMS]]
    with open("news.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"Wrote news.json with {len(out)} items")


if __name__ == "__main__":
    main()
