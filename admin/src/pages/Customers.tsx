import { useMemo, useState } from "react";
import { api, type Customer } from "../api";
import { useData } from "../store";
import { Badge, CUSTOMER_UA, DataTable, Drawer, PageHead, SOURCE_UA, dateFmt, uah, uah2, type Col } from "../ui";
import Dialog from "./Dialog";

interface Row extends Customer { orders: number; spent: number; last: string | null }

export default function Customers() {
  const { customers, orders, reload } = useData();
  const [type, setType] = useState("");
  const [openId, setOpenId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);

  const rows = useMemo<Row[]>(() => customers.map((c) => {
    const mine = orders.filter((o) => o.customer_id === c.id);
    const live = mine.filter((o) => o.status !== "cancelled");
    return { ...c, orders: mine.length, spent: live.reduce((s, o) => s + Number(o.total), 0), last: mine[0]?.created_at ?? null };
  }), [customers, orders]);

  const cols: Col<Row>[] = [
    { key: "name", head: "Клієнт", cell: (c) => <><b>{c.name}</b><small className="muted">{c.email ?? "без email"}</small></>, sort: (c) => c.name },
    { key: "type", head: "Тип", cell: (c) => CUSTOMER_UA[c.type] ?? c.type, sort: (c) => c.type },
    { key: "city", head: "Місто", cell: (c) => c.city ?? "—", sort: (c) => c.city ?? "" },
    { key: "orders", head: "Замовлень", cell: (c) => c.orders, num: true, sort: (c) => c.orders },
    { key: "spent", head: "Сума покупок", cell: (c) => <b>{uah(c.spent)}</b>, num: true, sort: (c) => c.spent },
    { key: "last", head: "Останнє", cell: (c) => (c.last ? dateFmt(c.last) : "—"), sort: (c) => c.last ?? "" },
  ];
  const open = rows.find((c) => c.id === openId);

  return (
    <>
      {creating && (
        <Dialog title="Новий клієнт" onClose={() => setCreating(false)}
                fields={[
                  { key: "name", label: "Назва або ім'я" },
                  { key: "type", label: "Тип", type: "select", options: Object.entries(CUSTOMER_UA).map(([value, label]) => ({ value, label })) },
                  { key: "email", label: "Email (необов'язково)", required: false },
                  { key: "city", label: "Місто (необов'язково)", required: false },
                ]}
                onSave={async (v) => {
                  await api.post("/customers", { name: v.name, type: v.type, email: v.email || null, city: v.city || null });
                  reload();
                }} />
      )}
      {open && (
        <Drawer title={open.name} onClose={() => setOpenId(null)}>
          <div className="oc-top"><span className="muted">{CUSTOMER_UA[open.type] ?? open.type}{open.city ? ` · ${open.city}` : ""}</span></div>
          <div className="oc-cols">
            <section className="oc-sec"><h3>Контакти</h3>
              <p>{open.email ? <a href={`mailto:${open.email}`}>{open.email}</a> : <span className="muted">email не вказано</span>}</p>
              <p>{open.phone ?? <span className="muted">телефон не вказано</span>}</p></section>
            <section className="oc-sec"><h3>Підсумок</h3>
              <p><b>{uah2(open.spent)}</b> за {open.orders} {open.orders === 1 ? "замовлення" : "замовлень"}</p>
              <p className="muted">{open.orders ? `Середній чек ${uah(open.spent / Math.max(open.orders, 1))}` : "Ще не замовляв"}</p></section>
          </div>
          <section className="oc-sec"><h3>Історія замовлень</h3>
            {orders.filter((o) => o.customer_id === open.id).length === 0 ? <p className="muted">Замовлень поки немає.</p> : (
              <ul className="feed">
                {orders.filter((o) => o.customer_id === open.id).map((o) => (
                  <li key={o.id}><span><b>#{o.id}</b><small className="muted">{dateFmt(o.created_at)} · {SOURCE_UA[o.source] ?? o.source}</small></span><Badge status={o.status} /><b className="n">{uah2(Number(o.total))}</b></li>
                ))}
              </ul>
            )}
          </section>
        </Drawer>
      )}
      <PageHead title="Клієнти" sub={`${customers.length} у базі`}><button onClick={() => setCreating(true)}>+ Новий клієнт</button></PageHead>
      <DataTable rows={rows.filter((c) => !type || c.type === type)} cols={cols} rowKey={(c) => c.id} onRow={(c) => setOpenId(c.id)}
                 initialSort={{ key: "spent", dir: -1 }}
                 search={(c) => `${c.name} ${c.email ?? ""} ${c.city ?? ""} ${c.phone ?? ""}`} searchPlaceholder="Ім'я, email, місто…"
                 toolbar={<select value={type} onChange={(e) => setType(e.target.value)} aria-label="Тип клієнта">
                   <option value="">Усі типи</option>{Object.entries(CUSTOMER_UA).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>} />
    </>
  );
}
