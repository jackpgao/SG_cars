#!/usr/bin/env python3
from __future__ import annotations

import shutil
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SITE_DIR = ROOT / "site"


def copy_file(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def main() -> None:
    if SITE_DIR.exists():
        shutil.rmtree(SITE_DIR)
    SITE_DIR.mkdir()

    copy_file(ROOT / "app" / "static" / "index.html", SITE_DIR / "index.html")
    copy_file(ROOT / "app" / "static" / "app.js", SITE_DIR / "static" / "app.js")
    copy_file(ROOT / "app" / "static" / "styles.css", SITE_DIR / "static" / "styles.css")

    latest = json.loads((ROOT / "data" / "latest.json").read_text(encoding="utf-8"))
    static_latest = {
        "generated_at": latest.get("generated_at"),
        "criteria": latest.get("criteria") or [],
        "sporty_search_ideas": latest.get("sporty_search_ideas") or [],
        "shortlist": latest.get("shortlist") or [],
        "raw": [],
        "summary": latest.get("summary") or {},
        "storage": latest.get("storage") or {},
    }
    (SITE_DIR / "data").mkdir(parents=True, exist_ok=True)
    (SITE_DIR / "data" / "latest.json").write_text(
        json.dumps(static_latest, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    copy_file(ROOT / "data" / "latest_shortlist.csv", SITE_DIR / "data" / "latest_shortlist.csv")
    (SITE_DIR / ".nojekyll").write_text("", encoding="utf-8")
    print(f"Built static GitHub Pages site at {SITE_DIR}")


if __name__ == "__main__":
    main()
