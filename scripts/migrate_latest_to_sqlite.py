#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.scraper import save_outputs


def main() -> None:
    data_dir = ROOT / "data"
    latest_path = data_dir / "latest.json"
    if not latest_path.exists():
        raise SystemExit("data/latest.json does not exist. Run a scrape first.")
    payload = json.loads(latest_path.read_text(encoding="utf-8"))
    save_outputs(payload, data_dir)
    print(f"Migrated latest snapshot into {data_dir / 'watchlist.sqlite3'}")


if __name__ == "__main__":
    main()
