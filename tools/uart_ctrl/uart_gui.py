"""Launch the local FROG FPGA Control Center web application."""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.uart_ctrl import uart_ctrl
from tools.uart_ctrl.gui_controller import GuiController, GuiError


ASSET_ROOT = Path(__file__).resolve().parent / "gui"
MAX_REQUEST_BYTES = 1024 * 1024
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
}


def _integer(value: object, name: str) -> int:
    if isinstance(value, bool):
        raise GuiError(f"{name} must be an integer")
    try:
        return uart_ctrl.parse_integer(str(value))
    except argparse.ArgumentTypeError as exc:
        raise GuiError(f"{name}: {exc}") from exc


def _float(value: object, name: str) -> float:
    try:
        return uart_ctrl.positive_float(str(value))
    except argparse.ArgumentTypeError as exc:
        raise GuiError(f"{name}: {exc}") from exc


class ControlCenterHandler(BaseHTTPRequestHandler):
    controller: GuiController
    server_version = "FROGControlCenter/1"

    def log_message(self, format: str, *args: object) -> None:
        try:
            print(f"FROG GUI HTTP: {format % args}", flush=True)
        except (BrokenPipeError, OSError):
            # A closed launcher console must not break HTTP responses.
            pass

    def _security_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'",
        )

    def _send_json(self, status: HTTPStatus, payload: dict) -> None:
        encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self._security_headers()
        self.end_headers()
        self.wfile.write(encoded)

    def _send_asset(self, path: Path) -> None:
        if not path.is_file() or path.parent != ASSET_ROOT:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        encoded = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", CONTENT_TYPES.get(path.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(encoded)))
        self._security_headers()
        self.end_headers()
        self.wfile.write(encoded)

    def _read_payload(self) -> dict:
        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            raise GuiError("API requests must use Content-Type: application/json")
        length_text = self.headers.get("Content-Length", "0")
        try:
            length = int(length_text)
        except ValueError as exc:
            raise GuiError("Invalid Content-Length header") from exc
        if not 0 <= length <= MAX_REQUEST_BYTES:
            raise GuiError(f"Request body must be at most {MAX_REQUEST_BYTES} bytes")
        try:
            value = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise GuiError(f"Request body is not valid UTF-8 JSON: {exc}") from exc
        if not isinstance(value, dict):
            raise GuiError("Request JSON must be an object")
        return value

    def _validate_local_origin(self) -> None:
        origin = self.headers.get("Origin")
        if not origin:
            return
        parsed = urlparse(origin)
        expected = self.headers.get("Host", "")
        if parsed.scheme not in {"http", "https"} or parsed.netloc != expected:
            raise GuiError("Cross-origin control requests are not allowed")

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in {"/", "/index.html"}:
            self._send_asset(ASSET_ROOT / "index.html")
        elif path == "/app.css":
            self._send_asset(ASSET_ROOT / "app.css")
        elif path == "/app.js":
            self._send_asset(ASSET_ROOT / "app.js")
        elif path == "/api/state":
            self._send_json(HTTPStatus.OK, {"ok": True, "data": self.controller.state()})
        elif path == "/api/vga/font":
            self._send_json(HTTPStatus.OK, {"ok": True, "data": self.controller.vga_font()})
        elif path == "/api/diagnostics":
            self._send_json(HTTPStatus.OK, {"ok": True, "data": self.controller.diagnostics()})
        elif path == "/api/health":
            self._send_json(HTTPStatus.OK, {"ok": True, "data": {"service": "frog-fpga-control-center"}})
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        try:
            payload = self._read_payload()
            # Drain the bounded request body before rejecting an Origin. On
            # Windows, closing a socket with unread request bytes can reset the
            # connection before the client receives our structured 400 reply.
            self._validate_local_origin()
            result, asynchronous = self._dispatch(urlparse(self.path).path, payload)
        except (GuiError, ValueError) as exc:
            self._send_json(
                HTTPStatus.CONFLICT if getattr(exc, "kind", "") == "busy" else HTTPStatus.BAD_REQUEST,
                {
                    "ok": False,
                    "error": {
                        "kind": getattr(exc, "kind", "gui-error"),
                        "message": str(exc),
                        "remediation": getattr(exc, "remediation", "Correct the request and try again."),
                    },
                },
            )
        except Exception as exc:
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {
                    "ok": False,
                    "error": {
                        "kind": "internal-error",
                        "message": str(exc),
                        "remediation": "Copy Diagnostics and inspect the local GUI console.",
                    },
                },
            )
        else:
            self._send_json(
                HTTPStatus.ACCEPTED if asynchronous else HTTPStatus.OK,
                {"ok": True, "data": result},
            )

    def _dispatch(self, path: str, payload: dict) -> tuple[dict, bool]:
        c = self.controller
        if path == "/api/ports/refresh":
            return c.refresh_ports(), False
        if path == "/api/connect":
            return c.connect(
                str(payload.get("port", "")),
                _integer(payload.get("baud", uart_ctrl.DEFAULT_BAUD), "baud"),
                _float(payload.get("timeout", uart_ctrl.DEFAULT_TIMEOUT_SECONDS), "timeout"),
                str(payload.get("transport", "auto")),
            ), True
        if path == "/api/disconnect":
            return c.disconnect(), True
        if path == "/api/ping":
            return c.ping(), True
        if path == "/api/cpu":
            return c.cpu_command(str(payload.get("command", ""))), True
        if path == "/api/memory/read":
            return c.memory_read(
                _integer(payload.get("address"), "address"),
                _integer(payload.get("byte_enable", 0xF), "byte_enable"),
            ), True
        if path == "/api/memory/write":
            return c.memory_write(
                _integer(payload.get("address"), "address"),
                _integer(payload.get("data"), "data"),
                _integer(payload.get("byte_enable", 0xF), "byte_enable"),
            ), True
        if path == "/api/board/refresh":
            return c.refresh_board(), True
        if path == "/api/board/write":
            return c.write_board_register(
                str(payload.get("register", "")), _integer(payload.get("value"), "value")
            ), True
        if path == "/api/vga/refresh":
            return c.refresh_vga(), True
        if path == "/api/games/play":
            return c.play_game(
                str(payload.get("game", "")),
                port=str(payload.get("port", "")),
                baud=_integer(payload.get("baud", uart_ctrl.DEFAULT_BAUD), "baud"),
                timeout=_float(payload.get("timeout", uart_ctrl.DEFAULT_TIMEOUT_SECONDS), "timeout"),
                transport=str(payload.get("transport", "auto")),
                toolchain=str(payload.get("toolchain", "auto")),
            ), True
        if path == "/api/live/start":
            return c.start_live_update(_float(payload.get("interval", 2.0), "interval")), False
        if path == "/api/live/stop":
            return c.stop_live_update(), False
        if path == "/api/program/build":
            return c.builder_flow(
                "build-software", str(payload.get("selector", "")), str(payload.get("toolchain", "auto"))
            ), True
        if path == "/api/program/load":
            return c.load_image(str(payload.get("selector", ""))), True
        if path == "/api/fpga/full":
            return c.builder_flow(
                "full-compile", str(payload.get("selector", "")), str(payload.get("toolchain", "auto"))
            ), True
        if path == "/api/fpga/reload":
            return c.builder_flow(
                "mif-reload", str(payload.get("selector", "")),
                str(payload.get("toolchain", "auto")),
                str(payload.get("base_selector", "")) or None,
            ), True
        if path == "/api/fpga/program":
            return c.builder_flow(
                "program-fpga", str(payload.get("selector", "")), "auto",
                str(payload.get("base_selector", "")) or None,
            ), True
        if path == "/api/input/text":
            return c.application_input_send(str(payload.get("text", ""))), True
        if path == "/api/input/key":
            return c.game_input_key(
                str(payload.get("key", "")), str(payload.get("action", "tap"))
            ), True
        if path == "/api/input/clear":
            return c.clear_application_input(), False
        if path == "/api/logs/clear":
            return c.clear_logs(), False
        if path == "/api/operation/clear":
            c.clear_completed_operation()
            return {"cleared": True}, False
        raise GuiError(f"Unknown API route: {path}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="frog-uart-gui",
        description=(
            "Launch the local FROG FPGA Control Center. The GUI reuses the "
            "repository UART host/control and builder-owned FPGA backends."
        ),
        allow_abbrev=False,
    )
    parser.add_argument("--host", default="127.0.0.1", help="HTTP bind host (default: 127.0.0.1)")
    parser.add_argument("--http-port", type=int, default=8765, help="HTTP port (default: 8765)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the local page automatically")
    parser.add_argument(
        "--allow-remote",
        action="store_true",
        help="Permit a non-loopback bind; use only on a trusted network",
    )
    return parser


def main(argv: list[str] | None = None, *, controller: GuiController | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not 1 <= args.http_port <= 65535:
        build_parser().error("--http-port must be in the range 1..65535")
    if args.host not in {"127.0.0.1", "localhost"} and not args.allow_remote:
        build_parser().error("non-loopback --host requires --allow-remote")
    app = controller or GuiController()
    app.refresh_ports()

    class BoundHandler(ControlCenterHandler):
        pass

    BoundHandler.controller = app
    server = ThreadingHTTPServer((args.host, args.http_port), BoundHandler)
    display_host = "127.0.0.1" if args.host in {"0.0.0.0", "::"} else args.host
    url = f"http://{display_host}:{args.http_port}/"
    print(f"FROG FPGA Control Center: {url}", flush=True)
    print("Press Ctrl+C to stop the local server.", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        try:
            app.shutdown()
        finally:
            server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
