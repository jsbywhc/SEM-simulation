#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import posixpath
import re
import sys
import time
from collections import deque
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable
from urllib import robotparser
from urllib.error import HTTPError, URLError
from urllib.parse import ParseResult, unquote, urldefrag, urljoin, urlparse, urlunparse
from urllib.request import Request, urlopen


HTML_CONTENT_TYPES = {
    "text/html",
    "application/xhtml+xml",
}
CSS_CONTENT_TYPES = {
    "text/css",
}

CSS_URL_PATTERN = re.compile(r"url\((['\"]?)([^'\"\)]+)\1\)", re.IGNORECASE)
CSS_IMPORT_PATTERN = re.compile(r"@import\s+(?:url\()?['\"]?([^'\"\);\s]+)", re.IGNORECASE)
DEFAULT_USER_AGENT = "SEM-Scraper/1.0 (+https://myscope.training/)"


def strip_fragment(url: str) -> str:
    return urldefrag(url).url


def normalize_url(url: str) -> str:
    parsed = urlparse(strip_fragment(url))
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    path = parsed.path or "/"
    normalized = ParseResult(
        scheme=scheme,
        netloc=netloc,
        path=path,
        params="",
        query=parsed.query,
        fragment="",
    )
    return urlunparse(normalized)


def is_http_url(url: str) -> bool:
    return urlparse(url).scheme in {"http", "https"}


def is_same_origin(url: str, origin: str) -> bool:
    return urlparse(url).netloc.lower() == origin.lower()


def guess_is_page_url(url: str) -> bool:
    path = urlparse(url).path
    if not path or path.endswith("/"):
        return True
    extension = posixpath.splitext(path)[1].lower()
    return extension in {"", ".html", ".htm", ".php", ".asp", ".aspx", ".jsp"}


def safe_segment(segment: str) -> str:
    decoded = unquote(segment).strip()
    if not decoded:
        return "_"

    cleaned = []
    for char in decoded:
        if char in '<>:"\\|?*':
            cleaned.append("_")
        else:
            cleaned.append(char)
    result = "".join(cleaned).strip(". ")
    return result or "_"


def build_output_path(url: str, content_type: str | None, output_root: Path) -> Path:
    parsed = urlparse(url)
    path = unquote(parsed.path or "/")
    segments = [safe_segment(part) for part in path.split("/") if part]

    if not segments:
        segments = ["index.html"]
    elif path.endswith("/"):
        segments.append("index.html")
    else:
        extension = posixpath.splitext(segments[-1])[1]
        if content_type in HTML_CONTENT_TYPES and not extension:
            segments.append("index.html")
        elif not extension and content_type:
            guessed_extension = mimetypes.guess_extension(content_type.partition(";")[0].strip())
            if guessed_extension:
                segments[-1] = f"{segments[-1]}{guessed_extension}"

    if parsed.query:
        digest = hashlib.sha1(parsed.query.encode("utf-8")).hexdigest()[:10]
        name = segments[-1]
        stem, extension = posixpath.splitext(name)
        segments[-1] = f"{stem}__q_{digest}{extension}"

    return output_root.joinpath(parsed.netloc, *segments)


