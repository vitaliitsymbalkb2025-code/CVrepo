import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { fetchAll, type Batch, type Customer, type Order, type Product, type RawMaterial } from "./api";

/** All lists the panel needs, loaded once and shared by every page (the data set of a small workshop is small). */
interface Data {
  orders: Order[]; customers: Customer[]; products: Product[]; raw: RawMaterial[]; batches: Batch[];
  customerById: Map<number, Customer>; productById: Map<number, Product>;
  loading: boolean; error: string; reload: () => void;
}
const Ctx = createContext<Data | null>(null);

export function DataProvider({ children }: { children: ReactNode }) {
  const [s, setS] = useState({ orders: [] as Order[], customers: [] as Customer[], products: [] as Product[], raw: [] as RawMaterial[], batches: [] as Batch[] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const reload = useCallback(() => {
    Promise.all([
      fetchAll<Order>("/orders"), fetchAll<Customer>("/customers"), fetchAll<Product>("/products"),
      fetchAll<RawMaterial>("/raw-materials"), fetchAll<Batch>("/batches"),
    ])
      .then(([orders, customers, products, raw, batches]) => { setS({ orders, customers, products, raw, batches }); setError(""); })
      .catch((e) => setError(e instanceof Error ? e.message : "Помилка"))
      .finally(() => setLoading(false));
  }, []);
  useEffect(() => { reload(); }, [reload]);

  const value = useMemo<Data>(() => ({
    ...s, loading, error, reload,
    customerById: new Map(s.customers.map((c) => [c.id, c])),
    productById: new Map(s.products.map((p) => [p.id, p])),
  }), [s, loading, error, reload]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useData(): Data {
  const c = useContext(Ctx);
  if (!c) throw new Error("DataProvider is missing");
  return c;
}
