from __future__ import annotations

import csv
import json
import re
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from urllib.request import Request, urlopen

try:
    from .config import SPORTY_SEARCH_IDEAS, WATCHLISTS
except ImportError:
    from config import SPORTY_SEARCH_IDEAS, WATCHLISTS


BASE_LISTING_URL = "https://www.sgcarmart.com/used-cars/listing"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36"
)

CSV_COLUMNS = [
    "watchlist",
    "query",
    "listing_key",
    "id",
    "make",
    "model_family",
    "model",
    "body_type",
    "price_display",
    "price_change_sgd",
    "previous_price_sgd",
    "lowest_price_sgd",
    "annualized_price_sgd",
    "registration_date",
    "registration_year",
    "coe_left",
    "mileage",
    "engine_capacity",
    "depreciation_sgd_per_year",
    "fuel_type",
    "transmission",
    "owners",
    "dealer_code",
    "listing_date",
    "first_seen_at",
    "last_seen_at",
    "seen_count",
    "image",
    "link",
]


@dataclass
class PageResult:
    records: list[dict[str, Any]]
    current_page: int | None
    last_page: int | None
    total: int | None


def build_search_url(query: str, page: int = 1) -> str:
    return f"{BASE_LISTING_URL}?{urlencode({'q': query, 'page': str(page)})}"


def build_page_url(base_url: str, page: int) -> str:
    parsed = urlparse(base_url)
    params = dict(parse_qsl(parsed.query, keep_blank_values=True))
    params["page"] = str(page)
    return urlunparse(parsed._replace(query=urlencode(params)))


def fetch_html(url: str, timeout: int = 30) -> str:
    request = Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-SG,en;q=0.9",
        },
    )
    with urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def extract_next_flight_text(page_html: str) -> str:
    pattern = re.compile(
        r"self\.__next_f\.push\(\[1,((?:\"(?:\\.|[^\"\\])*\")|(?:'(?:\\.|[^'\\])*'))\]\)"
    )
    chunks: list[str] = []
    for match in pattern.finditer(page_html):
        literal = match.group(1)
        if literal.startswith("'"):
            literal = '"' + literal[1:-1].replace("\\'", "'").replace('"', '\\"') + '"'
        chunks.append(json.loads(literal))
    return "".join(chunks)


def iter_flight_records(flight_text: str) -> list[Any]:
    records: list[Any] = []
    for line in flight_text.splitlines():
        match = re.match(r"^[0-9a-f]+:(\{.*\}|\[.*\])$", line)
        if not match:
            continue
        try:
            records.append(json.loads(match.group(1)))
        except json.JSONDecodeError:
            continue
    return records


def parse_listing_page(page_html: str) -> PageResult:
    records = iter_flight_records(extract_next_flight_text(page_html))
    car_records: list[dict[str, Any]] = []
    meta: dict[str, Any] = {}
    for record in records:
        if not isinstance(record, dict):
            continue
        if {"current_page", "last_page", "total"}.issubset(record.keys()):
            meta = record
        if "car_model" in record and "link" in record:
            car_records.append(record)
    return PageResult(
        records=car_records,
        current_page=meta.get("current_page"),
        last_page=meta.get("last_page"),
        total=meta.get("total"),
    )


def int_from_text(value: Any) -> int | None:
    if value in (None, "", "N.A."):
        return None
    match = re.search(r"[\d,]+", str(value))
    return int(match.group(0).replace(",", "")) if match else None


