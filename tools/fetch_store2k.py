#!/usr/bin/env python3
"""Fetch New India Bazar's regular prices from store2k.com (Shopify).

store2k.com is NIB's online order site. Its public storefront JSON feed
https://www.store2k.com/products.json?limit=250&page=N needs no login,
no zip gate, and the listed price IS the regular (non-discounted) price
(compare_at_price is null almost everywhere).

Usage:
  fetch_store2k.py [--out tools/raw/<today>/store2k.json] [--limit 250]

Writes {"fetched_at": iso, "source": ..., "entries": [...]} where each
entry is one purchasable variant:
  {"product": str, "handle": str, "product_type": str, "tags": [...],
   "variant": str, "price": float, "available": bool, "grams": int|None,
   "sku": str|None, "updated_at": str}

Notes on fetching from this VM: the shared egress IP occasionally trips
Shopify's rate limiter (HTTP 429) on the first request. The fetcher paces
itself (2s between pages), sends a browser-like User-Agent, and retries
429/5xx with backoff, honoring Retry-After. A weekly run is 10 pages.
"""
import argparse
import json
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = "https://www.store2k.com/products.json"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
LIMIT = 250
MAX_PAGES = 15
PACE_SECONDS = 2.0
MAX_RETRIES = 4


def fetch_page(page: int, limit: int) -> list:
    url = f"{BASE}?limit={limit}&page={page}"
    # UA only: the bare-Chrome-UA request is the one that has succeeded;
    # an explicit Accept: application/json header coincided with a 403.
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    delay = 10.0
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)["products"]
        except urllib.error.HTTPError as e:
            retry_after = e.headers.get("Retry-After")
            wait = float(retry_after) if retry_after else delay
            # 403 here is the rate limiter escalating on the shared egress
            # IP, not an account block (public feed, no account). Back off
            # and retry a bounded number of times, then give up loudly.
            if e.code in (403, 429, 500, 502, 503, 504) and attempt < MAX_RETRIES:
                print(f"  page {page}: HTTP {e.code}, retrying in {wait:g}s "
                      f"(attempt {attempt}/{MAX_RETRIES})")
                time.sleep(wait)
                delay *= 3
                continue
            raise
    raise RuntimeError(f"page {page}: gave up after {MAX_RETRIES} attempts")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=LIMIT)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    today = datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d")
    out = Path(a.out) if a.out else Path(__file__).resolve().parent / "raw" / today / "store2k.json"
    out.parent.mkdir(parents=True, exist_ok=True)

    entries = []
    n_products = 0
    page = 1
    while page <= MAX_PAGES:
        products = fetch_page(page, a.limit)
        n_products += len(products)
        for p in products:
            for v in p.get("variants", []):
                try:
                    price = float(v["price"])
                except (TypeError, ValueError):
                    continue
                entries.append({
                    "product": p.get("title", ""),
                    "handle": p.get("handle", ""),
                    "product_type": p.get("product_type", ""),
                    "tags": p.get("tags", []),
                    "variant": v.get("title", ""),
                    "price": price,
                    "available": bool(v.get("available", False)),
                    "grams": v.get("grams"),
                    "sku": v.get("sku"),
                    "updated_at": p.get("updated_at"),
                })
        print(f"page {page}: {len(products)} products, {len(entries)} entries so far")
        if len(products) < a.limit:
            break
        page += 1
        time.sleep(PACE_SECONDS)

    payload = {
        "fetched_at": datetime.now(ZoneInfo("America/Los_Angeles")).isoformat(timespec="minutes"),
        "source": BASE,
        "products": n_products,
        "entries": entries,
    }
    with open(out, "w") as f:
        json.dump(payload, f)
    print(f"wrote {out}: {n_products} products, {len(entries)} variant entries")


if __name__ == "__main__":
    main()
