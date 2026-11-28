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

export interface DealItem {
  id: string;
  name: string;
  category: string;
  emoji: string;
  /** Units the shopper can pick when adding to cart */
  units: string[];
  /** Price per store name; null = not on sale at that store this week */
  prices: Record<string, StorePrice | null>;
}

export interface WeekData {
  updated_at: string;
  sale_label: string;
  stores: string[];
  items: DealItem[];
}

export interface CartItem {
  item: DealItem;
  qty: number;
  selectedUnit: string;
  note: string;
}

export type CartState = Record<string, CartItem>;
