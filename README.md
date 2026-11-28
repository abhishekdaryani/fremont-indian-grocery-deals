# Fremont Indian Grocery Deals

Weekly sale-price comparison across three Fremont Indian grocery stores —
**New India Bazar**, **India Cash & Carry**, and **ApnaMandi** — with a
spouse-proof cart (quantities, units, and per-item notes).

Live site: https://abhishekdaryani.github.io/fremont-indian-grocery-deals/

## How it works

- The app is a static site (React + Vite + Tailwind CDN). All deal data lives
  in `public/data.json`, fetched at runtime — so a weekly data refresh never
  needs a rebuild.
- Every **Friday at noon Pacific** an automated job:
  1. Scrapes the three stores' weekly flyers
     (`tools/raw/<date>/`: New India Bazar flyer images, India Cash & Carry
     flyer image, ApnaMandi flyer PDF link from their flyer app).
  2. Extracts items / prices / units from the flyer images.
  3. Runs `tools/merge_week.py --prev public/data.json ...` to merge the new
     week into the **union catalog** (items ever seen stay listed; items not on
     sale show with no price).
  4. Commits the new `public/data.json` to `main` and updates `data.json` on
     the `gh-pages` branch, then pings Abhishek.

## Price normalization (`tools/merge_week.py`)

Flyer units are messy, so each store price is stored two ways:

```json
{ "price": 2.99, "unit": "10 lb bag",
  "stdUnit": "lb", "stdPrice": 0.299,
  "pack": "10 lb bag for $2.99" }
```

- Weight packs (e.g. "10 lb bag", "4lb", "500g") → per-**lb** for bulk
  produce/grains/dals, per-**100g** for small packs (< 900 g).
- Volumes (oils, "5 L bottle") → per-**L**.
- Counts ("ea", "bunch", "box", "pack") stay as-is; identical pack labels
  compare with each other.
- The "Best" badge compares `stdPrice` within the most common `stdUnit`.

Cross-store item matching is done with an explicit alias table (`ALIASES` in
`merge_week.py`) — e.g. KARELA → "Bitter Gourd (Karela)". Add new aliases
there as flyers introduce new name variants.

## Local dev

```bash
npm install
npm run dev      # vite dev server
npm run deploy   # build + push dist/ to gh-pages branch
```
