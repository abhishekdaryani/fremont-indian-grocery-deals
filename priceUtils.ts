import { DealItem, RegularPrice, SaleWindow, StoreSaleWindows, StorePrice } from './types';

/** The viewer's current date as YYYY-MM-DD, from local time — never UTC,
 *  so the stale marker flips on the viewer's own midnight, not UTC's. */
export function localToday(): string {
  const d = new Date();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${d.getFullYear()}-${m}-${day}`;
}

/** Resolve the window that applies to one item: its category's override
 *  when one exists for its store, else the store default. A plain
 *  {start, end} entry (legacy shape) is the store's default. Returns
 *  undefined when the store has no applicable window. */
export function resolveSaleWindow(
  windows: Record<string, StoreSaleWindows> | undefined,
  store: string,
  category?: string,
): SaleWindow | undefined {
  const sw = windows?.[store];
  if (!sw) return undefined;
  // Legacy plain window: {"start", "end"} is the store default.
  if ('start' in sw && 'end' in sw) return sw as SaleWindow;
  const rich = sw as { default?: SaleWindow; [c: string]: SaleWindow | undefined };
  if (category && rich[category]) return rich[category];
  return rich.default;
}

/** True when an item's sale window has ended for the viewer (today is past
 *  the window's end date; the end date itself still counts as current).
 *  An item with no applicable window is treated as current — the safe
 *  default for older data without sale_windows. ISO dates compare
 *  lexicographically, so no Date parsing (and no timezone shift) is needed. */
export function isSaleStale(
  windows: Record<string, StoreSaleWindows> | undefined,
  store: string,
  category?: string,
  today: string = localToday(),
): boolean {
  const w = resolveSaleWindow(windows, store, category);
  if (!w?.end) return false;
  return today > w.end;
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** Short end-date label for the stale marker, e.g. "Dec 6" — the end date
 *  of the window actually applied to this item (category override or store
 *  default). Parsed by hand from the ISO date so no timezone shift can
 *  move it a day. */
export function saleEndLabel(
  windows: Record<string, StoreSaleWindows> | undefined,
  store: string,
  category?: string,
): string | null {
  const w = resolveSaleWindow(windows, store, category);
  if (!w?.end) return null;
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(w.end);
  if (!m) return null;
  return `${MONTHS[Number(m[2]) - 1]} ${Number(m[3])}`;
}

/** The one store with regular prices today (New India Bazar, via store2k.com). */
export const REGULAR_STORE = 'New India Bazar';

/** Regular (non-sale) price for a store, if the catalog carries one. */
export function regularPrice(item: DealItem, store: string): RegularPrice | null {
  return item.regular_prices?.[store] ?? null;
}

/** Effective price for cart math: the sale price when the store has one,
 *  else that store's regular price. */
export function effectivePrice(item: DealItem, store: string): StorePrice | RegularPrice | null {
  return item.prices[store] ?? regularPrice(item, store);
}

export interface BestPrice {
  store: string;
  price: StorePrice;
}

/** Cheapest price among the stores, comparing stdPrice within the same stdUnit.
 *  Uses the stdUnit that most stores quote in (ties broken by first-seen).
 *  Sale prices only — regular prices never compete for the Best badge. */
export function bestPrice(item: DealItem, stores: string[]): BestPrice | null {
  const entries = stores
    .map(store => ({ store, price: item.prices[store] ?? null }))
    .filter((e): e is { store: string; price: StorePrice } => e.price != null);
  if (entries.length === 0) return null;

  const byUnit = new Map<string, { store: string; price: StorePrice }[]>();
  for (const e of entries) {
    const key = e.price.stdUnit.toLowerCase();
    if (!byUnit.has(key)) byUnit.set(key, []);
    byUnit.get(key)!.push(e);
  }
  let group = entries.map(e => ({ store: e.store, price: e.price }));
  for (const g of byUnit.values()) {
    if (g.length > group.length) group = g;
  }
  let best = group[0];
  for (const e of group) {
    if (e.price.stdPrice < best.price.stdPrice) best = e;
  }
  return best;
}

export function isBestPrice(item: DealItem, stores: string[], store: string): boolean {
  const best = bestPrice(item, stores);
  return best != null && best.store === store;
}

export interface EffectiveBest {
  store: string;
  price: StorePrice;
  /** True when the price is the regular shelf price, not a sale price. */
  isRegular: boolean;
}

/** Cheapest price for cart totals: the cheapest sale price across stores,
 *  falling back to the regular price only when the item has no sale price
 *  at any store. Regular prices never win the Best badge — this is only
 *  for totals, so a regular-only item still gets an estimate. */
export function bestEffectivePrice(item: DealItem, stores: string[]): EffectiveBest | null {
  const best = bestPrice(item, stores);
  if (best) return { ...best, isRegular: false };
  const rp = regularPrice(item, REGULAR_STORE);
  if (!rp) return null;
  return { store: REGULAR_STORE, price: rp, isRegular: true };
}

/** Estimated line total, only when the cart unit matches the advertised sale unit. */
export function lineTotal(qty: number, cartUnit: string, sale: StorePrice | null): number | null {
  if (!sale) return null;
  if (cartUnit.toLowerCase() !== sale.unit.toLowerCase()) return null;
  return qty * sale.price;
}

export function fmt(n: number): string {
  return n.toFixed(2);
}

/** Compact per-unit equivalent label, e.g. "$0.30/lb", or null when it adds nothing. */
export function equivLabel(sp: StorePrice): string | null {
  if (sp.stdUnit.toLowerCase() === sp.unit.toLowerCase()) return null;
  // advertised unit already expresses the std unit (e.g. "lb" vs "lb")
  return `$${fmt(sp.stdPrice)}/${sp.stdUnit}`;
}
