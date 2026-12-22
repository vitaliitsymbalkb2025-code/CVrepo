import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, ApiError, money, startPayment, type OrderView, type Tracking } from "../api";
import { infoFor, STATUS_LABEL } from "../content";

const STEPS = ["new", "confirmed", "in_production", "shipped", "delivered"] as const;
const PAYMENT_LABEL = { pending: "Очікує оплати", paid: "Оплачено (тест)", failed: "Оплата не пройшла", refund_needed: "Оплату буде повернено" } as const;

export default function OrderPage() {
  const id = Number(useParams().id);
  const t = useSearchParams()[0].get("t") ?? "";
  const navigate = useNavigate();
  const [order, setOrder] = useState<OrderView | null>(null);
  const [tracking, setTracking] = useState<Tracking | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const o = await api.order(id, t);
      setOrder(o);
      if (o.shipment?.ttn) setTracking(await api.tracking(id, t).catch(() => null));
    } catch (e) {
      setError(e instanceof ApiError && e.status === 404 ? "Замовлення не знайдено. Перевірте посилання." : "Не вдалося завантажити замовлення.");
    }
  }, [id, t]);

  useEffect(() => {
    load();
    const timer = setInterval(load, 10000); // the status changes in the back office: keep the page fresh
    return () => clearInterval(timer);
  }, [load]);

  async function payAgain() {
    try {
      const res = await api.retryPayment(id, t);
      startPayment(res.checkout, navigate);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Помилка");
    }
  }

  if (error) return <p className="error center">{error} <Link to="/">На головну</Link></p>;
  if (!order) return <p className="muted">Завантаження…</p>;
  const step = STEPS.indexOf(order.status as (typeof STEPS)[number]);
  const needsPayment = order.status === "new" && order.payment !== "paid";

  return (
    <>
      <div className="page-head"><h1>Замовлення №{order.id}</h1>
        <span className={"status-pill s-" + order.status}>{STATUS_LABEL[order.status]}</span></div>
      <p className="muted">Збережіть це посилання: за ним ви завжди побачите стан замовлення. Воно також є в розділі <Link to="/orders">«Мої замовлення»</Link>.</p>
      {order.status === "cancelled" ? (
        <p className="error banner">Замовлення скасовано.</p>
      ) : (
        <ol className="steps">
          {STEPS.map((s, i) => <li key={s} className={i < step ? "done" : i === step ? "now" : ""} aria-current={i === step ? "step" : undefined}>{STATUS_LABEL[s]}</li>)}
        </ol>
      )}
      <div className="two">
        <section className="summary">
          <h3>Склад</h3>
          {order.items.map((i) => (
            <p key={i.sku} className="row"><span>{infoFor(i.sku, i.name).title} × {i.qty}</span><span>{money(i.qty * i.unit_price)}</span></p>
          ))}
          <p className="row total"><strong>Разом</strong><strong>{money(order.total)}</strong></p>
          {order.payment && <p>Оплата: <b>{PAYMENT_LABEL[order.payment]}</b></p>}
          {needsPayment && <button onClick={payAgain}>Сплатити</button>}
        </section>
        {order.shipment && (
          <section className="summary">
            <h3>Доставка Новою Поштою</h3>
            <p>{order.shipment.city}, {order.shipment.warehouse}</p>
            {order.shipment.ttn ? (
              <>
                <p>ТТН: <b>{order.shipment.ttn}</b></p>
                {tracking && <p>Статус: <b>{tracking.status}</b></p>}
              </>
            ) : (
              <p className="muted">Номер ТТН з'явиться після відправлення.</p>
            )}
          </section>
        )}
      </div>
    </>
  );
}
