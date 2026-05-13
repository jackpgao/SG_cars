from __future__ import annotations

import json
import mimetypes
import threading
import time
from datetime import datetime, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .config import DEFAULT_SCHEDULE
from .scraper import build_watchlist, load_latest, save_outputs
from .storage import DB_FILENAME, load_listing_history


PROJECT_ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = PROJECT_ROOT / "app" / "static"
DATA_DIR = PROJECT_ROOT / "data"
SCHEDULE_PATH = DATA_DIR / "schedule.json"

STATE_LOCK = threading.Lock()
JOB_STATE = {
    "running": False,
    "last_started": None,
    "last_finished": None,
    "last_error": None,
    "logs": [],
}


def utc_now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def read_schedule() -> dict:
    if not SCHEDULE_PATH.exists():
        return dict(DEFAULT_SCHEDULE)
    try:
        return {**DEFAULT_SCHEDULE, **json.loads(SCHEDULE_PATH.read_text(encoding="utf-8"))}
    except json.JSONDecodeError:
        return dict(DEFAULT_SCHEDULE)


def write_schedule(schedule: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SCHEDULE_PATH.write_text(json.dumps(schedule, indent=2), encoding="utf-8")


def add_log(message: str) -> None:
    with STATE_LOCK:
        JOB_STATE["logs"].append({"time": utc_now_iso(), "message": message})
        JOB_STATE["logs"] = JOB_STATE["logs"][-120:]


def run_scrape_job() -> dict:
    with STATE_LOCK:
        if JOB_STATE["running"]:
            raise RuntimeError("A scrape job is already running.")
        JOB_STATE.update(
            {
                "running": True,
                "last_started": utc_now_iso(),
                "last_finished": None,
                "last_error": None,
                "logs": [],
            }
        )

    try:
        add_log("Starting sgCarMart scrape.")
        data = build_watchlist(log=add_log)
        save_outputs(data, DATA_DIR)
        schedule = read_schedule()
        schedule["last_run"] = utc_now_iso()
        if schedule.get("enabled"):
            interval = float(schedule.get("interval_hours") or DEFAULT_SCHEDULE["interval_hours"])
            schedule["next_run"] = (datetime.utcnow() + timedelta(hours=interval)).replace(microsecond=0).isoformat() + "Z"
        write_schedule(schedule)
        add_log(f"Finished: {data['summary']['shortlist_count']} shortlisted cars.")
        with STATE_LOCK:
            JOB_STATE["running"] = False
            JOB_STATE["last_finished"] = utc_now_iso()
        return data
    except Exception as exc:
        with STATE_LOCK:
            JOB_STATE["running"] = False
            JOB_STATE["last_error"] = str(exc)
            JOB_STATE["last_finished"] = utc_now_iso()
        add_log(f"Error: {exc}")
        raise


def scheduler_loop() -> None:
    while True:
        time.sleep(30)
        schedule = read_schedule()
        if not schedule.get("enabled"):
            continue
        next_run = schedule.get("next_run")
        due = True
        if next_run:
            try:
                due = datetime.utcnow() >= datetime.fromisoformat(next_run.replace("Z", ""))
            except ValueError:
                due = True
        with STATE_LOCK:
            busy = JOB_STATE["running"]
        if due and not busy:
            try:
                run_scrape_job()
            except Exception:
                pass


class WatchlistHandler(BaseHTTPRequestHandler):
    server_version = "SportyWatchlist/1.0"

    def log_message(self, format: str, *args) -> None:
        return

    def send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_body_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/":
            self.serve_static(STATIC_DIR / "index.html")
        elif path.startswith("/static/"):
            self.serve_static(STATIC_DIR / path.removeprefix("/static/"))
        elif path == "/api/results":
            data = load_latest(DATA_DIR)
            self.send_json({"data": data, "job": self.job_snapshot(), "schedule": read_schedule()})
        elif path == "/api/status":
            self.send_json({"job": self.job_snapshot(), "schedule": read_schedule()})
        elif path == "/api/history":
            params = parse_qs(parsed.query)
            key = (params.get("listing_key") or [""])[0]
            self.send_json({"listing_key": key, "history": load_listing_history(DATA_DIR / DB_FILENAME, key)})
        elif path == "/api/download.csv":
            self.serve_download(DATA_DIR / "latest_shortlist.csv", "sporty_watchlist_shortlist.csv", "text/csv")
        elif path == "/api/download.json":
            self.serve_download(DATA_DIR / "latest.json", "sporty_watchlist.json", "application/json")
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def do_HEAD(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        target = STATIC_DIR / "index.html" if path == "/" else None
        if path.startswith("/static/"):
            target = STATIC_DIR / path.removeprefix("/static/")
        if target and target.exists() and target.is_file():
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(target.stat().st_size))
            self.end_headers()
            return
        if path.startswith("/api/"):
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/scrape":
            try:
                data = run_scrape_job()
                self.send_json({"ok": True, "data": data, "job": self.job_snapshot(), "schedule": read_schedule()})
            except RuntimeError as exc:
                self.send_json({"ok": False, "error": str(exc), "job": self.job_snapshot()}, status=409)
            except Exception as exc:
                self.send_json({"ok": False, "error": str(exc), "job": self.job_snapshot()}, status=500)
        elif parsed.path == "/api/schedule":
            try:
                payload = self.read_body_json()
                schedule = read_schedule()
                schedule["enabled"] = bool(payload.get("enabled"))
                schedule["interval_hours"] = max(1, float(payload.get("interval_hours") or schedule["interval_hours"]))
                if schedule["enabled"]:
                    schedule["next_run"] = (
                        datetime.utcnow() + timedelta(hours=schedule["interval_hours"])
                    ).replace(microsecond=0).isoformat() + "Z"
                else:
                    schedule["next_run"] = None
                write_schedule(schedule)
                self.send_json({"ok": True, "schedule": schedule})
            except Exception as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def serve_static(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        body = path.read_bytes()
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def serve_download(self, path: Path, filename: str, content_type: str) -> None:
        if not path.exists():
            self.send_json({"ok": False, "error": "No exported data yet. Run a scrape first."}, status=404)
            return
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    @staticmethod
    def job_snapshot() -> dict:
        with STATE_LOCK:
            return dict(JOB_STATE)


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not SCHEDULE_PATH.exists():
        write_schedule(dict(DEFAULT_SCHEDULE))
    threading.Thread(target=scheduler_loop, daemon=True).start()
    server = ThreadingHTTPServer(("127.0.0.1", 8765), WatchlistHandler)
    print("Sporty car watchlist running at http://127.0.0.1:8765")
    server.serve_forever()


if __name__ == "__main__":
    main()
