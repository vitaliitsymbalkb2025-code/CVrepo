import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, money, type OrderView } from "../api";
import { STATUS_LABEL } from "../content";
import { savedOrders } from "../memory";

/** "My orders" without accounts: the orders placed from this browser, plus a field for pasting an order link. */
export default function MyOrders() {
  const saved = savedOrders.list();
  const navigate = useNavigate();
  const [views, setViews] = useState<Record<number, OrderView | null>>({});
  const [link, setLink] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    saved.forEach((o) => api.order(o.id, o.token).then((v) => setViews((s) => ({ ...s, [o.id]: v }))).catch(() => setViews((s) => ({ ...s, [o.id]: null }))));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function open(e: FormEvent) {
    e.preventDefault();
    const m = link.match(/\/order\/(\d+)\?t=([\w-]+)/);
    if (!m) return setError("Вставте повне посилання на замовлення, яке ви отримали після оформлення.");
    navigate(`/order/${m[1]}?t=${m[2]}`);
  }

  return (
    <>
      <div className="page-head"><h1>Мої замовлення</h1></div>
      <div className="two">
        <section>
          {saved.length === 0 ? (
            <div className="empty">
              <p><b>У цьому браузері ще немає замовлень.</b></p>
              <p className="muted">Після оформлення замовлення воно зберігається тут. Акаунт не потрібен.</p>
              <Link to="/catalog" className="btn">Відкрити каталог</Link>
            </div>
          ) : (
            <ul className="order-list">
              {saved.map((o) => {
                const v = views[o.id];
                return (
                  <li key={o.id}>
                    <Link to={`/order/${o.id}?t=${encodeURIComponent(o.token)}`}>
                      <b>Замовлення №{o.id}</b>
                      <span className="muted">{new Date(o.at).toLocaleDateString("uk-UA", { day: "numeric", month: "long", year: "numeric" })}</span>
                    </Link>
                    <span className={"status-pill s-" + (v?.status ?? "new")}>{v ? STATUS_LABEL[v.status] : v === null ? "Недоступне" : "…"}</span>
                    <strong>{money(o.total)}</strong>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
        <form className="summary form" onSubmit={open}>
          <h3>Маєте посилання?</h3>
          <label>Посилання на замовлення<input value={link} onChange={(e) => { setLink(e.target.value); setError(""); }} placeholder="https://…/order/12?t=…" /></label>
          {error && <p className="error">{error}</p>}
          <button>Відкрити замовлення</button>
        </form>
      </div>
    </>
  );
}
