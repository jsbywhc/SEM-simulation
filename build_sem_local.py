#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import shutil
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen


BASE_URL = "https://myscope.training/"
DEFAULT_USER_AGENT = "SEM-Local-Builder/1.0 (+https://myscope.training/)"

CACHE_ROOTS = [
    Path("scraped_sem_simulator") / "myscope.training",
    Path("scraped_site") / "myscope.training",
]

STATIC_FILES = [
    "SEM_simulator.html",
    "css/reset.css",
    "css/SEM_simulator.css",
    "css/custom-dd-jquery-ui.css",
    "css/jquery-ui-slider-pips.min.css",
    "js/jquery-3.2.1.min.js",
    "js/jquery-ui.min.js",
    "js/simulator_snippets.js",
    "js/SEM_instruction_steps.js",
    "js/SEM_steps.js",
    "js/resize.js",
    "js/StackBlur.js",
    "js/jquery-ui-slider-pips.min.js",
    "js/SEM_simulator.js",
    "images/simulator/warning.svg",
    "images/simulator/resize.svg",
    "images/simulator/SEM/sem_bkgw.svg",
    "images/simulator/SEM/instructions.svg",
    "images/simulator/button-ht.svg",
    "images/simulator/button-ht-on.svg",
    "images/simulator/slider.svg",
    "images/simulator/button.svg",
    "images/simulator/button-on.svg",
    "images/simulator/info.svg",
    "images/simulator/APT/btn_drop.png",
    "images/simulator/APT/btn_drop_hov.png",
    "images/simulator/APT/ui-bg_highlight-hard_100_f4f0ec_1x100.png",
    "images/simulator/APT/arrow_drop.png",
    "images/SEM-module/figure_34.svg",
]

SAMPLE_NAMES = [
    "wood_SE.jpg",
    "pollen_SE.jpg",
    "rock_SE.jpg",
    "steel_SE.jpg",
    "wood_BSE.jpg",
    "pollen_BSE.jpg",
    "rock_BSE.jpg",
    "steel_BSE.jpg",
]


def build_resource_list() -> list[str]:
    resources = list(STATIC_FILES)

    for name in SAMPLE_NAMES:
        resources.append(f"images/simulator/SEM/{name}")
        resources.append(f"images/simulator/SEM/optimal/{name}")

    for index in range(1, 106):
        resources.append(f"images/simulator/SEM/chamber/chamber_00{index}.jpg")

    return sorted(dict.fromkeys(resources))


def copy_from_cache(relative_path: str, output_root: Path) -> bool:
    destination = output_root / relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)

    for cache_root in CACHE_ROOTS:
        candidate = cache_root / relative_path
        if candidate.exists():
            shutil.copy2(candidate, destination)
            print(f"[cache] {relative_path}")
            return True

    return False


def download_file(relative_path: str, output_root: Path, user_agent: str, timeout: float, retries: int) -> None:
    destination = output_root / relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    url = urljoin(BASE_URL, relative_path)
    last_error: Exception | None = None

    for attempt in range(1, retries + 1):
        try:
            request = Request(url, headers={"User-Agent": user_agent})
            with urlopen(request, timeout=timeout) as response:
                destination.write_bytes(response.read())
            print(f"[download] {relative_path}")
            return
        except (HTTPError, URLError, OSError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(0.4)

    raise RuntimeError(f"download failed: {relative_path}: {last_error}")


def patch_html(output_root: Path) -> None:
    html_path = output_root / "SEM_simulator.html"
    content = html_path.read_text(encoding="utf-8", errors="replace")

    analytics_block = re.compile(
        r"<!-- GA4 tag -->.*?<!-- End Google Analytics -->",
        re.DOTALL,
    )
    content = analytics_block.sub(
        "<script>\nfunction consentGranted() {}\n</script>",
        content,
    )
    content = re.sub(
        r"<!-- Google Tag Manager \(noscript\) -->.*?<!-- End Google Tag Manager \(noscript\) -->",
        "",
        content,
        flags=re.DOTALL,
    )

    html_path.write_text(content, encoding="utf-8")


def patch_js(output_root: Path) -> None:
    simulator_js_path = output_root / "js" / "SEM_simulator.js"
    simulator_js = simulator_js_path.read_text(encoding="utf-8", errors="replace")
    simulator_js = simulator_js.replace("../images/simulator/SEM/", "images/simulator/SEM/")
    simulator_js_path.write_text(simulator_js, encoding="utf-8")

    instruction_js_path = output_root / "js" / "SEM_instruction_steps.js"
    instruction_js = instruction_js_path.read_text(encoding="utf-8", errors="replace")
    instruction_js = instruction_js.replace(
        "https://myscope.training/images/SEM-module/figure_34.svg",
        "images/SEM-module/figure_34.svg",
    )
    instruction_js_path.write_text(instruction_js, encoding="utf-8")


def patch_css(output_root: Path) -> None:
    css_path = output_root / "css" / "custom-dd-jquery-ui.css"
    css = css_path.read_text(encoding="utf-8", errors="replace")
    css = css.replace('url("/images/', 'url("../images/')
    css_path.write_text(css, encoding="utf-8")


def write_run_helper(output_root: Path) -> None:
    helper_path = output_root / "README_LOCAL.txt"
    helper_path.write_text(
        "本地运行方式:\n"
        "1. 在当前目录执行: python -m http.server 8000\n"
        "2. 浏览器打开: http://127.0.0.1:8000/SEM_simulator.html\n"
        "也可以直接双击 SEM_simulator.html，页面大部分功能可工作，但推荐使用本地 HTTP 服务。\n",
        encoding="utf-8",
    )


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a local runnable SEM simulator package.")
    parser.add_argument("--output-dir", default="sem_simulator_local", help="Output directory.")
    parser.add_argument("--timeout", type=float, default=20.0, help="Per-request timeout in seconds.")
    parser.add_argument("--retries", type=int, default=3, help="Retries per file.")
    parser.add_argument("--user-agent", default=DEFAULT_USER_AGENT, help="HTTP User-Agent header.")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    output_root = Path(args.output_dir).resolve()
    output_root.mkdir(parents=True, exist_ok=True)

    resources = build_resource_list()
    failures: list[str] = []

    for relative_path in resources:
        destination = output_root / relative_path
        if destination.exists():
            continue

        if copy_from_cache(relative_path, output_root):
            continue

        try:
            download_file(relative_path, output_root, args.user_agent, args.timeout, args.retries)
        except RuntimeError as exc:
            failures.append(str(exc))

    if failures:
        print("[warn] some files failed to download:")
        for failure in failures:
            print(f"  - {failure}")

    patch_html(output_root)
    patch_js(output_root)
    patch_css(output_root)
    write_run_helper(output_root)

    if failures:
        return 1

    print(f"[done] local package ready: {output_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
