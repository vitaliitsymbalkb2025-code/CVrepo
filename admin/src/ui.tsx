import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";

// ---------- formatting ----------
export const uah = (n: number) => n.toLocaleString("uk-UA", { minimumFractionDigits: 0, maximumFractionDigits: 0 }) + " ₴";
export const uah2 = (n: number) => n.toLocaleString("uk-UA", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " ₴";
export const dateFmt = (iso: string) => new Date(iso).toLocaleDateString("uk-UA", { day: "2-digit", month: "short", year: "numeric" });
export const dateTime = (iso: string) => new Date(iso).toLocaleString("uk-UA", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
export function ago(iso: string): string {
  const m = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (m < 1) return "щойно";
  if (m < 60) return `${m} хв тому`;
  if (m < 60 * 24) return `${Math.round(m / 60)} год тому`;
  return `${Math.round(m / 1440)} дн тому`;
}

export const STATUS_UA: Record<string, string> = {
  new: "Нове", confirmed: "Підтверджене", in_production: "У виробництві", shipped: "Відвантажене", delivered: "Доставлене", cancelled: "Скасоване",
  planned: "Заплановано", in_progress: "Виконується", done: "Готово", draft: "Чернетка", sent: "Надіслано", received: "Отримано",
};
export const SOURCE_UA: Record<string, string> = { manual: "Вручну", website: "Сайт", marketplace: "Маркетплейс", agent: "Агент" };
export const CUSTOMER_UA: Record<string, string> = { confectioner: "Кондитер", bakery: "Пекарня", shop: "Магазин", website: "Сайт", marketplace: "Маркетплейс" };

export function Badge({ status, label }: { status: string; label?: string }) {
  return <span className={`badge s-${status}`}>{label ?? STATUS_UA[status] ?? status}</span>;
}

// ---------- layout bits ----------
export function PageHead({ title, sub, children }: { title: string; sub?: string; children?: ReactNode }) {
  return (
    <div className="page-head">
      <div><h1>{title}</h1>{sub && <p className="muted">{sub}</p>}</div>
      <div className="page-actions">{children}</div>
    </div>
  );
}

export function Card({ title, aside, children, className = "" }: { title?: string; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`card ${className}`}>
      {(title || aside) && <header className="card-head"><h2>{title}</h2>{aside}</header>}
      {children}
    </section>
  );
}

export function Kpi({ label, value, hint, tone }: { label: string; value: string; hint?: string; tone?: "warn" | "ok" }) {
  return (
    <div className={`kpi ${tone ?? ""}`}>
      <p className="kpi-label">{label}</p>
      <p className="kpi-value">{value}</p>
      {hint && <p className="kpi-hint">{hint}</p>}
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="empty"><b>{title}</b>{children && <p className="muted">{children}</p>}</div>;
}

/** Side panel with focus handling: Esc and a click on the dim area close it. */
export function Drawer({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    ref.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="drawer-wrap">
      <div className="scrim" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-modal="true" aria-label={title}>
        <header><h2>{title}</h2><button ref={ref} className="icon" onClick={onClose} aria-label="Закрити">×</button></header>
        <div className="drawer-body">{children}</div>
      </aside>
    </div>
  );
}

/** Two-step button for changes: first click asks, second click does it (no browser confirm popups). */
export function ConfirmButton({ label, ask, onConfirm, danger }: { label: string; ask: string; onConfirm: () => Promise<void> | void; danger?: boolean }) {
  const [armed, setArmed] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!armed) return;
    const t = setTimeout(() => setArmed(false), 6000);
    return () => clearTimeout(t);
  }, [armed]);
  if (!armed) return <button className={danger ? "danger" : ""} onClick={() => setArmed(true)}>{label}</button>;
  return (
    <span className="confirm-inline">
      <span>{ask}</span>
      <button disabled={busy} className={danger ? "danger solid" : ""} onClick={async () => { setBusy(true); try { await onConfirm(); } finally { setBusy(false); setArmed(false); } }}>Так</button>
      <button className="ghost" onClick={() => setArmed(false)}>Ні</button>
    </span>
  );
}

