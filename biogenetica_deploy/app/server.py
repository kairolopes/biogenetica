from __future__ import annotations

import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from analyzer import analyze_file
from storage import EXPORTS_DIR, get_case, list_cases, save_case

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
BASE_PATH = (os.environ.get("BASE_PATH") or "/").rstrip("/")
if not BASE_PATH:
    BASE_PATH = "/"
if not BASE_PATH.startswith("/"):
    BASE_PATH = "/" + BASE_PATH
PORT = int(os.environ.get("PORT", "8000"))


class Handler(BaseHTTPRequestHandler):
    server_version = "SaraExomaPlatform/0.3"

    def do_GET(self):
        parsed = urlparse(self.path)
        path = normalize_path(parsed.path)
        if path in {"", "/"}:
            self.serve_index()
            return
        if path == "/app.js":
            self.serve_file(STATIC / "app.js", "application/javascript; charset=utf-8")
            return
        if path == "/styles.css":
            self.serve_file(STATIC / "styles.css", "text/css; charset=utf-8")
            return
        if path == "/health":
            self.send_json({"ok": True, "service": "sara-exoma-platform", "base_path": BASE_PATH})
            return
        if path == "/api/cases":
            limit = int(parse_qs(parsed.query).get("limit", ["100"])[0])
            self.send_json({"ok": True, "cases": [summarize_case(case) for case in list_cases(limit=limit)]})
            return
        if path.startswith("/api/cases/"):
            case_id = int(path.rsplit("/", 1)[-1])
            try:
                self.send_json({"ok": True, "case": enrich_case(get_case(case_id))})
            except KeyError as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.NOT_FOUND)
            return
        if path.startswith("/exports/"):
            target = EXPORTS_DIR / Path(path.replace("/exports/", "")).name
            content_type = "application/octet-stream"
            if target.suffix == ".md":
                content_type = "text/markdown; charset=utf-8"
            elif target.suffix == ".json":
                content_type = "application/json; charset=utf-8"
            elif target.suffix == ".html":
                content_type = "text/html; charset=utf-8"
            self.serve_file(target, content_type, as_attachment=target.suffix in {'.md', '.json'})
            return
        self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

    def do_POST(self):
        path = normalize_path(self.path)
        if path != "/api/analyze":
            self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = self.rfile.read(length)
            data = json.loads(payload.decode("utf-8"))
            filename = data.get("filename") or "uploaded-file"
            content = data.get("content") or ""
            context = data.get("context") or {}
            context.setdefault("deploy_base_path", BASE_PATH)
            analysis = analyze_file(filename=filename, content=content, context=context)
            saved = save_case(filename=filename, file_type=analysis["file_type"], context=context, analysis=analysis)
            self.send_json({"ok": True, "analysis": analysis, "case": summarize_case(saved)})
        except Exception as exc:
            self.send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)

    def serve_index(self):
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        html = html.replace("__BASE_PATH__", BASE_PATH)
        raw = html.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def serve_file(self, path: Path, content_type: str, as_attachment: bool = False):
        if not path.exists():
            self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
            return
        raw = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        if as_attachment:
            self.send_header("Content-Disposition", f'attachment; filename="{path.name}"')
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def send_json(self, payload: dict, status: int = HTTPStatus.OK):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, fmt: str, *args):
        return


def normalize_path(path: str) -> str:
    if path == BASE_PATH:
        return "/"
    if path.startswith(BASE_PATH + "/"):
        return path[len(BASE_PATH):]
    return path


def export_stem(case_row: dict) -> str:
    return f"{case_row['case_code'].lower().replace(' ', '-').replace('/', '-')}-{case_row['id']}"


def summarize_case(saved: dict) -> dict:
    analysis = saved.get("analysis", {})
    stem = export_stem(saved)
    return {
        "id": saved["id"],
        "case_code": saved["case_code"],
        "patient_label": saved["patient_label"],
        "filename": saved["filename"],
        "file_type": saved["file_type"],
        "created_at": saved["created_at"],
        "priority_count": saved["priority_count"],
        "report_markdown": analysis.get("report_markdown", ""),
        "export_markdown_url": f"{BASE_PATH}/exports/{stem}.md",
        "export_json_url": f"{BASE_PATH}/exports/{stem}.json",
        "export_html_url": f"{BASE_PATH}/exports/{stem}.html",
    }


def enrich_case(saved: dict) -> dict:
    result = dict(saved)
    result.update(summarize_case(saved))
    return result


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Sara Exoma Platform rodando em http://0.0.0.0:{PORT}{BASE_PATH}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
