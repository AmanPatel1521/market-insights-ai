from __future__ import annotations

from dataclasses import dataclass
from html import unescape
import re
import time
import xml.etree.ElementTree as ET
from typing import Iterable, List

import requests


@dataclass(frozen=True)
class NewsItem:
    source: str
    title: str
    summary: str
    link: str


@dataclass(frozen=True)
class NewsSignal:
    score: float
    matches: int
    positive_matches: int
    negative_matches: int


VERIFIED_NEWS_FEEDS = [
    ("Mint Markets", "https://www.livemint.com/rss/markets"),
    ("Economic Times Markets", "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms"),
    ("Economic Times Stocks", "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms"),
    ("Business Standard Markets", "https://www.business-standard.com/rss/markets-106.rss"),
    ("Business Standard Stock Market News", "https://www.business-standard.com/rss/markets/stock-market-news-10618.rss"),
]

POSITIVE_TERMS = {
    "beat", "beats", "above estimate", "upgrade", "upgraded", "buy", "outperform",
    "raises target", "target raised", "record", "profit rises", "profit jumps",
    "revenue growth", "order win", "wins order", "deal", "partnership", "approval",
    "surges", "jumps", "rallies", "gains", "expansion", "margin expands",
    "strong demand", "dividend", "bonus", "buyback", "acquires", "stake buy",
}

NEGATIVE_TERMS = {
    "miss", "misses", "below estimate", "downgrade", "downgraded", "sell",
    "underperform", "cuts target", "target cut", "loss", "losses", "profit falls",
    "revenue falls", "weak", "slumps", "plunges", "drops", "falls", "declines",
    "probe", "penalty", "fine", "fraud", "fire", "shutdown", "resigns",
    "default", "debt concern", "promoter sells", "stake sale", "lower guidance",
}

_NEWS_CACHE: tuple[float, List[NewsItem]] = (0, [])
CACHE_TTL_SECONDS = 900


def fetch_verified_market_news(max_items_per_feed: int = 30) -> List[NewsItem]:
    global _NEWS_CACHE
    cached_at, cached_items = _NEWS_CACHE
    if cached_items and time.time() - cached_at < CACHE_TTL_SECONDS:
        return cached_items

    items: List[NewsItem] = []
    for source, url in VERIFIED_NEWS_FEEDS:
        items.extend(_fetch_feed(source, url, max_items_per_feed))

    _NEWS_CACHE = (time.time(), items)
    return items


def evaluate_news_signal(symbol: str, company_name: str, news_items: Iterable[NewsItem]) -> NewsSignal:
    keywords = _stock_keywords(symbol, company_name)
    if not keywords:
        return NewsSignal(score=0, matches=0, positive_matches=0, negative_matches=0)

    score = 0.0
    matches = 0
    positive_matches = 0
    negative_matches = 0

    seen_titles = set()
    for item in news_items:
        title = item.title.strip().casefold()
        if title in seen_titles:
            continue
        text = f"{item.title} {item.summary}".lower()
        if not _matches_stock(text, keywords):
            continue

        seen_titles.add(title)
        matches += 1
        article_score = _article_sentiment(text)
        score += article_score
        if article_score > 0:
            positive_matches += 1
        elif article_score < 0:
            negative_matches += 1

    return NewsSignal(
        score=max(-6.0, min(6.0, score)),
        matches=matches,
        positive_matches=positive_matches,
        negative_matches=negative_matches,
    )


def _fetch_feed(source: str, url: str, max_items: int) -> List[NewsItem]:
    try:
        response = requests.get(
            url,
            timeout=5,
            headers={"User-Agent": "MarketInsightsAI/1.0 (+local development)"},
        )
        response.raise_for_status()
        try:
            root = ET.fromstring(response.content)
        except ET.ParseError:
            # Some RSS titles contain a literal " & " outside CDATA.
            root = ET.fromstring(re.sub(rb"&(?=\s)", b"&amp;", response.content))
    except Exception as exc:
        print(f"WARN: News feed unavailable for {source}: {exc}")
        return []

    items: List[NewsItem] = []
    for node in root.findall(".//item")[:max_items]:
        title = _clean_text(node.findtext("title"))
        summary = _clean_text(node.findtext("description"))
        link = _clean_text(node.findtext("link"))
        if title:
            items.append(NewsItem(source=source, title=title, summary=summary, link=link))
    return items


def _clean_text(value: str | None) -> str:
    if not value:
        return ""
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", unescape(value)).strip()


def _stock_keywords(symbol: str, company_name: str) -> set[str]:
    # Never attribute a headline to every company sharing a sector or group name.
    if symbol == "GC=F":
        return {"xauusd", "gold futures", "gold prices", "gold price"}
    if symbol.endswith("-USD"):
        return {symbol[:-4].lower(), company_name.lower().removesuffix(" usd")}
    ticker = symbol.lower().removesuffix(".ns")
    name = re.sub(r"\([^)]*\)", "", company_name.lower()).strip()
    name = re.sub(r"\s+(?:ltd|limited)\.?$", "", name).strip()
    keywords = {name} if name else set()
    if ticker not in {"idea", "nh", "persistent", "amber", "endurance"}:
        keywords.add(ticker)
    if name.endswith(" india") and not name.endswith(" of india"):
        keywords.add(name.removesuffix(" india"))
    return keywords


def _matches_stock(text: str, keywords: set[str]) -> bool:
    return any(re.search(rf"(?<!\w){re.escape(keyword)}(?!\w)", text) for keyword in keywords)


def _article_sentiment(text: str) -> float:
    # Count the longest phrase once, e.g. "profit falls" is not two votes.
    def count(terms):
        pattern = "|".join(re.escape(term) for term in sorted(terms, key=len, reverse=True))
        return len(set(re.findall(rf"\b(?:{pattern})\b", text)))

    positive = count(POSITIVE_TERMS)
    negative = count(NEGATIVE_TERMS)
    return max(-2.0, min(2.0, float(positive - negative)))
