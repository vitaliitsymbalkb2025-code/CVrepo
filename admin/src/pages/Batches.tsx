import { useState } from "react";
import { api, type Batch } from "../api";
import { useData } from "../store";
import { Badge, ConfirmButton, DataTable, PageHead, STATUS_UA, dateFmt, type Col } from "../ui";
import Dialog from "./Dialog";
import { num } from "./hooks";

const NEXT: Record<string, string[]> = {
  planned: ["in_progress", "cancelled"], in_progress: ["done", "cancelled"], done: [], cancelled: [],
};
const ORDER = ["planned", "in_progress", "done", "cancelled"];

export default function Batches() {
  const { batches, products, productById, reload, error } = useData();
  const [status, setStatus] = useState("");
  const [err, setErr] = useState("");
  const [creating, setCreating] = useState(false);

  async function move(b: Batch, s: string) {
    try {
      await api.post(`/batches/${b.id}/status`, { status: s });
      setErr("");
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Помилка");
    }
    reload();
  }

  const cols: Col<Batch>[] = [
    { key: "id", head: "№", cell: (b) => <b>#{b.id}</b>, sort: (b) => b.id, width: "70px" },
    { key: "p", head: "Продукт", cell: (b) => { const p = productById.get(b.product_id); return p ? <>{p.name}<small className="muted">{p.sku}</small></> : `#${b.product_id}`; }, sort: (b) => productById.get(b.product_id)?.name ?? "" },
    { key: "q", head: "К-сть", cell: (b) => `${num(b.qty)} ${productById.get(b.product_id)?.unit ?? ""}`, num: true, sort: (b) => Number(b.qty) },
    { key: "d", head: "Планова дата", cell: (b) => (b.planned_date ? dateFmt(b.planned_date) : "—"), sort: (b) => b.planned_date ?? "" },
    { key: "f", head: "Завершено", cell: (b) => (b.finished_at ? dateFmt(b.finished_at) : "—") },
    { key: "s", head: "Статус", cell: (b) => <Badge status={b.status} />, sort: (b) => ORDER.indexOf(b.status) },
    { key: "a", head: "", cell: (b) => (
        <span className="row-actions" onClick={(e) => e.stopPropagation()}>
          {NEXT[b.status]?.map((s) => (
            <ConfirmButton key={s} danger={s === "cancelled"} label={s === "cancelled" ? "Скасувати" : `→ ${STATUS_UA[s]}`}
                           ask={s === "done" ? "Списати сировину й додати продукцію?" : `Статус «${STATUS_UA[s]}»?`} onConfirm={() => move(b, s)} />
          ))}
        </span>
      ) },
  ];

  return (
    <>
      {creating && (
        <Dialog title="Нова партія" onClose={() => setCreating(false)}
                fields={[
                  { key: "product_id", label: "Продукт", type: "select", options: products.map((p) => ({ value: String(p.id), label: `${p.sku} · ${p.name}` })) },
                  { key: "qty", label: "Кількість", type: "number" },
                  { key: "planned_date", label: "Планова дата (необов'язково)", type: "date" },
                ]}
                onSave={async (v) => {
                  await api.post("/batches", { product_id: Number(v.product_id), qty: v.qty, planned_date: v.planned_date || null });
                  reload();
                }} />
      )}
      <PageHead title="Виробництво" sub="Партії: завершення списує сировину за рецептурою й додає готову продукцію">
        <button onClick={() => setCreating(true)}>+ Нова партія</button>
      </PageHead>
      {(error || err) && <p className="error">{err || error}</p>}
      <div className="tabs" role="group" aria-label="Фільтр за статусом">
        <button className={status === "" ? "on" : ""} aria-pressed={status === ""} onClick={() => setStatus("")}>Усі <i>{batches.length}</i></button>
        {ORDER.map((s) => <button key={s} className={status === s ? "on" : ""} aria-pressed={status === s} onClick={() => setStatus(s)}>{STATUS_UA[s]} <i>{batches.filter((b) => b.status === s).length}</i></button>)}
      </div>
      <DataTable rows={batches.filter((b) => !status || b.status === status)} cols={cols} rowKey={(b) => b.id} initialSort={{ key: "id", dir: -1 }}
                 search={(b) => `${b.id} ${productById.get(b.product_id)?.name ?? ""} ${productById.get(b.product_id)?.sku ?? ""}`} searchPlaceholder="Номер, продукт, артикул" />
    </>
  );
}
