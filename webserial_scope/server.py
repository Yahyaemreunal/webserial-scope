"""WebSerial Scope HTTP sunucusu ve REST API."""

from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

from .telemetry import (
    analyze_channel,
    generate_simulated_frames,
    parse_telemetry_line,
    records_to_csv,
)

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def _handle_parse_batch(payload: dict[str, Any]) -> dict[str, Any]:
    lines = payload.get("lines", [])
    if not isinstance(lines, list) or not lines:
        raise ValueError("lines dizisi boş olamaz.")
    parsed = []
    for idx, line in enumerate(lines):
        parsed.append(parse_telemetry_line(str(line), default_time_ms=idx * 10.0))
    return {"frames": parsed}


API_ROUTES: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "/api/parse": _handle_parse_batch,
    "/api/analyze": lambda p: analyze_channel(
        p.get("samples", []), float(p.get("sample_rate_hz", 100.0))
    ),
    "/api/simulate": lambda p: generate_simulated_frames(
        waveform=str(p.get("waveform", "mixed")),
        freq_hz=float(p.get("freq_hz", 5.0)),
        amplitude=float(p.get("amplitude", 1.65)),
        offset=float(p.get("offset", 1.65)),
        sample_rate_hz=float(p.get("sample_rate_hz", 200.0)),
        count=int(p.get("count", 200)),
        noise=float(p.get("noise", 0.04)),
        seed=p.get("seed"),
    ),
    "/api/export-csv": lambda p: {"csv": records_to_csv(p.get("frames", []))},
}


class ScopeHandler(BaseHTTPRequestHandler):
    server_version = "WebSerialScope/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _serve_static(self, rel_path: str) -> None:
        clean_rel = rel_path.lstrip("/") or "index.html"
        target = (WEB_DIR / clean_rel).resolve()
        if not str(target).startswith(str(WEB_DIR.resolve())) or not target.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "Dosya bulunamadı")
            return

        mime, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/health":
            self._send_json(HTTPStatus.OK, {"ok": True, "service": "webserial-scope"})
            return
        self._serve_static(path)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        handler = API_ROUTES.get(path)
        if handler is None:
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Bilinmeyen API yolu"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 524288:
                raise ValueError("Geçersiz istek boyutu.")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("JSON nesnesi bekleniyor.")
            result = handler(payload)
            self._send_json(HTTPStatus.OK, {"ok": True, "result": result})
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})


def create_server(host: str = "127.0.0.1", port: int = 8132) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), ScopeHandler)
