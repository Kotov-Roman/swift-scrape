"""swift-scrape: async web scraper CLI.

Give it URLs and CSS selectors, get CSV or JSON back.

Example:
    python scraper.py \
        --url "https://news.ycombinator.com" \
        --item ".athing" \
        --field "title=.titleline > a" \
        --field "link=.titleline > a@href" \
        --out results.csv
"""

import argparse
import asyncio
import csv
import json
import sys
from pathlib import Path

import httpx
from selectolax.parser import HTMLParser

CONCURRENCY = 8
RETRIES = 3
UA = "Mozilla/5.0 (compatible; swift-scrape/1.0)"


def parse_field(spec: str) -> tuple[str, str, str | None]:
    """'name=selector@attr' -> (name, selector, attr or None for text)."""
    name, _, rest = spec.partition("=")
    if not rest:
        raise argparse.ArgumentTypeError(f"bad field spec: {spec!r}")
    selector, _, attr = rest.partition("@")
    return name.strip(), selector.strip(), (attr.strip() or None)


async def fetch(client: httpx.AsyncClient, url: str) -> str | None:
    for attempt in range(1, RETRIES + 1):
        try:
            r = await client.get(url, follow_redirects=True)
            r.raise_for_status()
            return r.text
        except httpx.HTTPError as exc:
            if attempt == RETRIES:
                print(f"[fail] {url}: {exc}", file=sys.stderr)
                return None
            await asyncio.sleep(1.5 * attempt)
    return None


def extract(
    html: str,
    url: str,
    item_selector: str | None,
    fields: list[tuple[str, str, str | None]],
) -> list[dict]:
    tree = HTMLParser(html)
    scopes = tree.css(item_selector) if item_selector else [tree]
    rows = []
    for scope in scopes:
        row: dict[str, str | None] = {"_source": url}
        for name, selector, attr in fields:
            node = scope.css_first(selector)
            if node is None:
                row[name] = None
            elif attr:
                row[name] = node.attributes.get(attr)
            else:
                row[name] = node.text(strip=True)
        rows.append(row)
    return rows


async def run(urls: list[str], args: argparse.Namespace) -> list[dict]:
    sem = asyncio.Semaphore(CONCURRENCY)
    results: list[dict] = []

    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": UA}) as client:

        async def worker(url: str) -> None:
            async with sem:
                html = await fetch(client, url)
            if html:
                results.extend(extract(html, url, args.item, args.field))

        await asyncio.gather(*(worker(u) for u in urls))
    return results


def save(rows: list[dict], out: Path) -> None:
    if out.suffix == ".json":
        out.write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        if not rows:
            out.write_text("")
            return
        keys = list(rows[0].keys())
        with out.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", action="append", default=[], help="page URL (repeatable)")
    p.add_argument("--url-file", type=Path, help="file with one URL per line")
    p.add_argument("--item", help="CSS selector for repeating items")
    p.add_argument(
        "--field",
        action="append",
        type=parse_field,
        required=True,
        help="field spec: name=selector or name=selector@attr (repeatable)",
    )
    p.add_argument("--out", type=Path, default=Path("results.csv"))
    args = p.parse_args()

    urls = list(args.url)
    if args.url_file:
        urls += [u.strip() for u in args.url_file.read_text().splitlines() if u.strip()]
    if not urls:
        p.error("no URLs given (use --url or --url-file)")

    rows = asyncio.run(run(urls, args))
    save(rows, args.out)
    print(f"{len(rows)} rows -> {args.out}")


if __name__ == "__main__":
    main()
