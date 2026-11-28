import { DealItem, StorePrice } from './types';

export interface BestPrice {
  store: string;
  price: StorePrice;
}

/** Cheapest price among the stores, comparing stdPrice within the same stdUnit.
 *  Uses the stdUnit that most stores quote in (ties broken by first-seen). */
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
