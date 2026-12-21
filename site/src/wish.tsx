import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

type Wish = { skus: string[]; has: (sku: string) => boolean; toggle: (sku: string) => void };
const Ctx = createContext<Wish | null>(null);
const KEY = "aurora-wishlist";

export function WishProvider({ children }: { children: ReactNode }) {
  const [skus, setSkus] = useState<string[]>(() => {
    try {
      const raw = JSON.parse(localStorage.getItem(KEY) ?? "[]");
      return Array.isArray(raw) ? raw.filter((s) => typeof s === "string").slice(0, 50) : [];
    } catch {
      return [];
    }
  });
  useEffect(() => { localStorage.setItem(KEY, JSON.stringify(skus)); }, [skus]);
  const value: Wish = {
    skus,
    has: (sku) => skus.includes(sku),
    toggle: (sku) => setSkus((l) => (l.includes(sku) ? l.filter((s) => s !== sku) : [...l, sku])),
  };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useWish(): Wish {
  const c = useContext(Ctx);
  if (!c) throw new Error("WishProvider is missing");
  return c;
}
