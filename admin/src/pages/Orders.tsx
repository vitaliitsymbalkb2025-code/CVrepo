import { useState } from "react";
import { api, Customer, Order, Product } from "../api";
import Dialog from "./Dialog";
import { money, useList } from "./hooks";

const NEXT: Record<string, string[]> = {
  new: ["confirmed", "cancelled"],
  confirmed: ["in_production", "cancelled"],
  in_production: ["shipped", "cancelled"],
  shipped: ["delivered"],
  delivered: [],
  cancelled: [],
};
export const STATUS_UA: Record<string, string> = {
  new: "нове", confirmed: "підтверджене", in_production: "у виробництві", shipped: "відвантажене",
  delivered: "доставлене", cancelled: "скасоване", planned: "заплановано", in_progress: "виконується", done: "готово",
};

export default function Orders() {
  const orders = useList<Order[]>("/orders?limit=100");
  const customers = useList<Customer[]>("/customers?limit=200");
  const products = useList<Product[]>("/products?limit=200");
  const [error, setError] = useState("");
  const [creating, setCreating] = useState(false);
  const names = new Map(customers.data?.map((c) => [c.id, c.name]));

  async function move(o: Order, status: string) {
    // changing data: explicit confirmation in the UI too (shipping also writes stock off)
    if (!window.confirm(`Замовлення #${o.id}: змінити статус на «${STATUS_UA[status]}»?`)) return;
    try {
      await api.post(`/orders/${o.id}/status`, { status });
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Помилка");
    }
    orders.reload();
  }

  return (
    <>
      {creating && customers.data && products.data && (
        <Dialog title="Нове замовлення" onClose={() => setCreating(false)}
                fields={[
                  { key: "customer_id", label: "Клієнт", type: "select", options: customers.data.map((c) => ({ value: String(c.id), label: c.name })) },
                  { key: "product_id", label: "Продукт", type: "select", options: products.data.map((p) => ({ value: String(p.id), label: `${p.sku} · ${p.name}` })) },
                  { key: "qty", label: "Кількість", type: "number" },
                ]}
                onSave={async (v) => {
                  await api.post("/orders", { customer_id: Number(v.customer_id), source: "manual", items: [{ product_id: Number(v.product_id), qty: v.qty }] });
                  orders.reload();
                }} />
      )}
      <div className="chat-head"><h2>Замовлення</h2><button onClick={() => setCreating(true)}>+ Нове замовлення</button></div>
      {(error || orders.error) && <p className="error">{error || orders.error}</p>}
      <table>
        <thead><tr><th>№</th><th>Клієнт</th><th>Джерело</th><th>Статус</th><th className="n">Сума</th><th>Дія</th></tr></thead>
        <tbody>
          {orders.data?.map((o) => (
            <tr key={o.id}>
              <td>#{o.id}</td>
              <td>{names.get(o.customer_id) ?? `#${o.customer_id}`}</td>
              <td>{o.source}</td>
              <td><span className={`badge s-${o.status}`}>{STATUS_UA[o.status]}</span></td>
              <td className="n">{money(o.total)}</td>
              <td className="actions">
                {NEXT[o.status]?.map((s) => (
                  <button key={s} className={s === "cancelled" ? "danger" : ""} onClick={() => move(o, s)}>
                    → {STATUS_UA[s]}
                  </button>
                ))}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
