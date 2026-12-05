import React from 'react';
import { Minus, Plus, MessageSquareWarning, BadgeCheck } from 'lucide-react';
import { DealItem, CartItem, StoreSaleWindows } from '../types';
import { isBestPrice, isSaleStale, saleEndLabel, fmt, equivLabel, regularPrice } from '../priceUtils';

interface ItemCardProps {
  item: DealItem;
  stores: string[];
  /** When set, show only this store's deal instead of the side-by-side comparison. */
  store?: string;
  /** Per-store flyer date ranges (with per-category overrides); a store
   *  whose window for this item's category has ended shows its sale
   *  prices greyed with a "Sale ended …" label. */
  saleWindows?: Record<string, StoreSaleWindows>;
  cartItem?: CartItem;
  onUpdate: (id: string, updates: Partial<CartItem> & { item: DealItem }) => void;
}

const ItemCard: React.FC<ItemCardProps> = ({ item, stores, store, saleWindows, cartItem, onUpdate }) => {
  const quantity = cartItem?.qty || 0;
  const isSelected = quantity > 0;

  const handleIncrement = (e: React.MouseEvent) => {
    e.stopPropagation();
    const newQty = quantity + 1;
    onUpdate(item.id, {
      item,
      qty: newQty,
      selectedUnit: cartItem?.selectedUnit || item.units[0],
      note: cartItem?.note || ''
    });
  };

  const handleDecrement = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (quantity === 0) return;
    onUpdate(item.id, {
      item,
      qty: quantity - 1,
      selectedUnit: cartItem?.selectedUnit || item.units[0],
      note: cartItem?.note || ''
    });
  };

  const handleUnitChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    onUpdate(item.id, {
      item,
      qty: quantity || 1,
      selectedUnit: e.target.value,
      note: cartItem?.note || ''
    });
  };

  const handleNoteChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    onUpdate(item.id, {
      item,
      qty: quantity || 1,
      selectedUnit: cartItem?.selectedUnit || item.units[0],
      note: e.target.value
    });
  };

  const handleCardClick = () => {
    if (quantity === 0) {
      onUpdate(item.id, { item, qty: 1, selectedUnit: item.units[0], note: '' });
    }
  };

  return (
    <div
      onClick={handleCardClick}
      className={`
        relative flex flex-col p-4 rounded-xl border transition-all duration-200 cursor-pointer
        ${isSelected
          ? 'border-emerald-500 bg-emerald-50/50 shadow-md ring-1 ring-emerald-500/20'
          : 'border-gray-200 bg-white hover:border-emerald-200 hover:shadow-sm'
        }
      `}
    >
      {/* Header: Emoji & Name */}
      <div className="flex items-center gap-3 mb-2.5">
        <span className="text-3xl filter drop-shadow-sm">{item.emoji}</span>
        <h3 className={`font-bold text-gray-800 leading-tight ${isSelected ? 'text-emerald-900' : ''}`}>
          {item.name}
        </h3>
      </div>

      {/* Price: single store deal, or side-by-side comparison */}
      {store ? (
        (() => {
          const sp = item.prices[store];
          // No sale price: fall back to the regular shelf price (New India
          // Bazar only). Regular prices never win the Best badge.
          const rp = !sp ? regularPrice(item, store) : null;
          const shown = sp ?? rp;
          if (!shown) return null;
          const best = !!sp && isBestPrice(item, stores, store);
          // Stale sale prices stay visible but greyed, with an end-date label.
          // Regular prices are unaffected (they only exist when freshly fetched).
          // The window is per-category: an item uses its category's override
          // when one exists for the store, else the store default.
          const stale = !!sp && isSaleStale(saleWindows, store, item.category);
          const equiv = equivLabel(shown);
          return (
            <div className="mb-3 rounded-lg bg-gray-50 border border-gray-100 px-3 py-2.5">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <span className="text-xs text-gray-500 font-medium">
                    {store}{rp && <span className="text-gray-400"> · Regular price</span>}
                  </span>
                  <div className={`text-lg font-bold leading-tight ${rp || stale ? 'text-gray-400' : best ? 'text-emerald-700' : 'text-gray-800'}`}>
                    {rp && <span className="text-sm font-medium text-gray-400 mr-1">Regular</span>}
                    ${fmt(shown.price)}<span className="font-medium text-gray-400 text-sm">/{shown.unit}</span>
                  </div>
                  {equiv && (
                    <span className="block text-[11px] text-gray-400 font-medium">{equiv}</span>
                  )}
                  {sp?.deal && (
                    <span className="block text-[11px] text-amber-600 font-semibold">{sp.deal}</span>
                  )}
                  {stale && (
                    <span className="block text-[11px] text-gray-400 font-medium">Sale ended {saleEndLabel(saleWindows, store, item.category)}</span>
                  )}
                </div>
                {best && (
                  <span className="shrink-0 inline-flex items-center gap-0.5 text-[10px] font-bold uppercase tracking-wide bg-emerald-100 text-emerald-700 rounded-full px-1.5 py-0.5 mt-0.5">
                    <BadgeCheck size={11} /> Best
                  </span>
                )}
              </div>
              <span className="mt-1.5 inline-block text-[10px] font-semibold uppercase tracking-wide text-gray-400">
                {item.category}
              </span>
            </div>
          );
        })()
      ) : (
      <div className="mb-3 rounded-lg bg-gray-50 border border-gray-100 divide-y divide-gray-100">
        {stores.map(storeName => {
          const sp = item.prices[storeName];
          const rp = !sp ? regularPrice(item, storeName) : null;
          const best = !!sp && isBestPrice(item, stores, storeName);
          // Stale sale prices stay visible but greyed, with an end-date label.
          const stale = !!sp && isSaleStale(saleWindows, storeName, item.category);
          const equiv = sp ? equivLabel(sp) : rp ? equivLabel(rp) : null;
          return (
            <div key={storeName} className="flex items-center justify-between px-2.5 py-1.5 gap-2">
              <span className="text-xs text-gray-500 font-medium truncate">{storeName}</span>
              {sp ? (
                <span className="text-right whitespace-nowrap">
                  <span className={`text-sm font-bold ${stale ? 'text-gray-400' : best ? 'text-emerald-700' : 'text-gray-700'}`}>
                    ${fmt(sp.price)}<span className="font-medium text-gray-400">/{sp.unit}</span>
                  </span>
                  {equiv && (
                    <span className="block text-[11px] text-gray-400 font-medium">{equiv}</span>
                  )}
                  {sp.deal && (
                    <span className="block text-[11px] text-amber-600 font-semibold">{sp.deal}</span>
                  )}
                  {stale && (
                    <span className="block text-[11px] text-gray-400 font-medium">Sale ended {saleEndLabel(saleWindows, storeName, item.category)}</span>
                  )}
                  {best && (
                    <span className="mt-0.5 inline-flex items-center gap-0.5 text-[10px] font-bold uppercase tracking-wide bg-emerald-100 text-emerald-700 rounded-full px-1.5 py-0.5">
                      <BadgeCheck size={11} /> Best
                    </span>
                  )}
                </span>
              ) : rp ? (
                <span className="text-right whitespace-nowrap">
                  <span className="text-sm font-medium text-gray-400">
                    Regular ${fmt(rp.price)}<span className="text-gray-300">/{rp.unit}</span>
                  </span>
                  {equiv && (
                    <span className="block text-[11px] text-gray-300 font-medium">{equiv}</span>
                  )}
                </span>
              ) : (
                <span className="text-xs text-gray-300 font-medium">—</span>
              )}
            </div>
          );
        })}
      </div>
      )}

      {/* Controls */}
      <div className="mt-auto space-y-3">
        <div className="flex items-center gap-2">
          <div className="flex items-center bg-gray-100 rounded-lg p-1">
            <button
              onClick={handleDecrement}
              className={`p-1.5 rounded-md transition-colors ${quantity > 0 ? 'bg-white shadow-sm text-emerald-600 hover:text-emerald-700' : 'text-gray-400'}`}
              disabled={quantity === 0}
            >
              <Minus size={16} strokeWidth={3} />
            </button>
            <span className={`w-8 text-center font-bold ${quantity > 0 ? 'text-emerald-700' : 'text-gray-400'}`}>
              {quantity}
            </span>
            <button
              onClick={handleIncrement}
              className="p-1.5 rounded-md bg-white shadow-sm text-emerald-600 hover:text-emerald-700 transition-colors"
            >
              <Plus size={16} strokeWidth={3} />
            </button>
          </div>

          <div className="flex-1" onClick={(e) => e.stopPropagation()}>
            <select
              value={cartItem?.selectedUnit || item.units[0]}
              onChange={handleUnitChange}
              className={`w-full p-1.5 text-sm bg-gray-100 border-transparent rounded-lg focus:border-emerald-500 focus:ring-emerald-500 ${quantity > 0 ? 'font-medium text-gray-900' : 'text-gray-500'}`}
            >
              {item.units.map(u => (
                <option key={u} value={u}>{u}</option>
              ))}
            </select>
          </div>
        </div>

        {isSelected && (
          <div className="relative animate-in fade-in slide-in-from-top-1 duration-200" onClick={(e) => e.stopPropagation()}>
            <div className="absolute inset-y-0 left-0 pl-2.5 flex items-center pointer-events-none">
              <MessageSquareWarning size={14} className="text-amber-500" />
            </div>
            <input
              type="text"
              placeholder="Instructions (e.g. not too soft)"
              value={cartItem?.note || ''}
              onChange={handleNoteChange}
              className="w-full pl-8 pr-3 py-1.5 text-xs border border-amber-200 rounded-lg bg-amber-50 focus:ring-1 focus:ring-amber-400 focus:border-amber-400 text-gray-700 placeholder-amber-400/70"
            />
          </div>
        )}
      </div>
    </div>
  );
};

export default React.memo(ItemCard);
