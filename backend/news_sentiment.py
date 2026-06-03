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

STOPWORDS = {
    "ltd", "limited", "india", "indian", "industries", "industry", "company",
    "co", "corp", "corporation", "bank", "finance", "financial", "services",
    "service", "systems", "system", "technologies", "technology", "holdings",
    "holding", "international", "enterprises", "enterprise", "motors",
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

    for item in news_items:
        text = f"{item.title} {item.summary}".lower()
        if not _matches_stock(text, keywords):
            continue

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
        root = ET.fromstring(response.content)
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
    base_symbol = symbol.upper().split(".")[0]
    name = re.sub(r"\([^)]*\)", " ", company_name.lower())
    name_tokens = [
        token for token in re.findall(r"[a-z0-9]+", name)
        if len(token) >= 4 and token not in STOPWORDS
    ]
    keywords = {base_symbol.lower()}
    keywords.update(name_tokens[:4])
    if len(name_tokens) >= 2:
        keywords.add(" ".join(name_tokens[:2]))
    return keywords


def _matches_stock(text: str, keywords: set[str]) -> bool:
    for keyword in keywords:
        escaped = re.escape(keyword.lower())
        if " " in keyword:
            if keyword in text:
                return True
        elif re.search(rf"\b{escaped}\b", text):
            return True
    return False


def _article_sentiment(text: str) -> float:
    positive = sum(1 for term in POSITIVE_TERMS if term in text)
    negative = sum(1 for term in NEGATIVE_TERMS if term in text)
    return max(-2.0, min(2.0, float(positive - negative)))
