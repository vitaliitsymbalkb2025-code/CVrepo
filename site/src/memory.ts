// Browser-only memory (localStorage): recently viewed products and the orders placed from this browser.
// An order link carries its own secret token, so the token is kept here only to build "my orders".
const get = <T,>(key: string, fallback: T): T => {
  try {
    return JSON.parse(localStorage.getItem(key) ?? "null") ?? fallback;
  } catch {
    return fallback;
  }
};

export const recent = {
  list: (): string[] => get<string[]>("aurora-recent", []).filter((s) => typeof s === "string").slice(0, 8),
  push(sku: string) {
    const next = [sku, ...this.list().filter((s) => s !== sku)].slice(0, 8);
    localStorage.setItem("aurora-recent", JSON.stringify(next));
  },
};

export type SavedOrder = { id: number; token: string; total: number; at: string };
export const savedOrders = {
  list: (): SavedOrder[] =>
    get<SavedOrder[]>("aurora-orders", []).filter((o) => Number.isInteger(o?.id) && typeof o?.token === "string").slice(0, 20),
  push(o: SavedOrder) {
    const next = [o, ...this.list().filter((x) => x.id !== o.id)].slice(0, 20);
    localStorage.setItem("aurora-orders", JSON.stringify(next));
  },
};
