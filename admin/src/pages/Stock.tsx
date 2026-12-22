import { useState } from "react";
import { api, Product, RawMaterial } from "../api";
import Dialog, { Field } from "./Dialog";
import { money, num } from "./hooks";
import { useData } from "../store";
import { Badge, DataTable, PageHead, type Col } from "../ui";

type Create = "raw" | "product";
type Target = { kind: "raw" | "product"; mode: "edit" | "adjust"; item: RawMaterial | Product };

export default function Stock() {
  const store = useData();
  const raw = { data: store.raw, error: store.error, reload: store.reload };
  const prod = { data: store.products, error: store.error, reload: store.reload };
  const [tab, setTab] = useState<"products" | "raw">("products");
  const [onlyLow, setOnlyLow] = useState(false);
  const [target, setTarget] = useState<Target | null>(null);
  const [creating, setCreating] = useState<Create | null>(null);
  const error = raw.error || prod.error;

  function dialog(t: Target) {
    const base = t.kind === "raw" ? "/raw-materials" : "/products";
    const close = () => setTarget(null);
    const done = () => { raw.reload(); prod.reload(); };
    if (t.mode === "adjust") {
      // the user types the NEW level; the server stores the difference in the journal and rejects the save
      // if the stock changed in the meantime (expected_qty), so nothing is silently overwritten
      const unit = t.item.unit;
      const fields: Field[] = [
        { key: "set_qty", label: `Новий залишок, ${unit} (зараз ${num(t.item.stock_qty)})`, type: "number", value: String(Number(t.item.stock_qty)) },
      ];
      return (
        <Dialog title={`Залишок: ${t.item.name}`} fields={fields} onClose={close}
                onSave={async (v) => {
                  await api.post(`${base}/${t.item.id}/adjust`, { set_qty: v.set_qty, expected_qty: t.item.stock_qty, reason: "adjustment" });
                  done();
                }} />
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

  const lowRaw = (m: RawMaterial) => Number(m.stock_qty) < Number(m.min_stock);
  const actions = (kind: "raw" | "product", item: RawMaterial | Product) => (
    <span className="row-actions" onClick={(e) => e.stopPropagation()}>
      <button className="ghost" onClick={() => setTarget({ kind, mode: "edit", item })}>Редагувати</button>
      <button className="ghost" onClick={() => setTarget({ kind, mode: "adjust", item })}>Залишок</button>
    </span>
  );
  const rawCols: Col<RawMaterial>[] = [
    { key: "name", head: "Сировина", cell: (m) => <b>{m.name}</b>, sort: (m) => m.name },
    { key: "qty", head: "Залишок", cell: (m) => {
        const pct = Math.min(100, (Number(m.stock_qty) / Math.max(Number(m.min_stock) * 2, 1)) * 100);
        return <span className="level"><span>{num(m.stock_qty)} {m.unit}</span><span className="meter"><i className={lowRaw(m) ? "low" : ""} style={{ width: `${pct}%` }} /></span></span>;
      }, sort: (m) => Number(m.stock_qty) },
    { key: "min", head: "Мін. запас", cell: (m) => `${num(m.min_stock)} ${m.unit}`, num: true, sort: (m) => Number(m.min_stock) },
    { key: "price", head: "Ціна", cell: (m) => money(m.unit_price), num: true, sort: (m) => Number(m.unit_price) },
    { key: "st", head: "Стан", cell: (m) => (lowRaw(m) ? <Badge status="warn" label="Закупити" /> : <Badge status="ok" label="Достатньо" />) },
    { key: "act", head: "", cell: (m) => actions("raw", m) },
  ];
  const prodCols: Col<Product>[] = [
    { key: "sku", head: "Артикул", cell: (p) => <code>{p.sku}</code>, sort: (p) => p.sku },
    { key: "name", head: "Назва", cell: (p) => <b>{p.name}</b>, sort: (p) => p.name },
    { key: "line", head: "Лінійка", cell: (p) => p.line, sort: (p) => p.line },
    { key: "qty", head: "На складі", cell: (p) => `${num(p.stock_qty)} ${p.unit}`, num: true, sort: (p) => Number(p.stock_qty) },
    { key: "res", head: "Резерв", cell: (p) => (Number(p.reserved_qty) > 0 ? `${num(p.reserved_qty)} ${p.unit}` : "—"), num: true, sort: (p) => Number(p.reserved_qty) },
    { key: "avail", head: "Доступно", cell: (p) => <b>{num(p.available_qty)} {p.unit}</b>, num: true, sort: (p) => Number(p.available_qty) },
    { key: "price", head: "Ціна", cell: (p) => money(p.price), num: true, sort: (p) => Number(p.price) },
    { key: "st", head: "Стан", cell: (p) => (
        Number(p.to_produce_qty) > 0 ? <Badge status="warn" label={`Виготовити ${num(p.to_produce_qty)}`} />
        : Number(p.available_qty) <= 0 ? <Badge status="cancelled" label={Number(p.stock_qty) > 0 ? "Усе в резерві" : "Немає"} />
        : <Badge status="ok" label="В наявності" />) },
    { key: "act", head: "", cell: (p) => actions("product", p) },
  ];

  return (
    <>
      {target && dialog(target)}
      {creating && createDialog(creating)}
      <PageHead title="Склад" sub="Готова продукція та сировина">
        <button onClick={() => setCreating(tab === "raw" ? "raw" : "product")}>{tab === "raw" ? "+ Нова сировина" : "+ Новий продукт"}</button>
      </PageHead>
      {error && <p className="error">{error}</p>}
      <div className="tabs" role="group" aria-label="Розділ складу">
        <button className={tab === "products" ? "on" : ""} aria-pressed={tab === "products"} onClick={() => setTab("products")}>Продукція <i>{prod.data.length}</i></button>
        <button className={tab === "raw" ? "on" : ""} aria-pressed={tab === "raw"} onClick={() => setTab("raw")}>Сировина <i>{raw.data.length}</i></button>
      </div>
      {tab === "raw" ? (
        <DataTable rows={raw.data.filter((m) => !onlyLow || lowRaw(m))} cols={rawCols} rowKey={(m) => m.id} search={(m) => m.name} searchPlaceholder="Назва сировини"
                   rowClass={(m) => (lowRaw(m) ? "low" : "")}
                   toolbar={<label className="check"><input type="checkbox" checked={onlyLow} onChange={(e) => setOnlyLow(e.target.checked)} /> Лише нижче мінімуму</label>} />
      ) : (
        <DataTable rows={prod.data.filter((p) => !onlyLow || Number(p.available_qty) <= 0)} cols={prodCols} rowKey={(p) => p.id}
                   search={(p) => `${p.sku} ${p.name} ${p.line}`} searchPlaceholder="Артикул, назва, лінійка"
                   toolbar={<label className="check"><input type="checkbox" checked={onlyLow} onChange={(e) => setOnlyLow(e.target.checked)} /> Лише без вільного залишку</label>} />
      )}
    </>
  );
}
