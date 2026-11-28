import React, { useState, useMemo } from 'react';
import { X, MessageSquareWarning, Copy, BadgeCheck } from 'lucide-react';
import { CartState } from '../types';
import { bestEffectivePrice, effectivePrice, lineTotal, fmt } from '../priceUtils';

interface ReviewModalProps {
  isOpen: boolean;
  onClose: () => void;
  cart: CartState;
  stores: string[];
}

const ReviewModal: React.FC<ReviewModalProps> = ({ isOpen, onClose, cart, stores }) => {
  const [isCopied, setIsCopied] = useState(false);

  const items = useMemo(
    () => Object.values(cart).filter(i => i.qty > 0),
    [cart]
  );

  // Per-store estimated totals (only where cart unit matches the priced
  // unit). A store's regular shelf price fills in where it has no sale price.
  const storeTotals = useMemo(() => {
    const totals: Record<string, number> = {};
    for (const s of stores) totals[s] = 0;
    for (const ci of items) {
      for (const s of stores) {
        const t = lineTotal(ci.qty, ci.selectedUnit, effectivePrice(ci.item, s));
        if (t != null) totals[s] += t;
      }
    }
    return totals;
  }, [items, stores]);

  const cheapestTotal = useMemo(() => {
    let sum = 0;
    for (const ci of items) {
      const best = bestEffectivePrice(ci.item, stores);
      const t = best ? lineTotal(ci.qty, ci.selectedUnit, best.price) : null;
      if (t != null) sum += t;
    }
    return sum;
  }, [items, stores]);

  const bestStore = useMemo(() => {
    let best: string | null = null;
    for (const s of stores) {
      if (best === null || storeTotals[s] < storeTotals[best]) best = s;
    }
    return best;
  }, [storeTotals, stores]);

  if (!isOpen) return null;

  const generateListText = () => {
    return items.map(ci => {
      const best = bestEffectivePrice(ci.item, stores);
      let line = `[ ] ${ci.qty} ${ci.selectedUnit} ${ci.item.name}`;
      if (best) line += best.isRegular
        ? ` (regular: ${best.store} $${fmt(best.price.price)}/${best.price.unit})`
        : ` (best: ${best.store} $${fmt(best.price.price)}/${best.price.unit})`;
      if (ci.note && ci.note.trim().length > 0) line += ` - Note: ${ci.note}`;
      return line;
    }).join('\n');
  };

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(generateListText());
      setIsCopied(true);
      setTimeout(() => setIsCopied(false), 2000);
    } catch (err) {
      console.error('Failed to copy', err);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div
        className="absolute inset-0 bg-black/60 backdrop-blur-sm transition-opacity"
        onClick={onClose}
      />

      <div className="relative w-full max-w-md bg-white rounded-t-2xl sm:rounded-2xl shadow-xl flex flex-col max-h-[90vh] animate-in slide-in-from-bottom-5 duration-300">
        <div className="flex items-center justify-between p-4 border-b border-gray-100">
          <div>
            <h2 className="text-xl font-bold text-gray-800">Review Cart</h2>
            <p className="text-sm text-gray-500">{items.length} item{items.length !== 1 ? 's' : ''} selected</p>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-gray-400 hover:text-gray-600 rounded-full hover:bg-gray-100 transition-colors"
          >
            <X size={24} />
          </button>
        </div>

        <div className="overflow-y-auto p-4 space-y-3 flex-1">
          {items.length === 0 ? (
            <div className="text-center py-12 text-gray-400">
              <p>Your cart is empty.</p>
              <button onClick={onClose} className="mt-2 text-emerald-600 font-medium hover:underline">
                Browse deals
              </button>
            </div>
          ) : (
            items.map(ci => {
              const best = bestEffectivePrice(ci.item, stores);
              const est = best ? lineTotal(ci.qty, ci.selectedUnit, best.price) : null;
              return (
                <div key={ci.item.id} className="flex items-start gap-3 p-3 rounded-xl bg-gray-50 border border-gray-100">
                  <span className="text-2xl">{ci.item.emoji}</span>
                  <div className="flex-1 min-w-0">
                    <p className="font-semibold text-gray-800 text-sm leading-tight">{ci.item.name}</p>
                    <p className="text-xs text-gray-500 mt-0.5">
                      {ci.qty} {ci.selectedUnit}
                      {best && (
                        <> · <span className="text-emerald-700 font-medium">{best.store}</span> ${fmt(best.price.price)}/{best.price.unit}{best.isRegular && <span className="text-gray-400"> (Regular)</span>}</>
                      )}
                    </p>
                    {ci.note && (
                      <p className="text-xs text-amber-700 mt-1 flex items-center gap-1">
                        <MessageSquareWarning size={12} /> {ci.note}
                      </p>
                    )}
                  </div>
                  <span className="text-sm font-bold text-gray-800 whitespace-nowrap">
                    {est != null ? `$${fmt(est)}` : '—'}
                  </span>
                </div>
              );
            })
          )}
        </div>

        {items.length > 0 && (
          <div className="p-4 border-t border-gray-100 bg-gray-50/60 rounded-b-2xl space-y-3">
            {/* Per-store totals */}
            <div className="space-y-1.5">
              {stores.map(s => (
                <div key={s} className="flex items-center justify-between text-sm">
                  <span className={`flex items-center gap-1.5 ${s === bestStore ? 'font-bold text-emerald-700' : 'text-gray-600'}`}>
                    {s}
                    {s === bestStore && <BadgeCheck size={14} className="text-emerald-600" />}
                  </span>
                  <span className={`font-bold ${s === bestStore ? 'text-emerald-700' : 'text-gray-700'}`}>
                    ${fmt(storeTotals[s])}
                  </span>
                </div>
              ))}
            </div>
            <div className="flex items-center justify-between pt-2 border-t border-gray-200">
              <span className="text-sm font-bold text-gray-800">Cheapest mix</span>
              <span className="text-lg font-bold text-emerald-700">${fmt(cheapestTotal)}</span>
            </div>
            <p className="text-[11px] text-gray-400 leading-snug">
              Estimates only count items where your cart unit matches the priced unit. Prices are this week's flyer prices; where New India Bazar has no sale price, its regular shelf price (from its order site) is used instead.
            </p>
            <button
              onClick={handleCopy}
              className="w-full flex items-center justify-center gap-2 bg-gray-800 hover:bg-gray-900 text-white font-semibold py-2.5 px-4 rounded-xl transition-colors text-sm"
            >
              <Copy size={16} />
              {isCopied ? 'Copied!' : 'Copy shopping list'}
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

export default ReviewModal;
