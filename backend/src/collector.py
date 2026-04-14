"""NYT Archive API collector — fetches and filters Business/Economy articles."""

import argparse
import json
import logging
import os
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

BUSINESS_SECTIONS = frozenset(
    {
        "Business",
        "Business Day",
        "Economy",
        "Finance",
        "DealBook",
        "Markets",
        "Technology",
    }
)

BUSINESS_DESKS = frozenset(
    {
        "Business",
        "Business/Financial Desk",
        "Financial Desk",
        "Economy",
        "Markets",
        "DealBook",
        "Technology Desk",
    }
)

ECONOMIC_KEYWORDS = frozenset(
    {
        "economy",
        "economic",
        "gdp",
        "inflation",
        "recession",
        "federal reserve",
        "interest rate",
        "stock market",
        "wall street",
        "finance",
        "financial",
        "investment",
        "market",
        "trade",
        "tariff",
        "unemployment",
        "jobs",
        "wages",
        "fiscal",
        "monetary",
        "debt",
        "deficit",
        "budget",
        "tax",
        "revenue",
        "profit",
        "earnings",
        "corporate",
        "banking",
        "credit",
        "mortgage",
    }
)

ARTICLE_FIELDS = frozenset(
    {
        "_id",
        "uri",
        "web_url",
        "pub_date",
        "section_name",
        "news_desk",
        "type_of_material",
        "word_count",
        "headline",
        "snippet",
        "byline",
        "keywords",
    }
)

NYT_RATE_LIMIT_SECONDS = 12


@dataclass(frozen=True)
class CollectorConfig:
    api_key: str
    output_path: Path
    merge: bool


def _is_business_article(article: dict) -> bool:
    section = (article.get("section_name") or "").strip()
    desk = (article.get("news_desk") or "").strip()

    if section in BUSINESS_SECTIONS or desk in BUSINESS_DESKS:
        return True

    headline_text = ""
    headline = article.get("headline")
    if isinstance(headline, dict):
        headline_text = headline.get("main") or ""
    elif isinstance(headline, str):
        headline_text = headline

    snippet = article.get("snippet") or ""
    combined = (headline_text + " " + snippet).lower()
    return any(kw in combined for kw in ECONOMIC_KEYWORDS)


def _extract_fields(article: dict) -> dict:
    return {field: article.get(field) for field in ARTICLE_FIELDS}


def fetch_month(year: int, month: int, api_key: str) -> list[dict]:
    url = f"https://api.nytimes.com/svc/archive/v1/{year}/{month}.json"
    logger.info("Fetching NYT archive for %d/%02d …", year, month)

    response = requests.get(url, params={"api-key": api_key}, timeout=30)
    response.raise_for_status()

    data = response.json()
    docs: list[dict] = data.get("response", {}).get("docs", [])
    logger.info("  Retrieved %d raw documents", len(docs))
    return docs


def filter_articles(docs: list[dict]) -> list[dict]:
    filtered = [_extract_fields(doc) for doc in docs if _is_business_article(doc)]
    logger.info("  %d articles kept after filtering", len(filtered))
    return filtered


def load_existing(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def merge_articles(existing: list[dict], new_articles: list[dict]) -> list[dict]:
    seen: set[str] = {a["_id"] for a in existing if a.get("_id")}
    deduped = [a for a in new_articles if a.get("_id") not in seen]
    logger.info("  %d new articles after deduplication", len(deduped))
    return existing + deduped


def save_articles(articles: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(articles, fh, ensure_ascii=False, indent=2)
    logger.info("Saved %d articles to %s", len(articles), path)


def collect(
    years_months: list[tuple[int, int]],
    config: CollectorConfig,
) -> list[dict]:
    all_articles: list[dict] = []

    for i, (year, month) in enumerate(years_months):
        if i > 0:
            logger.info("Waiting %d seconds to respect rate limit …", NYT_RATE_LIMIT_SECONDS)
            time.sleep(NYT_RATE_LIMIT_SECONDS)

        try:
            docs = fetch_month(year, month, config.api_key)
            articles = filter_articles(docs)
            all_articles.extend(articles)
        except requests.HTTPError as exc:
            logger.error("HTTP error fetching %d/%02d: %s", year, month, exc)
        except requests.RequestException as exc:
            logger.error("Request failed for %d/%02d: %s", year, month, exc)

    if config.merge:
        existing = load_existing(config.output_path)
        logger.info("Merging with %d existing articles", len(existing))
        all_articles = merge_articles(existing, all_articles)

    save_articles(all_articles, config.output_path)
    return all_articles


def print_report(articles: list[dict]) -> None:
    total = len(articles)
    logger.info("=== Collection Report ===")
    logger.info("Total articles collected: %d", total)

    section_counts: Counter[str] = Counter()
    for article in articles:
        section = article.get("section_name") or "Unknown"
        section_counts[section] += 1

    logger.info("Distribution by section:")
    for section, count in section_counts.most_common():
        logger.info("  %-40s %d", section, count)

    if total < 30:
        logger.warning(
            "WARNING: Only %d articles collected, which is below the recommended minimum of 30.",
            total,
        )


def _resolve_years_months(
    year: int | None,
    months: list[int] | None,
    months_back: int | None,
) -> list[tuple[int, int]]:
    import calendar
    from datetime import date

    if months_back is not None:
        today = date.today()
        results: list[tuple[int, int]] = []
        y, m = today.year, today.month
        for _ in range(months_back):
            results.append((y, m))
            m -= 1
            if m == 0:
                m = 12
                y -= 1
        return results

    if year is None:
        raise ValueError("--year is required when --months-back is not set.")
    target_months = months or list(range(1, 13))
    return [(year, m) for m in target_months]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Collect Business/Economy articles from the NYT Archive API."
    )
    parser.add_argument("--year", type=int, help="Year to collect (e.g. 2024)")
    parser.add_argument(
        "--month",
        dest="months",
        type=int,
        action="append",
        metavar="MONTH",
        help="Month number(s) to collect (repeatable). Defaults to all 12 months.",
    )
    parser.add_argument(
        "--months-back",
        type=int,
        metavar="N",
        help="Collect the last N months from today (overrides --year/--month).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/raw/articles.json"),
        help="Output JSON file path (default: data/raw/articles.json).",
    )
    parser.add_argument(
        "--merge",
        action="store_true",
        help="Merge with existing output file, deduplicating by _id.",
    )
    return parser


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    )

    parser = _build_parser()
    args = parser.parse_args()

    api_key = os.environ["NYT_API_KEY"]

    years_months = _resolve_years_months(args.year, args.months, args.months_back)
    logger.info(
        "Collecting %d month(s): %s",
        len(years_months),
        ", ".join(f"{y}/{m:02d}" for y, m in years_months),
    )

    config = CollectorConfig(
        api_key=api_key,
        output_path=args.output,
        merge=args.merge,
    )

    articles = collect(years_months, config)
    print_report(articles)


if __name__ == "__main__":
    main()
