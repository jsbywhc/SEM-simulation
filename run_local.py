#!/usr/bin/env python3
"""Run the SEM simulator through a small local HTTP server."""

from __future__ import annotations

import argparse
import functools
import http.server
import sys
import threading
import webbrowser
from pathlib import Path
from typing import Optional


PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_PORT = 8000
PORT_FALLBACK_COUNT = 10


class StaticRequestHandler(http.server.SimpleHTTPRequestHandler):
    """Serve project files with browser-friendly MIME types and no cache."""

    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".css": "text/css; charset=utf-8",
        ".js": "text/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
        ".svg": "image/svg+xml",
        ".webmanifest": "application/manifest+json",
    }

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def list_directory(self, path: str):  # type: ignore[override]
        self.send_error(404, "Directory listing is disabled")
        return None


class LocalHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Serve the SEM simulator locally and open it in a browser."
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind address (default: 127.0.0.1; use 0.0.0.0 for LAN access).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"Preferred port (default: {DEFAULT_PORT}).",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not open the browser automatically.",
    )
    parser.add_argument(
        "--strict-port",
        action="store_true",
        help="Exit instead of trying the next port when the preferred port is occupied.",
    )
    return parser.parse_args()


def create_server(host: str, preferred_port: int, strict_port: bool) -> LocalHTTPServer:
    if not 0 <= preferred_port <= 65535:
        raise ValueError("port must be between 0 and 65535")

    handler = functools.partial(StaticRequestHandler, directory=str(PROJECT_ROOT))
    ports = [preferred_port]
    if preferred_port != 0 and not strict_port:
        ports.extend(range(preferred_port + 1, preferred_port + PORT_FALLBACK_COUNT + 1))

    last_error: Optional[OSError] = None
    for port in ports:
        if port > 65535:
            break
        try:
            return LocalHTTPServer((host, port), handler)
        except OSError as exc:
            last_error = exc
            if strict_port or exc.errno not in {48, 98, 10048}:
                raise

    attempted = f"{preferred_port}-{min(preferred_port + PORT_FALLBACK_COUNT, 65535)}"
    raise OSError(f"No available port in range {attempted}") from last_error


def browser_host(bind_host: str) -> str:
    if bind_host in {"0.0.0.0", "::", "[::]"}:
        return "127.0.0.1"
    return bind_host


def main() -> int:
    args = parse_args()

    if not (PROJECT_ROOT / "index.html").is_file():
        print(f"Error: index.html was not found in {PROJECT_ROOT}", file=sys.stderr)
        return 1

    try:
        server = create_server(args.host, args.port, args.strict_port)
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    actual_port = server.server_address[1]
    url = f"http://{browser_host(args.host)}:{actual_port}/"

    print("SEM simulator local server is running.")
    print(f"Project: {PROJECT_ROOT}")
    print(f"Open:    {url}")
    if args.host in {"0.0.0.0", "::", "[::]"}:
        print(f"LAN:     http://<this-computer-LAN-IP>:{actual_port}/")
    if actual_port != args.port and args.port != 0:
        print(f"Note: port {args.port} was occupied; using {actual_port} instead.")
    print("Press Ctrl+C to stop the server.")

    if not args.no_browser:
        opener = threading.Timer(0.4, webbrowser.open, args=(url,))
        opener.daemon = True
        opener.start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())






