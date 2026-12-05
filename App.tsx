import React, { useState, useMemo, useEffect, useRef } from 'react';
import { ShoppingCart, Search, Tag } from 'lucide-react';
import { CartState, CartItem, DealItem, WeekData } from './types';
import { regularPrice } from './priceUtils';
import CategoryTabs from './components/CategoryTabs';
import ItemCard from './components/ItemCard';
import StoreDealRow from './components/StoreDealRow';
import ReviewModal from './components/ReviewModal';

const STORAGE_KEY_CART = 'figd_cart_v1';

const ALL_STORES = 'All stores';

const App: React.FC = () => {
  const [data, setData] = useState<WeekData | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<string>('All');
  const [selectedStore, setSelectedStore] = useState<string>(ALL_STORES);
  const [saleOnly, setSaleOnly] = useState(true);
  const [cart, setCart] = useState<CartState>({});
  const [isModalOpen, setIsModalOpen] = useState(false);
  // Set once the saved cart has been loaded, so the persist effect below
  // doesn't clobber the saved cart with the initial empty state on mount.
  const cartLoadedRef = useRef(false);

  // Load weekly deal data
  useEffect(() => {
    fetch('data.json')
      .then(r => {
        if (!r.ok) throw new Error('no data');
        return r.json();
      })
      .then((d: WeekData) => setData(d))
      .catch(() => setLoadError(true));
  }, []);

  // Load saved cart, re-link items to the fresh catalog by id
  useEffect(() => {
    if (!data) return;
    try {
      const saved = localStorage.getItem(STORAGE_KEY_CART);
      if (saved) {
        const parsed = JSON.parse(saved) as CartState;
        const byId = new Map(data.items.map(i => [i.id, i]));
        const relinked: CartState = {};
        for (const [id, entry] of Object.entries(parsed)) {
          const fresh = byId.get(id);
          if (fresh && entry.qty > 0) {
            relinked[id] = { item: fresh, qty: entry.qty, selectedUnit: entry.selectedUnit, note: entry.note || '' };
          }
        }
        setCart(relinked);
      }
    } catch (e) {
      console.error('Failed to load cart', e);
    } finally {
      cartLoadedRef.current = true;
    }
  }, [data]);

  // Persist cart — skipped until the saved cart has been loaded so the
  // initial empty state doesn't wipe the stored cart on page load.
  useEffect(() => {
    if (!cartLoadedRef.current) return;
    try {
      localStorage.setItem(STORAGE_KEY_CART, JSON.stringify(cart));
    } catch (e) {
      console.error('Failed to save cart', e);
    }
  }, [cart]);

  const catalog = data?.items ?? [];
  const stores = data?.stores ?? [];

  const categories = useMemo(() => {
    const distinct = Array.from(new Set(catalog.map(i => i.category)));
    return ['All', ...distinct];
  }, [catalog]);

  const isOnSale = (item: DealItem) =>
    stores.some(s => item.prices[s] != null);

  const activeItems = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return catalog.filter(item => {
      // "On sale only" applies to the comparison view. A store view lists
      // everything priced at that store — sale prices plus, at New India
      // Bazar, regular shelf prices — so the toggle is ignored there.
      if (saleOnly && selectedStore === ALL_STORES && !isOnSale(item)) return false;
      // Single-store view: items priced at that store this week — a sale
      // price, or (New India Bazar only) a regular shelf price.
      if (selectedStore !== ALL_STORES && !item.prices[selectedStore] && !regularPrice(item, selectedStore)) return false;
      if (selectedCategory !== 'All' && item.category !== selectedCategory) return false;
      if (q && !item.name.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [catalog, saleOnly, selectedCategory, selectedStore, searchQuery, stores]);

  const onSaleCount = useMemo(() => catalog.filter(isOnSale).length, [catalog, stores]);

  const isStoreView = selectedStore !== ALL_STORES;

  // True when the selected store view mixes regular-only items in with the
  // deals (New India Bazar today), so the group count says "items" not "deals".
  const storeHasRegulars = isStoreView && catalog.some(i => regularPrice(i, selectedStore) != null);

  // Single-store view: active deals grouped by category (catalog order),
  // items sorted by name within each group. The category filter and search
  // already narrow activeItems, so a selected category yields one group.
  const groupedStoreItems = useMemo(() => {
    if (!isStoreView) return [];
    const groups: { category: string; items: DealItem[] }[] = [];
    for (const cat of categories) {
      if (cat === 'All') continue;
      const items = activeItems
        .filter(i => i.category === cat)
        .sort((a, b) => a.name.localeCompare(b.name));
      if (items.length > 0) groups.push({ category: cat, items });
    }
    return groups;
  }, [isStoreView, categories, activeItems]);

  const updateCart = (id: string, updates: Partial<CartItem> & { item: DealItem }) => {
    setCart(prev => {
      const next = { ...prev };
      if (updates.qty !== undefined && updates.qty <= 0) {
        delete next[id];
      } else {
        next[id] = {
          item: updates.item,
          qty: updates.qty ?? prev[id]?.qty ?? 1,
          selectedUnit: updates.selectedUnit ?? prev[id]?.selectedUnit ?? updates.item.units[0],
          note: updates.note ?? prev[id]?.note ?? '',
        };
      }
      return next;
    });
  };

  const cartCount = Object.values(cart).reduce((n, c) => n + (c.qty > 0 ? 1 : 0), 0);

  if (loadError) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50 p-6">
        <p className="text-gray-500 text-center">Couldn't load this week's deals.<br />Please try again later.</p>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="animate-pulse text-gray-400 font-medium">Loading this week's deals…</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 pb-28">
      {/* Header */}
      <div className="bg-emerald-700 text-white px-4 pt-6 pb-5 shadow-md">
        <h1 className="text-2xl font-bold tracking-tight">Fremont Indian Grocery Deals</h1>
        <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-emerald-100 text-sm">
          <span className="inline-flex items-center gap-1.5">
            <Tag size={14} />
            <span className="font-medium">Sale week: {data.sale_label}</span>
          </span>
          <span className="text-emerald-200/80">•</span>
          <span>{onSaleCount} items on sale across {stores.length} stores</span>
        </div>

        {/* Search */}
        <div className="relative mt-4">
          <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
            <Search size={18} className="text-emerald-300" />
          </div>
          <input
            type="text"
            placeholder="Search items (e.g. tomato, atta)…"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-white/95 text-gray-800 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-emerald-300 shadow-sm"
          />
        </div>
      </div>

      {/* Store selector */}
      <div className="bg-white border-b border-gray-100">
        <div className="flex overflow-x-auto py-3 px-4 gap-2 no-scrollbar">
          {[ALL_STORES, ...stores].map((s) => (
            <button
              key={s}
              onClick={() => setSelectedStore(s)}
              className={`
                whitespace-nowrap px-4 py-2 rounded-full text-sm font-medium transition-all duration-200
                ${
                  selectedStore === s
                    ? 'bg-emerald-600 text-white shadow-md transform scale-105'
                    : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                }
              `}
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      <CategoryTabs
        categories={categories}
        selectedCategory={selectedCategory}
        onSelectCategory={setSelectedCategory}
      />

      {/* Sale-only toggle — comparison view only. A store view lists
          everything priced at that store (sale prices plus, at New India
          Bazar, regular shelf prices), so the toggle would be a no-op there. */}
      <div className="px-4 pt-3 flex items-center justify-between">
        <p className="text-sm text-gray-500">
          {activeItems.length} item{activeItems.length !== 1 ? 's' : ''}
        </p>
        {!isStoreView && (
          <label className="flex items-center gap-2 text-sm font-medium text-gray-600 cursor-pointer select-none">
            <span>On sale only</span>
            <button
              role="switch"
              aria-checked={saleOnly}
              onClick={() => setSaleOnly(v => !v)}
              className={`w-11 h-6 rounded-full p-1 transition-colors ${saleOnly ? 'bg-emerald-600' : 'bg-gray-300'}`}
            >
              <span
                className={`block w-4 h-4 bg-white rounded-full shadow transition-transform ${saleOnly ? 'translate-x-5' : 'translate-x-0'}`}
              />
            </button>
          </label>
        )}
      </div>

      {/* Grid: compact category-grouped rows in a store view,
          comparison cards in the All stores view */}
      {isStoreView ? (
        <div className="px-4 pt-3 max-w-5xl mx-auto space-y-5">
          {groupedStoreItems.map(group => (
            <section key={group.category}>
              <h2 className="flex items-baseline gap-2 px-1 pb-1.5 text-sm font-bold text-gray-700">
                {group.category}
                <span className="text-xs font-medium text-gray-400">
                  {group.items.length} {storeHasRegulars ? 'item' : 'deal'}{group.items.length !== 1 ? 's' : ''}
                </span>
              </h2>
              <div className="bg-white rounded-xl border border-gray-200 overflow-hidden divide-y divide-gray-100">
                {group.items.map(item => (
                  <StoreDealRow
                    key={item.id}
                    item={item}
                    store={selectedStore}
                    stores={stores}
                    saleWindows={data.sale_windows}
                    cartItem={cart[item.id]}
                    onUpdate={updateCart}
                  />
                ))}
              </div>
            </section>
          ))}
        </div>
      ) : (
        <div className="px-4 pt-3 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 max-w-5xl mx-auto">
          {activeItems.map(item => (
            <ItemCard
              key={item.id}
              item={item}
              stores={stores}
              store={selectedStore === ALL_STORES ? undefined : selectedStore}
              saleWindows={data.sale_windows}
              cartItem={cart[item.id]}
              onUpdate={updateCart}
            />
          ))}
        </div>
      )}

      {activeItems.length === 0 && (
        <div className="text-center py-16 text-gray-400 px-6">
          <p className="font-medium">No items match.</p>
          <p className="text-sm mt-1">
            {selectedStore === ALL_STORES
              ? 'Try a different search, category, or turn off "On sale only".'
              : `No deals at ${selectedStore} match. Try a different search or category.`}
          </p>
        </div>
      )}

      {/* Cart button */}
      <div className="fixed bottom-0 inset-x-0 p-4 bg-gradient-to-t from-white via-white to-transparent pointer-events-none">
        <button
          onClick={() => setIsModalOpen(true)}
          className="pointer-events-auto w-full max-w-md mx-auto flex items-center justify-center gap-2 bg-emerald-600 hover:bg-emerald-700 text-white font-bold py-3.5 px-6 rounded-2xl shadow-lg shadow-emerald-600/30 transition-all active:scale-[0.98]"
        >
          <ShoppingCart size={20} />
          Review Cart {cartCount > 0 && <span className="bg-white text-emerald-700 text-sm font-bold rounded-full px-2.5 py-0.5">{cartCount}</span>}
        </button>
      </div>

      <ReviewModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        cart={cart}
        stores={stores}
      />
    </div>
  );
};

export default App;
