import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type CartLine = { sku: string; qty: number };
type CartCtx = {
  lines: CartLine[];
  count: number;
  add: (sku: string, qty?: number) => void;
  setQty: (sku: string, qty: number) => void;
  remove: (sku: string) => void;
  clear: () => void;
  toast: { sku: string; key: number } | null;
};

const Ctx = createContext<CartCtx | null>(null);
const KEY = "aurora-cart";
const MAX = 50;

function load(): CartLine[] {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(raw)
      ? raw.filter((l) => typeof l?.sku === "string" && Number.isInteger(l?.qty) && l.qty > 0).slice(0, 20)
      : [];
  } catch {
    return [];
  }
}

export function CartProvider({ children }: { children: ReactNode }) {
  const [lines, setLines] = useState<CartLine[]>(load);
  const [toast, setToast] = useState<{ sku: string; key: number } | null>(null);
  useEffect(() => localStorage.setItem(KEY, JSON.stringify(lines)), [lines]);

  const clampQty = (q: number) => Math.min(MAX, Math.max(1, Math.floor(q) || 1));
  const value: CartCtx = {
    lines,
    count: lines.reduce((s, l) => s + l.qty, 0),
    toast,
    add: (sku, qty = 1) => {
      setToast({ sku, key: Date.now() });
      setLines((ls) =>
        ls.some((l) => l.sku === sku)
          ? ls.map((l) => (l.sku === sku ? { ...l, qty: clampQty(l.qty + qty) } : l))
          : [...ls, { sku, qty: clampQty(qty) }],
      );
    },
    setQty: (sku, qty) => setLines((ls) => ls.map((l) => (l.sku === sku ? { ...l, qty: clampQty(qty) } : l))),
    remove: (sku) => setLines((ls) => ls.filter((l) => l.sku !== sku)),
    clear: () => setLines([]),
  };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useCart(): CartCtx {
  const c = useContext(Ctx);
  if (!c) throw new Error("CartProvider is missing");
  return c;
}
