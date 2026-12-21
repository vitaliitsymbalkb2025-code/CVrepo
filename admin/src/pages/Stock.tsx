import { useState } from "react";
import { api, Product, RawMaterial } from "../api";
import Dialog, { Field } from "./Dialog";
import { money, num, useList } from "./hooks";

type Create = "raw" | "product";
type Target = { kind: "raw" | "product"; mode: "edit" | "adjust"; item: RawMaterial | Product };

const REASONS = [
  { value: "adjustment", label: "корекція (інвентаризація)" },
  { value: "purchase", label: "надходження" },
  { value: "write_off", label: "списання" },
];

export default function Stock() {
  const raw = useList<RawMaterial[]>("/raw-materials?limit=200");
  const prod = useList<Product[]>("/products?limit=200");
  const [target, setTarget] = useState<Target | null>(null);
  const [creating, setCreating] = useState<Create | null>(null);
  const error = raw.error || prod.error;

  function dialog(t: Target) {
    const base = t.kind === "raw" ? "/raw-materials" : "/products";
    const close = () => setTarget(null);
    const done = () => { raw.reload(); prod.reload(); };
    if (t.mode === "adjust") {
      const fields: Field[] = [
        { key: "delta", label: "Зміна залишку (+ надійшло, − списано)", type: "number" },
        { key: "reason", label: "Причина", type: "select", options: REASONS },
      ];
      return (
        <Dialog title={`Залишок: ${t.item.name} (зараз ${num(t.item.stock_qty)})`} fields={fields} onClose={close}
                onSave={async (v) => { await api.post(`${base}/${t.item.id}/adjust`, { delta: v.delta, reason: v.reason }); done(); }} />
      );
    }
    const fields: Field[] = t.kind === "raw"
      ? [
          { key: "unit_price", label: "Ціна", type: "number", value: (t.item as RawMaterial).unit_price },
          { key: "min_stock", label: "Мін. запас", type: "number", value: (t.item as RawMaterial).min_stock },
        ]
      : [
          { key: "name", label: "Назва", value: t.item.name },
          { key: "price", label: "Ціна", type: "number", value: (t.item as Product).price },
        ];
    return (
      <Dialog title={`Редагувати: ${t.item.name}`} fields={fields} onClose={close}
              onSave={async (v) => { await api.patch(`${base}/${t.item.id}`, v); done(); }} />
    );
  }

  function createDialog(kind: Create) {
    const close = () => setCreating(null);
    if (kind === "raw") {
      return (
        <Dialog title="Нова сировина" onClose={close}
                fields={[
                  { key: "name", label: "Назва" },
                  { key: "unit", label: "Одиниця (kg, l, pcs)", value: "kg" },
                  { key: "unit_price", label: "Ціна за одиницю", type: "number" },
                  { key: "min_stock", label: "Мін. запас", type: "number", value: "0" },
                  { key: "stock_qty", label: "Початковий залишок", type: "number", value: "0" },
                ]}
                onSave={async (v) => { await api.post("/raw-materials", v); raw.reload(); }} />
      );
    }
    const materials = [{ value: "", label: "— немає —" }, ...(raw.data ?? []).map((m) => ({ value: String(m.id), label: `${m.name} (${m.unit})` }))];
    const recipeFields: Field[] = [1, 2, 3].flatMap((n): Field[] => [
      { key: `m${n}`, label: `Рецептура: сировина ${n}`, type: "select", options: materials },
      { key: `q${n}`, label: `Кількість на 1 одиницю продукту (${n})`, type: "number", required: false },
    ]);
    return (
      <Dialog title="Новий продукт" onClose={close}
              fields={[
                { key: "sku", label: "SKU (A-Z, 0-9, -)" },
                { key: "line", label: "Лінійка" },
                { key: "name", label: "Назва" },
                { key: "unit", label: "Одиниця", value: "pcs" },
                { key: "price", label: "Ціна", type: "number" },
                ...recipeFields,
              ]}
              onSave={async (v) => {
                const recipe = [1, 2, 3].filter((n) => v[`m${n}`] && v[`q${n}`])
                  .map((n) => ({ raw_material_id: Number(v[`m${n}`]), qty_per_unit: v[`q${n}`] }));
                const created = await api.post<Product>("/products", { sku: v.sku.toUpperCase(), line: v.line, name: v.name, unit: v.unit, price: v.price });
                if (recipe.length) await api.put(`/products/${created.id}/recipe`, recipe);
                prod.reload();
              }} />
    );
  }

  const buttons = (kind: "raw" | "product", item: RawMaterial | Product) => (
    <td className="actions">
      <button onClick={() => setTarget({ kind, mode: "edit", item })}>Редагувати</button>
      <button onClick={() => setTarget({ kind, mode: "adjust", item })}>± залишок</button>
    </td>
  );

  return (
    <>
      {target && dialog(target)}
      {creating && createDialog(creating)}
      <div className="chat-head"><h2>Сировина</h2><button onClick={() => setCreating("raw")}>+ Нова сировина</button></div>
      {error && <p className="error">{error}</p>}
      <table>
        <thead><tr><th>Назва</th><th className="n">Залишок</th><th className="n">Мін. запас</th><th className="n">Ціна</th><th /><th /></tr></thead>
        <tbody>
          {raw.data?.map((m) => {
            const low = Number(m.stock_qty) < Number(m.min_stock);
            return (
              <tr key={m.id} className={low ? "low" : ""}>
                <td>{m.name}</td>
                <td className="n">{num(m.stock_qty)} {m.unit}</td>
                <td className="n">{num(m.min_stock)} {m.unit}</td>
                <td className="n">{money(m.unit_price)}</td>
                <td>{low && <span className="badge warn">мало</span>}</td>
                {buttons("raw", m)}
              </tr>
            );
          })}
        </tbody>
      </table>

      <div className="chat-head"><h2>Продукція</h2><button onClick={() => setCreating("product")}>+ Новий продукт</button></div>
      <table>
        <thead><tr><th>SKU</th><th>Лінійка</th><th>Назва</th><th className="n">Залишок</th><th className="n">Ціна</th><th /></tr></thead>
        <tbody>
          {prod.data?.map((p) => (
            <tr key={p.id}>
              <td>{p.sku}</td><td>{p.line}</td><td>{p.name}</td>
              <td className="n">{num(p.stock_qty)} {p.unit}</td><td className="n">{money(p.price)}</td>
              {buttons("product", p)}
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
