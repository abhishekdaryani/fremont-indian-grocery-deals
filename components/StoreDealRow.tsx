import React from 'react';
import { Minus, Plus, BadgeCheck } from 'lucide-react';
import { DealItem, CartItem } from '../types';
import { isBestPrice, fmt, equivLabel, regularPrice } from '../priceUtils';

interface StoreDealRowProps {
  item: DealItem;
  store: string;
  stores: string[];
  cartItem?: CartItem;
  onUpdate: (id: string, updates: Partial<CartItem> & { item: DealItem }) => void;
}

/**
 * Compact one-line deal row for the single-store view: emoji + name,
 * this store's price/unit (with deal text and per-unit equivalent), Best
 * badge, and a small add button that becomes a qty stepper once in cart.
 * When the store has no sale price for the item, the regular shelf price
 * (New India Bazar only) is shown in grey as "Regular $X/unit" instead —
 * it never wins the Best badge. One row per deduped product; rows are
 * grouped by category in App.
 */
const StoreDealRow: React.FC<StoreDealRowProps> = ({ item, store, stores, cartItem, onUpdate }) => {
  const quantity = cartItem?.qty || 0;
  const sp = item.prices[store];
  // No sale price: fall back to the regular shelf price (New India Bazar
  // only). Regular prices never win the Best badge.
  const rp = !sp ? regularPrice(item, store) : null;
  const shown = sp ?? rp;
  if (!shown) return null;
  const best = !!sp && isBestPrice(item, stores, store);
  const equiv = equivLabel(shown);

  const handleIncrement = (e: React.MouseEvent) => {
    e.stopPropagation();
    onUpdate(item.id, {
      item,
      qty: quantity + 1,
      // default to the unit actually displayed in this row, so the cart
      // line prices at this store (sale unit, or regular unit)
      selectedUnit: cartItem?.selectedUnit || shown.unit,
      note: cartItem?.note || ''
    });
  };

  const handleDecrement = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (quantity === 0) return;
    onUpdate(item.id, {
      item,
      qty: quantity - 1,
      selectedUnit: cartItem?.selectedUnit || shown.unit,
      note: cartItem?.note || ''
    });
  };

  return (
    <div
      className={`flex items-center gap-2.5 px-3 py-2 ${quantity > 0 ? 'bg-emerald-50/70' : 'bg-white'}`}
    >
      <span className="text-xl shrink-0 leading-none">{item.emoji}</span>

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-1.5">
          <span className={`text-sm font-medium truncate ${quantity > 0 ? 'text-emerald-900' : 'text-gray-800'}`}>
            {item.name}
          </span>
          {best && (
            <span className="shrink-0 inline-flex items-center gap-0.5 text-[10px] font-bold uppercase tracking-wide bg-emerald-100 text-emerald-700 rounded-full px-1.5 py-0.5">
              <BadgeCheck size={11} /> Best
            </span>
          )}
        </div>
        {sp?.deal && (
          <span className="block text-[11px] text-amber-600 font-semibold truncate">{sp.deal}</span>
        )}
        {equiv && (
          <span className="block text-[11px] text-gray-400 font-medium">{equiv}</span>
        )}
      </div>

      <div className="text-right shrink-0">
        <div className={`text-sm font-bold whitespace-nowrap ${rp ? 'text-gray-400' : best ? 'text-emerald-700' : 'text-gray-800'}`}>
          {rp && <span className="font-medium text-gray-400">Regular </span>}
          ${fmt(shown.price)}<span className="font-medium text-gray-400">/{shown.unit}</span>
        </div>
      </div>

      {quantity === 0 ? (
        <button
          onClick={handleIncrement}
          aria-label={`Add ${item.name} to cart`}
          className="shrink-0 w-7 h-7 flex items-center justify-center rounded-full bg-emerald-600 text-white shadow-sm hover:bg-emerald-700 active:scale-95 transition"
        >
          <Plus size={16} strokeWidth={3} />
        </button>
      ) : (
        <div className="shrink-0 flex items-center bg-emerald-100 rounded-full p-0.5">
          <button
            onClick={handleDecrement}
            aria-label="Remove one"
            className="w-6 h-6 flex items-center justify-center rounded-full bg-white shadow-sm text-emerald-600 hover:text-emerald-700 transition-colors"
          >
            <Minus size={13} strokeWidth={3} />
          </button>
          <span className="w-6 text-center text-sm font-bold text-emerald-700">{quantity}</span>
          <button
            onClick={handleIncrement}
            aria-label="Add one more"
            className="w-6 h-6 flex items-center justify-center rounded-full bg-white shadow-sm text-emerald-600 hover:text-emerald-700 transition-colors"
          >
            <Plus size={13} strokeWidth={3} />
          </button>
        </div>
      )}
    </div>
  );
};

export default React.memo(StoreDealRow);