def decode_body(body: bytes, content_type: str | None) -> str:
    encoding = "utf-8"
    if content_type:
        parts = [part.strip() for part in content_type.split(";")]
        for part in parts[1:]:
            if part.lower().startswith("charset="):
                encoding = part.split("=", 1)[1].strip() or "utf-8"
                break
    try:
        return body.decode(encoding, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


class LinkExtractor(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.urls: set[str] = set()
        self._in_style = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {name.lower(): value for name, value in attrs if value}

        for attr_name in ("href", "src", "data-src", "poster"):
            value = attr_map.get(attr_name)
            if value:
                self._add_url(value)

        for attr_name in ("srcset", "data-srcset"):
            value = attr_map.get(attr_name)
            if value:
                self._add_srcset(value)

        style_value = attr_map.get("style")
        if style_value:
            self._add_css_urls(style_value)

        if tag.lower() == "style":
            self._in_style = True

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "style":
            self._in_style = False

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._add_css_urls(data)

    def _add_srcset(self, srcset: str) -> None:
        for candidate in srcset.split(","):
            url = candidate.strip().split(" ", 1)[0]
            if url:
                self._add_url(url)

    def _add_css_urls(self, text: str) -> None:
        for match in CSS_URL_PATTERN.finditer(text):
            self._add_url(match.group(2))

    def _add_url(self, raw_url: str) -> None:
        candidate = raw_url.strip()
        if not candidate:
            return
        lowered = candidate.lower()
        if lowered.startswith(("javascript:", "mailto:", "tel:", "data:")):
            return
        absolute = normalize_url(urljoin(self.base_url, candidate))
        if is_http_url(absolute):
            self.urls.add(absolute)


def extract_css_urls(css_text: str, base_url: str) -> set[str]:
    discovered: set[str] = set()

    for match in CSS_URL_PATTERN.finditer(css_text):
        candidate = match.group(2).strip()
        if candidate:
            absolute = normalize_url(urljoin(base_url, candidate))
            if is_http_url(absolute):
                discovered.add(absolute)

    for match in CSS_IMPORT_PATTERN.finditer(css_text):
        candidate = match.group(1).strip()
        if candidate:
            absolute = normalize_url(urljoin(base_url, candidate))
            if is_http_url(absolute):
                discovered.add(absolute)

    return discovered


@dataclass
class FetchRecord:
    url: str
    final_url: str
    status: int
    content_type: str | None
    saved_to: str | None
    error: str | None


class RobotsPolicy:
    def __init__(self, base_url: str, user_agent: str, enabled: bool) -> None:
        self.user_agent = user_agent
        self.enabled = enabled
        self.available = False
        self.parser = robotparser.RobotFileParser()

        if not enabled:
            return

        robots_url = normalize_url(urljoin(base_url, "/robots.txt"))
        self.parser.set_url(robots_url)
        try:
            self.parser.read()
            self.available = True
        except (HTTPError, URLError, OSError):
            self.available = False

    def can_fetch(self, url: str) -> bool:
        if not self.enabled or not self.available:
            return True
        return self.parser.can_fetch(self.user_agent, url)


class SiteScraper:
    def __init__(
        self,
        start_url: str,
        output_dir: Path,
        max_pages: int,
        max_files: int,
        delay_seconds: float,
        user_agent: str,
        respect_robots: bool,
        timeout_seconds: float,
        follow_pages: bool,
    ) -> None:
        self.start_url = normalize_url(start_url)
        self.origin = urlparse(self.start_url).netloc
        self.output_dir = output_dir
        self.max_pages = max_pages
        self.max_files = max_files
        self.delay_seconds = delay_seconds
        self.user_agent = user_agent
        self.timeout_seconds = timeout_seconds
        self.follow_pages = follow_pages
        self.robots = RobotsPolicy(self.start_url, user_agent, respect_robots)
        self.records: list[FetchRecord] = []
        self.visited: set[str] = set()
        self.page_count = 0

    def run(self) -> None:
        queue: deque[str] = deque([self.start_url])

        while queue and len(self.visited) < self.max_files:
            current_url = queue.popleft()
            current_url = normalize_url(current_url)

            if current_url in self.visited:
                continue

            if not is_same_origin(current_url, self.origin):
                continue

            if guess_is_page_url(current_url) and self.page_count >= self.max_pages:
                continue

            if not self.robots.can_fetch(current_url):
                self.records.append(
                    FetchRecord(
                        url=current_url,
                        final_url=current_url,
                        status=0,
                        content_type=None,
                        saved_to=None,
                        error="blocked by robots.txt",
                    )
                )
                self.visited.add(current_url)
                continue

            print(f"[fetch] {current_url}")
            record, discovered = self.fetch(current_url)
            self.records.append(record)
            self.visited.add(current_url)
            if record.error is None:
                self.visited.add(record.final_url)

            if record.error is None and record.content_type in HTML_CONTENT_TYPES:
                self.page_count += 1
                for url in discovered:
                    if not self.follow_pages and guess_is_page_url(url):
                        continue
                    if url not in self.visited and is_same_origin(url, self.origin):
                        queue.append(url)
            elif record.error is None and record.content_type in CSS_CONTENT_TYPES:
                for url in discovered:
                    if url not in self.visited and is_same_origin(url, self.origin):
                        queue.append(url)

            if self.delay_seconds > 0:
                time.sleep(self.delay_seconds)

        self.write_manifest()

    def fetch(self, url: str) -> tuple[FetchRecord, set[str]]:
        request = Request(url, headers={"User-Agent": self.user_agent})
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                final_url = normalize_url(response.geturl())
                status = getattr(response, "status", 200)
                content_type = response.headers.get_content_type()
                body = response.read()

            save_path = build_output_path(final_url, content_type, self.output_dir)
            save_path.parent.mkdir(parents=True, exist_ok=True)
            save_path.write_bytes(body)

            discovered: set[str] = set()
            if content_type in HTML_CONTENT_TYPES:
                html = decode_body(body, response.headers.get("Content-Type"))
                parser = LinkExtractor(final_url)
                parser.feed(html)
                discovered = parser.urls
            elif content_type in CSS_CONTENT_TYPES:
                css_text = decode_body(body, response.headers.get("Content-Type"))
                discovered = extract_css_urls(css_text, final_url)

            return (
                FetchRecord(
                    url=url,
                    final_url=final_url,
                    status=status,
                    content_type=content_type,
                    saved_to=str(save_path),
                    error=None,
                ),
                discovered,
            )
        except HTTPError as exc:
            return (
                FetchRecord(
                    url=url,
                    final_url=url,
                    status=exc.code,
                    content_type=None,
                    saved_to=None,
                    error=str(exc),
                ),
                set(),
            )
        except (URLError, OSError) as exc:
            return (
                FetchRecord(
                    url=url,
                    final_url=url,
                    status=0,
                    content_type=None,
                    saved_to=None,
                    error=str(exc),
                ),
                set(),
            )

    def write_manifest(self) -> None:
        manifest_path = self.output_dir / "manifest.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "start_url": self.start_url,
            "origin": self.origin,
            "page_count": self.page_count,
            "file_count": len(self.records),
            "records": [asdict(record) for record in self.records],
        }
        manifest_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"[done] manifest saved to {manifest_path}")


