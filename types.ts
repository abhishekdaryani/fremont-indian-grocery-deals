export interface StorePrice {
  /** Advertised price, e.g. 2.99 */
  price: number;
  /** Advertised unit label, e.g. "10 lb bag", "ea", "100g box" */
  unit: string;
  /** Normalized comparable unit, e.g. "lb", "ea", "L", "100g" */
  stdUnit: string;
  /** Price per stdUnit, for cross-store comparison */
  stdPrice: number;
  /** Multi-buy deal text, e.g. "4 for $1.00" */
  deal?: string;
  /** Advertised pack detail when normalized, e.g. "10 lb bag for $2.99" */
  pack?: string;
}

/** Regular (non-sale) shelf price from a store's order site, e.g. store2k.com.
 *  Same shape as StorePrice minus deal/pack, plus stock status. Shown even
 *  when the order site lists the item out of stock. Never a "Best" price. */
export interface RegularPrice {
  /** Shelf price, e.g. 4.39 */
  price: number;
  /** Shelf unit label, e.g. "lb", "10 lb bag" */
  unit: string;
  /** Normalized comparable unit, e.g. "lb", "100g" */
  stdUnit: string;
  /** Price per stdUnit, for cross-store comparison */
  stdPrice: number;
  /** Whether the order site lists it in stock */
  available: boolean;
}

export interface DealItem {
  id: string;
  name: string;
  category: string;
  emoji: string;
  /** Units the shopper can pick when adding to cart */
  units: string[];
  /** Price per store name; null = not on sale at that store this week */
  prices: Record<string, StorePrice | null>;
  /** Regular (non-sale) prices by store name, from the store's order site.
   *  Only New India Bazar has one today (store2k.com). */
  regular_prices?: Record<string, RegularPrice>;
}

/** One store's flyer date range (ISO dates). A store's sale prices are
 *  stale once the viewer's local date is past `end`. */
export interface SaleWindow {
  start: string;
  end: string;
}

/** One store's sale windows: either a plain window (legacy shape, written
 *  by earlier merges — it is the store's default for every category), or
 *  a default window plus per-category overrides, keyed by catalog category
 *  name. An item uses its category's override when one exists for its
 *  store, else the store default; no window at all means current. */
export type StoreSaleWindows = SaleWindow | {
  /** Default window for categories without their own override. */
  default?: SaleWindow;
  /** Per-category overrides, e.g. "Produce". */
  [category: string]: SaleWindow | undefined;
};

export interface WeekData {
  updated_at: string;
  sale_label: string;
  stores: string[];
  /** Per-store flyer date ranges by store name. A store entry is either a
   *  plain window (its default for every category) or a default window
   *  plus per-category overrides. Absent for older data, and a store with
   *  no window is treated as current (no stale marker). */
  sale_windows?: Record<string, StoreSaleWindows>;
  items: DealItem[];
}

export interface CartItem {
  item: DealItem;
  qty: number;
  selectedUnit: string;
  note: string;
}

export type CartState = Record<string, CartItem>;
