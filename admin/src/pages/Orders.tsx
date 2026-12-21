import { useState } from "react";
import { api, Customer, Order } from "../api";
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
  const [error, setError] = useState("");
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
      <h2>Замовлення</h2>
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