def parse_args(argv: Iterable[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape a same-origin website to disk.")
    parser.add_argument(
        "start_url",
        nargs="?",
        default="https://myscope.training/SEM_simulator.html",
        help="Entry URL to scrape.",
    )
    parser.add_argument(
        "--output-dir",
        default="scraped_site",
        help="Directory where downloaded files and manifest are saved.",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=100,
        help="Maximum number of HTML pages to crawl.",
    )
    parser.add_argument(
        "--max-files",
        type=int,
        default=1000,
        help="Maximum total number of fetched URLs, including assets.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.3,
        help="Delay in seconds between requests.",
    )
    parser.add_argument(
        "--user-agent",
        default=DEFAULT_USER_AGENT,
        help="HTTP User-Agent header.",
    )
    parser.add_argument(
        "--ignore-robots",
        action="store_true",
        help="Disable robots.txt checks.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=20.0,
        help="HTTP timeout in seconds.",
    )
    parser.add_argument(
        "--follow-pages",
        action="store_true",
        help="Follow linked same-origin HTML pages beyond the entry page.",
    )
    return parser.parse_args(list(argv))


def main(argv: Iterable[str]) -> int:
    args = parse_args(argv)
    output_dir = Path(args.output_dir).resolve()
    scraper = SiteScraper(
        start_url=args.start_url,
        output_dir=output_dir,
        max_pages=args.max_pages,
        max_files=args.max_files,
        delay_seconds=args.delay,
        user_agent=args.user_agent,
        respect_robots=not args.ignore_robots,
        timeout_seconds=args.timeout,
        follow_pages=args.follow_pages,
    )
    scraper.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
