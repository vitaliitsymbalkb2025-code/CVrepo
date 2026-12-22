import { useEffect, useMemo, useState } from "react";
import { api, type Audit, type Order } from "../api";
import { useData } from "../store";
import { ago, BarChart, Badge, Card, Donut, HBars, Kpi, PageHead, SOURCE_UA, STATUS_UA, uah, dateFmt } from "../ui";

const total = (o: Order) => Number(o.total);
const DAY = 86400000;
const STATUS_COLOR: Record<string, string> = {
  new: "#8b7bd8", confirmed: "#4f86e6", in_production: "#e0a030", shipped: "#2fa07a", delivered: "#17573f", cancelled: "#c9c3d6",
};

export default function Dashboard({ go }: { go: (page: string) => void }) {
  const { orders, products, raw, productById, customerById, loading } = useData();
  const [days, setDays] = useState(30);
  const [audit, setAudit] = useState<Audit[]>([]);
  useEffect(() => { api.get<Audit[]>("/audit-log?limit=8").then(setAudit).catch(() => setAudit([])); }, []);

  const m = useMemo(() => {
    const since = Date.now() - days * DAY;
    const prevSince = since - days * DAY;
    const live = (o: Order) => o.status !== "cancelled";
    const cur = orders.filter((o) => new Date(o.created_at).getTime() >= since && live(o));
    const prev = orders.filter((o) => { const t = new Date(o.created_at).getTime(); return t >= prevSince && t < since && live(o); });
    const sum = (l: Order[]) => l.reduce((s, o) => s + total(o), 0);
    const revenue = sum(cur), prevRevenue = sum(prev);

    // sales by day for the chart
    const byDay = new Map<string, number>();
    for (let i = days - 1; i >= 0; i--) byDay.set(new Date(Date.now() - i * DAY).toISOString().slice(0, 10), 0);
    for (const o of cur) { const k = new Date(o.created_at).toISOString().slice(0, 10); if (byDay.has(k)) byDay.set(k, (byDay.get(k) ?? 0) + total(o)); }
    const series = [...byDay].map(([k, value]) => ({ label: new Date(k).toLocaleDateString("uk-UA", { day: "numeric", month: "short" }), value }));

    const statuses = Object.keys(STATUS_COLOR).map((s) => ({ label: STATUS_UA[s], value: orders.filter((o) => o.status === s).length, color: STATUS_COLOR[s] }));
    const sources = new Map<string, number>();
    cur.forEach((o) => sources.set(o.source, (sources.get(o.source) ?? 0) + total(o)));
    const top = new Map<number, number>();
    cur.forEach((o) => o.items.forEach((i) => top.set(i.product_id, (top.get(i.product_id) ?? 0) + Number(i.qty) * Number(i.unit_price))));

    return {
      revenue, delta: prevRevenue ? ((revenue - prevRevenue) / prevRevenue) * 100 : null, count: cur.length,
      avg: cur.length ? revenue / cur.length : 0, series, statuses,
      open: orders.filter((o) => ["new", "confirmed", "in_production"].includes(o.status)).length,
      fresh: orders.filter((o) => o.status === "new").length,
      sources: [...sources].map(([k, v]) => ({ label: SOURCE_UA[k] ?? k, value: v })).sort((a, b) => b.value - a.value),
      top: [...top].sort((a, b) => b[1] - a[1]).slice(0, 5).map(([id, v]) => ({ label: productById.get(id)?.name ?? `#${id}`, value: v })),
    };
  }, [orders, days, productById]);

  const lowRaw = raw.filter((r) => Number(r.stock_qty) < Number(r.min_stock));
  const lowProd = products.filter((p) => Number(p.available_qty) <= 0);
  const recent = orders.slice(0, 6);

  if (loading) return <p className="muted">Завантаження…</p>;
  return (
    <>
      <PageHead title="Дашборд" sub="Продажі, замовлення й залишки за вибраний період">
        <div className="seg" role="group" aria-label="Період">
          {[7, 30, 90].map((d) => <button key={d} className={d === days ? "on" : ""} aria-pressed={d === days} onClick={() => setDays(d)}>{d} днів</button>)}
        </div>
      </PageHead>

      <div className="kpis">
        <Kpi label="Продажі" value={uah(m.revenue)} hint={m.delta === null ? "немає даних для порівняння" : `${m.delta >= 0 ? "+" : ""}${m.delta.toFixed(0)}% до попередніх ${days} днів`} tone={m.delta !== null && m.delta < 0 ? "warn" : "ok"} />
        <Kpi label="Замовлення" value={String(m.count)} hint="без скасованих" />
        <Kpi label="Середній чек" value={uah(m.avg)} />
        <Kpi label="У роботі" value={String(m.open)} hint={m.fresh ? `${m.fresh} нових чекають підтвердження` : "нових немає"} tone={m.fresh ? "warn" : undefined} />
        <Kpi label="Потребують закупівлі" value={String(lowRaw.length)} hint={lowRaw.length ? "сировина нижче мінімуму" : "усе в нормі"} tone={lowRaw.length ? "warn" : "ok"} />
      </div>

      <div className="grid-2">
        <Card title="Продажі по днях" aside={<span className="muted">{uah(m.revenue)}</span>}><BarChart data={m.series} /></Card>
        <Card title="Замовлення за статусами"><Donut data={m.statuses} centre={String(orders.length)} /></Card>
      </div>

      <div className="grid-3">
        <Card title="Найкращі товари" aside={<span className="muted">за виручкою</span>}><HBars data={m.top} format={uah} /></Card>
        <Card title="Канали продажів"><HBars data={m.sources} format={uah} /></Card>
        <Card title="Склад: увага" aside={<button className="link" onClick={() => go("stock")}>Відкрити склад</button>}>
          {lowRaw.length + lowProd.length === 0 ? <p className="muted">Усе в нормі: нічого не закінчується.</p> : (
            <ul className="alerts">
              {lowRaw.slice(0, 5).map((r) => <li key={r.id}><span>{r.name}</span><b>{Number(r.stock_qty)} / {Number(r.min_stock)} {r.unit}</b></li>)}
              {lowProd.slice(0, 3).map((p) => <li key={p.id}><span>{p.name}</span><b>немає в наявності</b></li>)}
            </ul>
          )}
        </Card>
      </div>

      <div className="grid-2">
        <Card title="Останні замовлення" aside={<button className="link" onClick={() => go("orders")}>Усі замовлення</button>}>
          <ul className="feed">
            {recent.map((o) => (
              <li key={o.id}>
                <span><b>#{o.id}</b> {customerById.get(o.customer_id)?.name ?? `клієнт ${o.customer_id}`}<small className="muted">{dateFmt(o.created_at)} · {SOURCE_UA[o.source] ?? o.source}</small></span>
                <Badge status={o.status} /><b className="n">{uah(total(o))}</b>
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Журнал дій" aside={<button className="link" onClick={() => go("journal")}>Увесь журнал</button>}>
          {audit.length === 0 ? <p className="muted">Записів поки немає.</p> : (
            <ul className="feed">
              {audit.map((a) => <li key={a.id}><span><b>{a.action}</b><small className="muted">{a.actor}{a.confirmed === false ? " · відхилено" : ""}</small></span><span className="muted">{ago(a.created_at)}</span></li>)}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}
