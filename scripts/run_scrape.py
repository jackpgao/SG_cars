#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.scraper import build_watchlist, save_outputs


def main() -> None:
    data_dir = ROOT / "data"
    data = build_watchlist(log=print)
    save_outputs(data, data_dir)
    print(
        f"Saved {data['summary']['shortlist_count']} shortlisted cars "
        f"and {data['summary']['raw_count']} raw records to {data_dir}"
    )


if __name__ == "__main__":
    main()
