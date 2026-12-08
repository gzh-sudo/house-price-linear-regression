"""Dependency-free web server for the house-price regression demo."""

from __future__ import annotations

import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from regression import build_training_response, load_house_records


ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data.json"
STATIC_DIR = ROOT / "static"
HOUSES = load_house_records(DATA_PATH)


def parse_settings(payload: dict[str, object]) -> tuple[float, int, bool]:
    try:
        learning_rate = float(payload.get("learning_rate", 0.18))
        updates = int(payload.get("updates", 25))
        drop_typo = bool(payload.get("drop_typo", True))
    except (TypeError, ValueError) as error:
        raise ValueError("训练参数格式不正确") from error
    return learning_rate, updates, drop_typo


def default_payload() -> dict[str, object]:
    return build_training_response(HOUSES, learning_rate=0.18, updates=25)


class DemoServer(BaseHTTPRequestHandler):
    server_version = "HouseRegression/1.0"

    def do_GET(self) -> None:  # noqa: N802
        route = urlparse(self.path).path
        if route in {"/", "/index.html"}:
            self._send_static("index.html")
            return
        if route == "/api/bootstrap":
            self._send_json(default_payload())
            return
        if route == "/api/health":
            self._send_json({"status": "ok", "samples": len(HOUSES)})
            return

        relative = unquote(route).lstrip("/")
        self._send_static(relative)

    def do_POST(self) -> None:  # noqa: N802
        route = urlparse(self.path).path
        if route != "/api/model":
            self._send_json({"error": "接口不存在"}, HTTPStatus.NOT_FOUND)
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 32_768:
                raise ValueError("请求内容为空或过大")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("请求体必须是 JSON 对象")
            learning_rate, updates, drop_typo = parse_settings(payload)
            response = build_training_response(
                HOUSES,
                learning_rate=learning_rate,
                updates=updates,
                drop_typo=drop_typo,
            )
            self._send_json(response)
        except (json.JSONDecodeError, ValueError) as error:
            self._send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)

    def _send_static(self, relative: str) -> None:
        candidate = (STATIC_DIR / relative).resolve()
        try:
            candidate.relative_to(STATIC_DIR.resolve())
        except ValueError:
            self._send_json({"error": "文件不存在"}, HTTPStatus.NOT_FOUND)
            return

        if not candidate.is_file():
            self._send_json({"error": "文件不存在"}, HTTPStatus.NOT_FOUND)
            return

        content_types = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".svg": "image/svg+xml",
            ".png": "image/png",
            ".json": "application/json; charset=utf-8",
        }
        self.send_response(HTTPStatus.OK)
        self.send_header(
            "Content-Type",
            content_types.get(candidate.suffix.lower(), "application/octet-stream"),
        )
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(candidate.read_bytes())

    def _send_json(
        self,
        payload: object,
        status: HTTPStatus = HTTPStatus.OK,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[http] {self.address_string()} - {fmt % args}")


def run(host: str = "127.0.0.1", port: int = 8000) -> None:
    server = ThreadingHTTPServer((host, port), DemoServer)
    print(f"房价线性回归实验台: http://{host}:{port}")
    print("按 Ctrl+C 停止服务")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
    finally:
        server.server_close()


if __name__ == "__main__":
    run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
    )
