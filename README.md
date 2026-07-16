# swift-scrape

Async web scraper as a single-file CLI. Point it at URLs, describe what you want with CSS selectors, get CSV or JSON.

## Features

- Async fetching with configurable concurrency (8 parallel requests by default)
- Automatic retries with backoff on flaky pages
- Declarative extraction: `--field "price=.price-tag"` for text, `--field "link=a.title@href"` for attributes
- Repeating items via `--item` scope selector (tables, cards, listings)
- Output to CSV or JSON, picked by file extension

## Usage

```bash
pip install -r requirements.txt

# Scrape Hacker News front page titles and links
python scraper.py \
  --url "https://news.ycombinator.com" \
  --item ".athing" \
  --field "title=.titleline > a" \
  --field "link=.titleline > a@href" \
  --out hn.csv

# Many pages from a file, JSON out
python scraper.py --url-file pages.txt --field "h1=h1" --out data.json
```

## Stack

Python 3.11+, httpx, selectolax (fast C-based HTML parser).

Respect target sites: check `robots.txt` and terms before scraping.

## License

MIT
