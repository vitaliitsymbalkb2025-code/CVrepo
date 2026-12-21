import { useState } from "react";
import { api, Batch, Product } from "../api";
import Dialog from "./Dialog";
import { num, useList } from "./hooks";
import { STATUS_UA } from "./Orders";

const NEXT: Record<string, string[]> = {
  planned: ["in_progress", "cancelled"],
  in_progress: ["done", "cancelled"],
  done: [],
  cancelled: [],
};

export default function Batches() {
  const batches = useList<Batch[]>("/batches?limit=100");
  const products = useList<Product[]>("/products?limit=200");
  const [error, setError] = useState("");
  const [creating, setCreating] = useState(false);
  const byId = new Map(products.data?.map((p) => [p.id, p]));

  async function move(b: Batch, status: string) {
    const extra = status === "done" ? " Сировину буде списано за рецептурою, готову продукцію додано на склад." : "";
    if (!window.confirm(`Партія #${b.id}: статус → «${STATUS_UA[status]}»?${extra}`)) return;
    try {
      await api.post(`/batches/${b.id}/status`, { status });
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Помилка");
    }
    batches.reload();
  }

  return (
    <>
      {creating && products.data && (
        <Dialog title="Нова партія" onClose={() => setCreating(false)}
                fields={[
                  { key: "product_id", label: "Продукт", type: "select", options: products.data.map((p) => ({ value: String(p.id), label: `${p.sku} · ${p.name}` })) },
                  { key: "qty", label: "Кількість", type: "number" },
                  { key: "planned_date", label: "Планова дата (необов'язково)", type: "date" },
                ]}
                onSave={async (v) => {
                  await api.post("/batches", { product_id: Number(v.product_id), qty: v.qty, planned_date: v.planned_date || null });
                  batches.reload();
                }} />
      )}
      <div className="chat-head"><h2>Партії виробництва</h2><button onClick={() => setCreating(true)}>+ Нова партія</button></div>
      {(error || batches.error) && <p className="error">{error || batches.error}</p>}
      <table>
        <thead><tr><th>№</th><th>Продукт</th><th className="n">К-сть</th><th>Дата</th><th>Статус</th><th>Дія</th></tr></thead>
        <tbody>
          {batches.data?.map((b) => {
            const p = byId.get(b.product_id);
            return (
              <tr key={b.id}>
                <td>#{b.id}</td>
                <td>{p ? `${p.sku} · ${p.name}` : `#${b.product_id}`}</td>
                <td className="n">{num(b.qty)} {p?.unit}</td>
                <td>{b.planned_date ?? "—"}</td>
                <td><span className={`badge s-${b.status}`}>{STATUS_UA[b.status]}</span></td>
                <td className="actions">
                  {NEXT[b.status]?.map((s) => (
                    <button key={s} className={s === "cancelled" ? "danger" : ""} onClick={() => move(b, s)}>
                      → {STATUS_UA[s]}
                    </button>
                  ))}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </>
  );
}