// ---------- data table: search, sort, pagination ----------
export interface Col<T> {
  key: string; head: string; cell: (row: T) => ReactNode; sort?: (row: T) => number | string; num?: boolean; width?: string;
}

export function DataTable<T>({ rows, cols, rowKey, search, searchPlaceholder, toolbar, pageSize = 10, onRow, rowClass, empty, initialSort }: {
  rows: T[]; cols: Col<T>[]; rowKey: (r: T) => string | number;
  search?: (r: T) => string; searchPlaceholder?: string; toolbar?: ReactNode; pageSize?: number;
  onRow?: (r: T) => void; rowClass?: (r: T) => string; empty?: ReactNode; initialSort?: { key: string; dir: 1 | -1 };
}) {
  const [q, setQ] = useState("");
  const [page, setPage] = useState(0);
  const [sort, setSort] = useState(initialSort ?? null);

  const view = useMemo(() => {
    let r = rows;
    const needle = q.trim().toLowerCase();
    if (needle && search) r = r.filter((x) => needle.split(/\s+/).every((t) => search(x).toLowerCase().includes(t)));
    const col = cols.find((c) => c.key === sort?.key);
    if (col?.sort && sort) {
      const f = col.sort;
      r = [...r].sort((a, b) => { const x = f(a), y = f(b); return (x < y ? -1 : x > y ? 1 : 0) * sort.dir; });
    }
    return r;
  }, [rows, q, sort, cols, search]);

  const pages = Math.max(1, Math.ceil(view.length / pageSize));
  const cur = Math.min(page, pages - 1);
  const slice = view.slice(cur * pageSize, (cur + 1) * pageSize);

  return (
    <div className="table-card">
      <div className="table-tools">
        {search && (
          <input type="search" className="search" value={q} placeholder={searchPlaceholder ?? "Пошук"} aria-label="Пошук у таблиці"
                 onChange={(e) => { setQ(e.target.value); setPage(0); }} />
        )}
        {toolbar}
      </div>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              {cols.map((c) => (
                <th key={c.key} className={c.num ? "n" : ""} style={{ width: c.width }}
                    aria-sort={sort?.key === c.key ? (sort.dir === 1 ? "ascending" : "descending") : undefined}>
                  {c.sort ? (
                    <button className="th-btn" onClick={() => setSort(sort?.key === c.key ? { key: c.key, dir: (-sort.dir) as 1 | -1 } : { key: c.key, dir: 1 })}>
                      {c.head}<i aria-hidden>{sort?.key === c.key ? (sort.dir === 1 ? "↑" : "↓") : ""}</i>
                    </button>
                  ) : c.head}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {slice.map((r) => (
              <tr key={rowKey(r)} className={(onRow ? "clickable " : "") + (rowClass?.(r) ?? "")}
                  onClick={onRow ? () => onRow(r) : undefined}
                  tabIndex={onRow ? 0 : undefined} onKeyDown={onRow ? (e) => e.key === "Enter" && onRow(r) : undefined}>
                {cols.map((c) => <td key={c.key} className={c.num ? "n" : ""}>{c.cell(r)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
        {view.length === 0 && (empty ?? <Empty title="Нічого не знайдено">Змініть пошук або зніміть фільтри.</Empty>)}
      </div>
      <div className="table-foot">
        <span className="muted">{view.length === 0 ? "0 записів" : `${cur * pageSize + 1}–${Math.min((cur + 1) * pageSize, view.length)} з ${view.length}`}</span>
        <span className="pager">
          <button className="ghost" disabled={cur === 0} onClick={() => setPage(cur - 1)} aria-label="Попередня сторінка">‹</button>
          <span aria-live="polite">{cur + 1} / {pages}</span>
          <button className="ghost" disabled={cur >= pages - 1} onClick={() => setPage(cur + 1)} aria-label="Наступна сторінка">›</button>
        </span>
      </div>
    </div>
  );
}

// ---------- charts (plain SVG: no chart library to ship or patch) ----------
export function BarChart({ data, height = 180, format = uah }: { data: { label: string; value: number }[]; height?: number; format?: (n: number) => string }) {
  const [hover, setHover] = useState<number | null>(null);
  const max = Math.max(1, ...data.map((d) => d.value));
  const W = 640, pad = { l: 8, r: 8, t: 12, b: 22 };
  const bw = (W - pad.l - pad.r) / Math.max(data.length, 1);
  const total = data.reduce((s, d) => s + d.value, 0);
  const every = Math.ceil(data.length / 8);
  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${height}`} role="img" aria-label={`Продажі по днях, разом ${format(total)}`} preserveAspectRatio="none">
        {[0.25, 0.5, 0.75, 1].map((t) => <line key={t} x1={pad.l} x2={W - pad.r} y1={pad.t + (height - pad.t - pad.b) * (1 - t)} y2={pad.t + (height - pad.t - pad.b) * (1 - t)} className="grid" />)}
        {data.map((d, i) => {
          const h = ((height - pad.t - pad.b) * d.value) / max;
          const x = pad.l + i * bw;
          return (
            <g key={i} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
              <rect x={x} y={pad.t} width={bw} height={height - pad.t - pad.b} fill="transparent" />
              <rect x={x + bw * 0.18} y={pad.t + (height - pad.t - pad.b) - h} width={bw * 0.64} height={Math.max(h, d.value > 0 ? 2 : 0)} rx="3" className={hover === i ? "bar on" : "bar"} />
              {i % every === 0 && <text x={x + bw / 2} y={height - 6} textAnchor="middle" className="axis">{d.label}</text>}
            </g>
          );
        })}
      </svg>
      <p className="chart-read" aria-live="polite">{hover !== null ? <><b>{data[hover].label}</b>: {format(data[hover].value)}</> : <span className="muted">Наведіть на стовпчик, щоб побачити день</span>}</p>
    </div>
  );
}

export function HBars({ data, format = (n: number) => String(n) }: { data: { label: string; value: number; tone?: string }[]; format?: (n: number) => string }) {
  const max = Math.max(1, ...data.map((d) => d.value));
  if (data.length === 0) return <p className="muted">Поки немає даних.</p>;
  return (
    <ul className="hbars">
      {data.map((d) => (
        <li key={d.label}>
          <span className="hb-label">{d.label}</span>
          <span className="hb-track"><span className="hb-fill" style={{ width: `${(d.value / max) * 100}%`, background: d.tone }} /></span>
          <span className="hb-val">{format(d.value)}</span>
        </li>
      ))}
    </ul>
  );
}

export function Donut({ data, centre }: { data: { label: string; value: number; color: string }[]; centre: string }) {
  const total = data.reduce((s, d) => s + d.value, 0) || 1;
  const R = 52, C = 2 * Math.PI * R;
  let acc = 0;
  return (
    <div className="donut">
      <svg viewBox="0 0 140 140" role="img" aria-label={data.map((d) => `${d.label}: ${d.value}`).join(", ")}>
        <circle cx="70" cy="70" r={R} fill="none" stroke="#eee9f6" strokeWidth="16" />
        {data.filter((d) => d.value > 0).map((d) => {
          const len = (d.value / total) * C;
          const el = <circle key={d.label} cx="70" cy="70" r={R} fill="none" stroke={d.color} strokeWidth="16" strokeDasharray={`${Math.max(len - 2, 0)} ${C}`} strokeDashoffset={-acc} transform="rotate(-90 70 70)" />;
          acc += len;
          return el;
        })}
        <text x="70" y="68" textAnchor="middle" className="donut-n">{centre}</text>
        <text x="70" y="86" textAnchor="middle" className="axis">замовлень</text>
      </svg>
      <ul>{data.map((d) => <li key={d.label}><i style={{ background: d.color }} />{d.label}<b>{d.value}</b></li>)}</ul>
    </div>
  );
}
