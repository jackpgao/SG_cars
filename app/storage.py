from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any


DB_FILENAME = "watchlist.sqlite3"


LISTING_COLUMNS = [
    "listing_key",
    "sgcarmart_id",
    "canonical_link",
    "first_seen_at",
    "last_seen_at",
    "first_seen_run_id",
    "last_seen_run_id",
    "seen_count",
    "is_active",
    "watchlist",
    "query",
    "make",
    "model_family",
    "car_model",
    "body_type",
    "price_sgd",
    "price_display",
    "annualized_price_sgd",
    "registration_date",
    "registration_year",
    "coe_left",
    "coe_months",
    "mileage_km",
    "mileage",
    "engine_capacity",
    "engine_cc",
    "depreciation_sgd_per_year",
    "fuel_type",
    "transmission",
    "owners",
    "dealer_code",
    "listing_date",
    "source_status",
    "sale_status",
    "tag",
    "vehicle_scheme",
    "first_registration_date",
    "image",
    "description",
]


SNAPSHOT_COLUMNS = [
    "run_id",
    "listing_key",
    "seen_at",
    "raw_position",
    "shortlist_position",
    "is_shortlisted",
    "watchlist",
    "query",
    "price_sgd",
    "annualized_price_sgd",
    "registration_year",
    "coe_months",
    "mileage_km",
    "engine_cc",
    "depreciation_sgd_per_year",
    "owners",
    "row_json",
]


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS scrape_runs (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          generated_at TEXT NOT NULL,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          source TEXT NOT NULL DEFAULT 'sgcarmart',
          status TEXT NOT NULL DEFAULT 'success',
          raw_count INTEGER NOT NULL DEFAULT 0,
          shortlist_count INTEGER NOT NULL DEFAULT 0,
          criteria_json TEXT,
          summary_json TEXT
        );

        CREATE TABLE IF NOT EXISTS listings (
          listing_key TEXT PRIMARY KEY,
          sgcarmart_id TEXT,
          canonical_link TEXT,
          first_seen_at TEXT NOT NULL,
          last_seen_at TEXT NOT NULL,
          first_seen_run_id INTEGER,
          last_seen_run_id INTEGER,
          seen_count INTEGER NOT NULL DEFAULT 1,
          is_active INTEGER NOT NULL DEFAULT 1,
          watchlist TEXT,
          query TEXT,
          make TEXT,
          model_family TEXT,
          car_model TEXT,
          body_type TEXT,
          price_sgd INTEGER,
          price_display TEXT,
          annualized_price_sgd REAL,
          registration_date TEXT,
          registration_year INTEGER,
          coe_left TEXT,
          coe_months INTEGER,
          mileage_km INTEGER,
          mileage TEXT,
          engine_capacity TEXT,
          engine_cc INTEGER,
          depreciation_sgd_per_year INTEGER,
          fuel_type TEXT,
          transmission TEXT,
          owners TEXT,
          dealer_code TEXT,
          listing_date TEXT,
          source_status TEXT,
          sale_status TEXT,
          tag TEXT,
          vehicle_scheme TEXT,
          first_registration_date TEXT,
          image TEXT,
          description TEXT,
          FOREIGN KEY(first_seen_run_id) REFERENCES scrape_runs(id),
          FOREIGN KEY(last_seen_run_id) REFERENCES scrape_runs(id)
        );

        CREATE TABLE IF NOT EXISTS listing_snapshots (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          run_id INTEGER NOT NULL,
          listing_key TEXT NOT NULL,
          seen_at TEXT NOT NULL,
          raw_position INTEGER,
          shortlist_position INTEGER,
          is_shortlisted INTEGER NOT NULL DEFAULT 0,
          watchlist TEXT,
          query TEXT,
          price_sgd INTEGER,
          annualized_price_sgd REAL,
          registration_year INTEGER,
          coe_months INTEGER,
          mileage_km INTEGER,
          engine_cc INTEGER,
          depreciation_sgd_per_year INTEGER,
          owners TEXT,
          row_json TEXT NOT NULL,
          UNIQUE(run_id, listing_key),
          FOREIGN KEY(run_id) REFERENCES scrape_runs(id),
          FOREIGN KEY(listing_key) REFERENCES listings(listing_key)
        );

        CREATE INDEX IF NOT EXISTS idx_snapshots_listing_run
          ON listing_snapshots(listing_key, run_id);
        CREATE INDEX IF NOT EXISTS idx_snapshots_run_shortlist
          ON listing_snapshots(run_id, is_shortlisted, shortlist_position);
        CREATE INDEX IF NOT EXISTS idx_listings_active
          ON listings(is_active, watchlist, registration_year);
        """
    )


def listing_key(row: dict[str, Any]) -> str:
    return str(row.get("listing_key") or row.get("id") or row.get("link") or "").strip()


def _clean_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _int_or_none(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _float_or_none(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _listing_values(row: dict[str, Any], run_id: int, seen_at: str, existing: sqlite3.Row | None) -> dict[str, Any]:
    key = listing_key(row)
    first_seen_at = existing["first_seen_at"] if existing else seen_at
    first_seen_run_id = existing["first_seen_run_id"] if existing else run_id
    seen_count = int(existing["seen_count"] or 0) + 1 if existing else 1
    return {
        "listing_key": key,
        "sgcarmart_id": _clean_text(row.get("id")),
        "canonical_link": _clean_text(row.get("link")),
        "first_seen_at": first_seen_at,
        "last_seen_at": seen_at,
        "first_seen_run_id": first_seen_run_id,
        "last_seen_run_id": run_id,
        "seen_count": seen_count,
        "is_active": 1,
        "watchlist": _clean_text(row.get("watchlist")),
        "query": _clean_text(row.get("query")),
        "make": _clean_text(row.get("make")),
        "model_family": _clean_text(row.get("model_family")),
        "car_model": _clean_text(row.get("model")),
        "body_type": _clean_text(row.get("body_type")),
        "price_sgd": _int_or_none(row.get("price_sgd")),
        "price_display": _clean_text(row.get("price_display")),
        "annualized_price_sgd": _float_or_none(row.get("annualized_price_sgd")),
        "registration_date": _clean_text(row.get("registration_date")),
        "registration_year": _int_or_none(row.get("registration_year")),
        "coe_left": _clean_text(row.get("coe_left")),
        "coe_months": _int_or_none(row.get("coe_months")),
        "mileage_km": _int_or_none(row.get("mileage_km")),
        "mileage": _clean_text(row.get("mileage")),
        "engine_capacity": _clean_text(row.get("engine_capacity")),
        "engine_cc": _int_or_none(row.get("engine_cc")),
        "depreciation_sgd_per_year": _int_or_none(row.get("depreciation_sgd_per_year")),
        "fuel_type": _clean_text(row.get("fuel_type")),
        "transmission": _clean_text(row.get("transmission")),
        "owners": _clean_text(row.get("owners")),
        "dealer_code": _clean_text(row.get("dealer_code")),
        "listing_date": _clean_text(row.get("listing_date")),
        "source_status": _clean_text(row.get("source_status")),
        "sale_status": _clean_text(row.get("sale_status")),
        "tag": _clean_text(row.get("tag")),
        "vehicle_scheme": _clean_text(row.get("vehicle_scheme")),
        "first_registration_date": _clean_text(row.get("first_registration_date")),
        "image": _clean_text(row.get("image")),
        "description": _clean_text(row.get("description")),
    }


def upsert_listing(conn: sqlite3.Connection, row: dict[str, Any], run_id: int, seen_at: str) -> None:
    key = listing_key(row)
    existing = conn.execute("SELECT * FROM listings WHERE listing_key = ?", (key,)).fetchone()
    values = _listing_values(row, run_id, seen_at, existing)
    if existing:
        assignments = ", ".join(f"{column} = ?" for column in LISTING_COLUMNS if column != "listing_key")
        params = [values[column] for column in LISTING_COLUMNS if column != "listing_key"] + [key]
        conn.execute(f"UPDATE listings SET {assignments} WHERE listing_key = ?", params)
        return

    placeholders = ", ".join("?" for _ in LISTING_COLUMNS)
    columns = ", ".join(LISTING_COLUMNS)
    conn.execute(
        f"INSERT INTO listings ({columns}) VALUES ({placeholders})",
        [values[column] for column in LISTING_COLUMNS],
    )


def insert_snapshot(
    conn: sqlite3.Connection,
    row: dict[str, Any],
    run_id: int,
    seen_at: str,
    raw_position: int,
    shortlist_position: int | None,
) -> None:
    row_for_json = dict(row)
    row_for_json["listing_key"] = listing_key(row)
    values = {
        "run_id": run_id,
        "listing_key": listing_key(row),
        "seen_at": seen_at,
        "raw_position": raw_position,
        "shortlist_position": shortlist_position,
        "is_shortlisted": 1 if shortlist_position is not None else 0,
        "watchlist": _clean_text(row.get("watchlist")),
        "query": _clean_text(row.get("query")),
        "price_sgd": _int_or_none(row.get("price_sgd")),
        "annualized_price_sgd": _float_or_none(row.get("annualized_price_sgd")),
        "registration_year": _int_or_none(row.get("registration_year")),
        "coe_months": _int_or_none(row.get("coe_months")),
        "mileage_km": _int_or_none(row.get("mileage_km")),
        "engine_cc": _int_or_none(row.get("engine_cc")),
        "depreciation_sgd_per_year": _int_or_none(row.get("depreciation_sgd_per_year")),
        "owners": _clean_text(row.get("owners")),
        "row_json": json.dumps(row_for_json, ensure_ascii=False, sort_keys=True),
    }
    placeholders = ", ".join("?" for _ in SNAPSHOT_COLUMNS)
    columns = ", ".join(SNAPSHOT_COLUMNS)
    conn.execute(
        f"INSERT OR REPLACE INTO listing_snapshots ({columns}) VALUES ({placeholders})",
        [values[column] for column in SNAPSHOT_COLUMNS],
    )


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", ""))
    except ValueError:
        return None


def _days_between(start: str | None, end: str | None) -> int | None:
    start_dt = _parse_iso(start)
    end_dt = _parse_iso(end)
    if not start_dt or not end_dt:
        return None
    return max(0, (end_dt - start_dt).days)


def enrich_row(conn: sqlite3.Connection, row: dict[str, Any], run_id: int, seen_at: str) -> dict[str, Any]:
    key = listing_key(row)
    if not key:
        return row
    listing = conn.execute(
        """
        SELECT first_seen_at, last_seen_at, seen_count, is_active
        FROM listings
        WHERE listing_key = ?
        """,
        (key,),
    ).fetchone()
    previous = conn.execute(
        """
        SELECT price_sgd
        FROM listing_snapshots
        WHERE listing_key = ? AND run_id < ? AND price_sgd IS NOT NULL
        ORDER BY run_id DESC
        LIMIT 1
        """,
        (key, run_id),
    ).fetchone()
    stats = conn.execute(
        """
        SELECT
          MIN(price_sgd) AS lowest_price_sgd,
          MAX(price_sgd) AS highest_price_sgd,
          COUNT(*) AS snapshot_count
        FROM listing_snapshots
        WHERE listing_key = ? AND price_sgd IS NOT NULL
        """,
        (key,),
    ).fetchone()
    previous_price = previous["price_sgd"] if previous else None
    current_price = _int_or_none(row.get("price_sgd"))
    price_change = current_price - previous_price if current_price is not None and previous_price else None
    price_change_pct = round(price_change / previous_price * 100, 1) if price_change is not None and previous_price else None

    enriched = dict(row)
    enriched.update(
        {
            "listing_key": key,
            "first_seen_at": listing["first_seen_at"] if listing else None,
            "last_seen_at": listing["last_seen_at"] if listing else None,
            "seen_count": listing["seen_count"] if listing else 1,
            "is_active": bool(listing["is_active"]) if listing else True,
            "previous_price_sgd": previous_price,
            "price_change_sgd": price_change,
            "price_change_pct": price_change_pct,
            "lowest_price_sgd": stats["lowest_price_sgd"] if stats else current_price,
            "highest_price_sgd": stats["highest_price_sgd"] if stats else current_price,
            "snapshot_count": stats["snapshot_count"] if stats else 1,
            "days_on_watchlist": _days_between(listing["first_seen_at"] if listing else seen_at, seen_at),
        }
    )
    return enriched


def storage_summary(conn: sqlite3.Connection, db_path: Path, run_id: int) -> dict[str, Any]:
    listings = conn.execute("SELECT COUNT(*) AS count FROM listings").fetchone()["count"]
    active = conn.execute("SELECT COUNT(*) AS count FROM listings WHERE is_active = 1").fetchone()["count"]
    snapshots = conn.execute("SELECT COUNT(*) AS count FROM listing_snapshots").fetchone()["count"]
    return {
        "type": "sqlite",
        "path": str(db_path),
        "latest_run_id": run_id,
        "tracked_listings": listings,
        "active_listings": active,
        "snapshot_rows": snapshots,
    }


def save_run_to_db(data: dict[str, Any], db_path: Path) -> dict[str, Any]:
    generated_at = str(data.get("generated_at") or datetime.now().isoformat(timespec="seconds"))
    raw_rows = [dict(row) for row in data.get("raw") or []]
    shortlist_rows = [dict(row) for row in data.get("shortlist") or []]
    shortlist_positions = {listing_key(row): index for index, row in enumerate(shortlist_rows) if listing_key(row)}

    with connect(db_path) as conn:
        ensure_schema(conn)
        cursor = conn.execute(
            """
            INSERT INTO scrape_runs
              (generated_at, source, status, raw_count, shortlist_count, criteria_json, summary_json)
            VALUES (?, 'sgcarmart', 'success', ?, ?, ?, ?)
            """,
            (
                generated_at,
                len(raw_rows),
                len(shortlist_rows),
                json.dumps(data.get("criteria") or [], ensure_ascii=False, sort_keys=True),
                json.dumps(data.get("summary") or {}, ensure_ascii=False, sort_keys=True),
            ),
        )
        run_id = int(cursor.lastrowid)
        seen_keys: set[str] = set()
        for raw_position, row in enumerate(raw_rows):
            key = listing_key(row)
            if not key or key in seen_keys:
                continue
            row["listing_key"] = key
            seen_keys.add(key)
            upsert_listing(conn, row, run_id, generated_at)
            insert_snapshot(
                conn,
                row,
                run_id,
                generated_at,
                raw_position,
                shortlist_positions.get(key),
            )

        conn.execute("UPDATE listings SET is_active = 0 WHERE last_seen_run_id != ?", (run_id,))

        enriched_raw = [enrich_row(conn, row, run_id, generated_at) for row in raw_rows]
        enriched_shortlist = [enrich_row(conn, row, run_id, generated_at) for row in shortlist_rows]
        enriched = dict(data)
        enriched["raw"] = enriched_raw
        enriched["shortlist"] = enriched_shortlist
        enriched["storage"] = storage_summary(conn, db_path, run_id)
        return enriched


def _rows_for_run(conn: sqlite3.Connection, run_id: int, shortlisted_only: bool) -> list[dict[str, Any]]:
    where = "WHERE run_id = ? AND is_shortlisted = 1" if shortlisted_only else "WHERE run_id = ?"
    order = "shortlist_position" if shortlisted_only else "raw_position"
    rows: list[dict[str, Any]] = []
    snapshots = conn.execute(
        f"""
        SELECT row_json, seen_at
        FROM listing_snapshots
        {where}
        ORDER BY {order} ASC, id ASC
        """,
        (run_id,),
    ).fetchall()
    for snapshot in snapshots:
        row = json.loads(snapshot["row_json"])
        rows.append(enrich_row(conn, row, run_id, snapshot["seen_at"]))
    return rows


def load_latest_from_db(db_path: Path) -> dict[str, Any] | None:
    if not db_path.exists():
        return None
    with connect(db_path) as conn:
        ensure_schema(conn)
        run = conn.execute("SELECT * FROM scrape_runs ORDER BY id DESC LIMIT 1").fetchone()
        if not run:
            return None
        run_id = int(run["id"])
        summary = json.loads(run["summary_json"] or "{}")
        criteria = json.loads(run["criteria_json"] or "[]")
        raw = _rows_for_run(conn, run_id, shortlisted_only=False)
        shortlist = _rows_for_run(conn, run_id, shortlisted_only=True)
        return {
            "generated_at": run["generated_at"],
            "criteria": criteria,
            "sporty_search_ideas": [],
            "shortlist": shortlist,
            "raw": raw,
            "summary": summary,
            "storage": storage_summary(conn, db_path, run_id),
        }


def load_listing_history(db_path: Path, key: str) -> list[dict[str, Any]]:
    if not db_path.exists() or not key:
        return []
    with connect(db_path) as conn:
        ensure_schema(conn)
        rows = conn.execute(
            """
            SELECT
              s.run_id,
              r.generated_at,
              s.price_sgd,
              s.annualized_price_sgd,
              s.registration_year,
              s.coe_months,
              s.mileage_km,
              s.engine_cc,
              s.is_shortlisted
            FROM listing_snapshots AS s
            JOIN scrape_runs AS r ON r.id = s.run_id
            WHERE s.listing_key = ?
            ORDER BY s.run_id ASC
            """,
            (key,),
        ).fetchall()
        return [dict(row) for row in rows]