def registration_year(value: Any) -> int | None:
    if not value or value == "N.A.":
        return None
    for fmt in ("%d-%b-%Y", "%d %b %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value), fmt).year
        except ValueError:
            pass
    match = re.search(r"\b(19|20)\d{2}\b", str(value))
    return int(match.group(0)) if match else None


def coe_months(value: Any) -> int | None:
    if value in (None, "", "N.A."):
        return None
    text = str(value).strip().lower()
    if text in {"0", "0m", "0y"}:
        return 0
    years = re.search(r"(\d+)\s*y", text)
    months = re.search(r"(\d+)\s*m", text)
    total = 0
    if years:
        total += int(years.group(1)) * 12
    if months:
        total += int(months.group(1))
    return total if total else None


def fmt_price(value: Any) -> str:
    if value in (None, "", "N.A."):
        return ""
    try:
        return f"S${int(value):,}"
    except (TypeError, ValueError):
        return str(value)


def fmt_km(value: Any) -> str:
    km = int_from_text(value)
    if km is None:
        return "N.A." if value == "N.A." else ""
    return f"{km:,} km"


def text_match(text: str, words: list[str]) -> bool:
    lowered = text.lower()
    return any(word.lower() in lowered for word in words)


def normalize(record: dict[str, Any], watchlist_name: str, query: str) -> dict[str, Any]:
    engine_cc = int_from_text(record.get("engine_capacity"))
    mileage_km = int_from_text(record.get("mileage"))
    reg_year = registration_year(record.get("registration_date"))
    months = coe_months(record.get("coeLeft"))
    price = record.get("price")
    price_num = int(price) if isinstance(price, int) else int_from_text(price)
    annualized = round(price_num / (months / 12), 0) if price_num and months else None
    sgcarmart_id = str(record.get("id", "")).strip()
    link = str(record.get("link") or "").strip()

    return {
        "watchlist": watchlist_name,
        "query": query,
        "listing_key": sgcarmart_id or link,
        "id": sgcarmart_id,
        "make": str(record.get("make") or "").strip(),
        "model_family": str(record.get("model") or "").strip(),
        "model": str(record.get("car_model", "")).strip(),
        "body_type": str(record.get("type") or "").strip(),
        "price_sgd": price_num,
        "price_display": fmt_price(price_num),
        "annualized_price_sgd": annualized,
        "registration_date": str(record.get("registration_date") or "").strip(),
        "registration_year": reg_year,
        "coe_left": str(record.get("coeLeft") or "").strip(),
        "coe_months": months,
        "mileage_km": mileage_km,
        "mileage": fmt_km(record.get("mileage")),
        "engine_capacity": str(record.get("engine_capacity") or "").strip(),
        "engine_cc": engine_cc,
        "depreciation_sgd_per_year": int_from_text(record.get("depreciation")),
        "fuel_type": str(record.get("fuel_type") or "").strip(),
        "transmission": str(record.get("transmission") or "").strip(),
        "owners": str(record.get("owners") or "").strip(),
        "dealer_code": str(record.get("dealer_code") or "").strip(),
        "listing_date": str(record.get("date") or "").strip(),
        "source_status": str(record.get("status") or "").strip(),
        "sale_status": str(record.get("sale_status") or "").strip(),
        "tag": str(record.get("tag") or "").strip(),
        "vehicle_scheme": str(record.get("vehicle_scheme") or "").strip(),
        "first_registration_date": str(record.get("first_registration_date") or "").strip(),
        "image": str(record.get("image") or "").strip(),
        "description": str(record.get("description") or "").strip(),
        "link": link,
    }


def passes_filter(row: dict[str, Any], config: dict[str, Any]) -> bool:
    model = row["model"]
    include_any = config.get("include_any") or []
    exclude_any = config.get("exclude_any") or []
    if include_any and not text_match(model, include_any):
        return False
    if exclude_any and text_match(model, exclude_any):
        return False

    allowed_fuels = config.get("fuel_type_allow") or []
    if allowed_fuels and row.get("fuel_type") not in allowed_fuels:
        return False

    engine_min = config.get("engine_min_cc")
    engine_max = config.get("engine_max_cc")
    engine_cc = row.get("engine_cc")
    if engine_min and (engine_cc is None or engine_cc < engine_min):
        return False
    if engine_max and (engine_cc is None or engine_cc > engine_max):
        return False

    reg_min = config.get("registration_year_min")
    reg_year = row.get("registration_year")
    if reg_min and (reg_year is None or reg_year < reg_min):
        return False

    mileage_max = config.get("mileage_max_km")
    mileage = row.get("mileage_km")
    if mileage_max and mileage is not None and mileage > mileage_max:
        return False

    return True


def scrape_query(
    query: str,
    delay_seconds: float,
    log: Callable[[str], None] | None = None,
) -> list[dict[str, Any]]:
    first_url = build_search_url(query, page=1)
    first_page = parse_listing_page(fetch_html(first_url))
    last_page = first_page.last_page or 1
    all_records = list(first_page.records)
    if log:
        log(f"{query}: page 1/{last_page}, {len(first_page.records)} records, site total {first_page.total}")

    for page in range(2, last_page + 1):
        if delay_seconds:
            time.sleep(delay_seconds)
        result = parse_listing_page(fetch_html(build_page_url(first_url, page)))
        all_records.extend(result.records)
        if log:
            log(f"{query}: page {page}/{last_page}, {len(result.records)} records")

    return all_records


def build_watchlist(
    delay_seconds: float = 0.35,
    log: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    seen: set[str] = set()
    raw_rows: list[dict[str, Any]] = []
    shortlist_rows: list[dict[str, Any]] = []

    for config in WATCHLISTS:
        for query in config["queries"]:
            for record in scrape_query(query, delay_seconds, log=log):
                row = normalize(record, config["name"], query)
                key = row["listing_key"]
                if key in seen:
                    continue
                seen.add(key)
                raw_rows.append(row)
                if passes_filter(row, config):
                    shortlist_rows.append(row)

    shortlist_rows.sort(
        key=lambda row: (
            row["watchlist"],
            row["mileage_km"] if row["mileage_km"] is not None else 10**9,
            -(row["registration_year"] or 0),
            row["price_sgd"] or 10**9,
        )
    )
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "criteria": WATCHLISTS,
        "sporty_search_ideas": SPORTY_SEARCH_IDEAS,
        "shortlist": shortlist_rows,
        "raw": raw_rows,
        "summary": summarize(shortlist_rows, raw_rows),
    }


def summarize(shortlist: list[dict[str, Any]], raw: list[dict[str, Any]]) -> dict[str, Any]:
    by_watchlist: dict[str, int] = {}
    for row in shortlist:
        by_watchlist[row["watchlist"]] = by_watchlist.get(row["watchlist"], 0) + 1

    annualized = [row["annualized_price_sgd"] for row in shortlist if row.get("annualized_price_sgd")]
    mileage = [row["mileage_km"] for row in shortlist if row.get("mileage_km") is not None]
    return {
        "shortlist_count": len(shortlist),
        "raw_count": len(raw),
        "by_watchlist": by_watchlist,
        "avg_annualized_price_sgd": round(sum(annualized) / len(annualized), 0) if annualized else None,
        "avg_mileage_km": round(sum(mileage) / len(mileage), 0) if mileage else None,
    }


def write_csv(rows: list[dict[str, Any]], path: Path) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in CSV_COLUMNS})


def save_outputs(data: dict[str, Any], data_dir: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    try:
        from .storage import DB_FILENAME, save_run_to_db
    except ImportError:
        from storage import DB_FILENAME, save_run_to_db

    data = save_run_to_db(data, data_dir / DB_FILENAME)
    (data_dir / "latest.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    write_csv(data["shortlist"], data_dir / "latest_shortlist.csv")
    write_csv(data["raw"], data_dir / "latest_raw.csv")


def load_latest(data_dir: Path) -> dict[str, Any] | None:
    try:
        from .storage import DB_FILENAME, load_latest_from_db
    except ImportError:
        from storage import DB_FILENAME, load_latest_from_db

    data = load_latest_from_db(data_dir / DB_FILENAME)
    if data:
        data["sporty_search_ideas"] = SPORTY_SEARCH_IDEAS
        return data

    path = data_dir / "latest.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
