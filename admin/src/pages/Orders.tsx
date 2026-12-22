import { useEffect, useMemo, useState } from "react";
import { api, type Customer, type Order, type Product } from "../api";
import { useData } from "../store";
import { Badge, ConfirmButton, DataTable, Drawer, PageHead, SOURCE_UA, STATUS_UA, dateFmt, dateTime, uah2, type Col } from "../ui";
import Dialog from "./Dialog";

export { STATUS_UA };
const NEXT: Record<string, string[]> = {
  new: ["confirmed", "cancelled"], confirmed: ["in_production", "cancelled"], in_production: ["shipped", "cancelled"],
  shipped: ["delivered"], delivered: [], cancelled: [],
};
const FLOW = ["new", "confirmed", "in_production", "shipped", "delivered"];
const OPEN = ["new", "confirmed", "in_production"];
const PAY_UA: Record<string, string> = { paid: "Оплачено", pending: "Очікує оплати", failed: "Не пройшла", refund_needed: "Потрібне повернення коштів" };

export default function Orders({ initialStatus = "" }: { initialStatus?: string }) {
  const { orders, customers, products, customerById, productById, reload, loading, error } = useData();
  const [status, setStatus] = useState(initialStatus);
  const [source, setSource] = useState("");
  const [openId, setOpenId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);

  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    orders.forEach((o) => { c[o.status] = (c[o.status] ?? 0) + 1; });
    return c;
  }, [orders]);
  const rows = orders.filter((o) => (!status || o.status === status) && (!source || o.source === source));

  const cols: Col<Order>[] = [
    { key: "id", head: "№", cell: (o) => <b>#{o.id}</b>, sort: (o) => o.id, width: "70px" },
    { key: "date", head: "Дата", cell: (o) => dateFmt(o.created_at), sort: (o) => o.created_at },
    { key: "cust", head: "Клієнт", cell: (o) => customerById.get(o.customer_id)?.name ?? `#${o.customer_id}`, sort: (o) => customerById.get(o.customer_id)?.name ?? "" },
    { key: "src", head: "Канал", cell: (o) => SOURCE_UA[o.source] ?? o.source, sort: (o) => o.source },
    { key: "items", head: "Позицій", cell: (o) => o.items.length, num: true, sort: (o) => o.items.length },
    { key: "status", head: "Статус", cell: (o) => <Badge status={o.status} />, sort: (o) => FLOW.indexOf(o.status) },
    { key: "sum", head: "Сума", cell: (o) => <b>{uah2(Number(o.total))}</b>, num: true, sort: (o) => Number(o.total) },
  ];

  return (
    <>
      {creating && (
        <Dialog title="Нове замовлення" onClose={() => setCreating(false)}
                fields={[
                  { key: "customer_id", label: "Клієнт", type: "select", options: customers.map((c) => ({ value: String(c.id), label: c.name })) },
                  { key: "product_id", label: "Продукт", type: "select", options: products.map((p) => ({ value: String(p.id), label: `${p.sku} · ${p.name}` })) },
                  { key: "qty", label: "Кількість", type: "number" },
                ]}
                onSave={async (v) => {
                  await api.post("/orders", { customer_id: Number(v.customer_id), source: "manual", items: [{ product_id: Number(v.product_id), qty: v.qty }] });
                  reload();
                }} />
      )}
      {openId !== null && (
        <OrderCard id={openId} onClose={() => setOpenId(null)} onChanged={reload}
                   customer={(id) => customerById.get(id)} product={(id) => productById.get(id)} />
      )}
      <PageHead title="Замовлення" sub={`${orders.length} усього`}>
        <button onClick={() => setCreating(true)}>+ Нове замовлення</button>
      </PageHead>
      {error && <p className="error">{error}</p>}
      <div className="tabs" role="group" aria-label="Фільтр за статусом">
        <button className={status === "" ? "on" : ""} aria-pressed={status === ""} onClick={() => setStatus("")}>Усі <i>{orders.length}</i></button>
        {[...FLOW, "cancelled"].map((s) => (
          <button key={s} className={status === s ? "on" : ""} aria-pressed={status === s} onClick={() => setStatus(s)}>{STATUS_UA[s]} <i>{counts[s] ?? 0}</i></button>
        ))}
      </div>
      {loading ? <p className="muted">Завантаження…</p> : (
        <DataTable rows={rows} cols={cols} rowKey={(o) => o.id} onRow={(o) => setOpenId(o.id)} initialSort={{ key: "id", dir: -1 }}
                   search={(o) => `${o.id} ${customerById.get(o.customer_id)?.name ?? ""} ${customerById.get(o.customer_id)?.city ?? ""} ${o.source}`}
                   searchPlaceholder="Номер, клієнт, місто…"
                   toolbar={
                     <select value={source} onChange={(e) => setSource(e.target.value)} aria-label="Канал">
                       <option value="">Усі канали</option>
                       {Object.entries(SOURCE_UA).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                     </select>
                   } />
      )}
    </>
  );
}

/** Order card: everything about one order in one place, with the allowed next steps. */
function OrderCard({ id, onClose, onChanged, customer, product }: {
  id: number; onClose: () => void; onChanged: () => void;
  customer: (id: number) => Customer | undefined;
  product: (id: number) => Product | undefined;
}) {
  const { orders } = useData();
  const o: Order | undefined = orders.find((x) => x.id === id);
  const [error, setError] = useState("");
  const [full, setFull] = useState<Order | null>(null);
  // the list may be a little stale: read the single order for its delivery and payment details
  useEffect(() => { api.get<Order>(`/orders/${id}`).then(setFull).catch(() => setFull(null)); }, [id, o?.status]);
  const order = full && full.id === id ? full : o;
  if (!order) return null;
  const c = customer(order.customer_id);
  // First come, first served: earlier open orders have the first claim on finished stock
  const isOpen = OPEN.includes(order.status);
  const coverage = (productId: number, qty: number) => {
    const stock = Number(product(productId)?.stock_qty ?? 0);
    const ahead = orders.filter((x) => x.id < order.id && OPEN.includes(x.status))
      .flatMap((x) => x.items).filter((i) => i.product_id === productId).reduce((s, i) => s + Number(i.qty), 0);
    const free = Math.max(stock - ahead, 0);
    return { have: Math.min(free, qty), make: Math.max(qty - free, 0) };
  };
  const idx = FLOW.indexOf(order.status);

  async function move(status: string) {
    try {
      await api.post(`/orders/${id}/status`, { status });
      setError("");
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Помилка");
    }
  }
  async function ttn() {
    try { await api.post(`/orders/${id}/shipment/ttn`, {}); setError(""); onChanged(); setFull(await api.get<Order>(`/orders/${id}`)); }
    catch (e) { setError(e instanceof Error ? e.message : "Помилка"); }
  }
  const pay = order.payments?.[order.payments.length - 1];

  return (
    <Drawer title={`Замовлення #${order.id}`} onClose={onClose}>
      <div className="oc-top"><Badge status={order.status} /><span className="muted">{dateTime(order.created_at)} · {SOURCE_UA[order.source] ?? order.source}</span></div>

      {order.status === "cancelled" ? <p className="banner">Замовлення скасовано.{order.payments?.some((x) => x.status === "refund_needed") && " Клієнт уже оплатив: поверніть кошти."}</p> : (
        <ol className="flow" aria-label="Хід виконання">
          {FLOW.map((s, i) => <li key={s} className={i < idx ? "done" : i === idx ? "now" : ""} aria-current={i === idx ? "step" : undefined}>{STATUS_UA[s]}</li>)}
        </ol>
      )}

      <section className="oc-sec">
        <h3>Склад замовлення</h3>
        <table className="mini">
          <tbody>
            {order.items.map((i) => {
              const p = product(i.product_id);
              return (
                <tr key={i.id}>
                  <td>{p?.name ?? `#${i.product_id}`}<small className="muted">{p?.sku}</small></td>
                  <td className="n">{Number(i.qty)} × {uah2(Number(i.unit_price))}
                    {isOpen && (() => { const k = coverage(i.product_id, Number(i.qty));
                      return k.make === 0 ? <small className="stock-ok">є на складі</small>
                        : <small className="stock-short">{k.have > 0 ? `є ${k.have}, ` : ""}виготовити {k.make}</small>; })()}</td>
                  <td className="n"><b>{uah2(Number(i.qty) * Number(i.unit_price))}</b></td>
                </tr>
              );
            })}
          </tbody>
          <tfoot><tr><td colSpan={2}>Разом</td><td className="n"><b>{uah2(Number(order.total))}</b></td></tr></tfoot>
        </table>
      </section>

      <div className="oc-cols">
        <section className="oc-sec">
          <h3>Клієнт</h3>
          <p><b>{c?.name ?? `#${order.customer_id}`}</b></p>
          {c?.email && <p><a href={`mailto:${c.email}`}>{c.email}</a></p>}
          {c?.phone && <p>{c.phone}</p>}
          {c?.city && <p className="muted">{c.city}</p>}
        </section>
        <section className="oc-sec">
          <h3>Оплата</h3>
          {pay ? <><p><b>{PAY_UA[pay.status] ?? pay.status}</b></p><p className="muted">{pay.provider === "mock" ? "Тестова оплата" : pay.provider} · {uah2(Number(pay.amount))}</p></> : <p className="muted">Оплату не оформлено (замовлення вручну чи з іншого каналу).</p>}
        </section>
      </div>

      <section className="oc-sec">
        <h3>Доставка</h3>
        {order.shipment ? (
          <>
            <p>{order.shipment.carrier === "nova_poshta" ? "Нова Пошта" : order.shipment.carrier}: {order.shipment.city}, {order.shipment.warehouse}</p>
            <p className="muted">{order.shipment.recipient_name}, {order.shipment.recipient_phone}</p>
            <p>ТТН: {order.shipment.ttn ? <b>{order.shipment.ttn}</b> : <span className="muted">ще не створено</span>}</p>
            {!order.shipment.ttn && order.status === "shipped" && <ConfirmButton label="Створити ТТН" ask="Створити накладну?" onConfirm={ttn} />}
          </>
        ) : <p className="muted">Дані доставки не вказано.</p>}
      </section>

      {order.note && <section className="oc-sec"><h3>Коментар</h3><p>{order.note}</p></section>}
      {error && <p className="error">{error}</p>}

      {NEXT[order.status]?.length > 0 && (
        <footer className="oc-actions">
          <p className="muted small">Відвантаження списує готову продукцію зі складу.</p>
          {NEXT[order.status].map((s) => (
            <ConfirmButton key={s} danger={s === "cancelled"} label={s === "cancelled" ? "Скасувати замовлення" : `→ ${STATUS_UA[s]}`}
                           ask={`Змінити статус на «${STATUS_UA[s]}»?`} onConfirm={() => move(s)} />
          ))}
        </footer>
      )}
    </Drawer>
  );
}
