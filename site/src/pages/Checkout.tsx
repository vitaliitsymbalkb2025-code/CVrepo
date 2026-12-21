import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError, money, startPayment, type Product } from "../api";
import { useCart } from "../cart";
import { infoFor } from "../content";
import { savedOrders } from "../memory";

export default function Checkout() {
  const { lines, clear } = useCart();
  const navigate = useNavigate();
  const [products, setProducts] = useState<Product[]>([]);
  const [form, setForm] = useState({ name: "", email: "", phone: "", city: "", warehouse: "", note: "" });
  const [cities, setCities] = useState<string[]>([]);
  const [warehouses, setWarehouses] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [k]: e.target.value }));

  useEffect(() => { api.products().then(setProducts).catch(() => setProducts([])); }, []);

  // city suggestions from Nova Poshta (debounced)
  useEffect(() => {
    if (form.city.trim().length < 2) return setCities([]);
    const t = setTimeout(() => api.cities(form.city.trim()).then(setCities).catch(() => setCities([])), 250);
    return () => clearTimeout(t);
  }, [form.city]);

  // warehouses are loaded when the typed city is exactly one of the suggestions
  useEffect(() => {
    if (!cities.includes(form.city)) return setWarehouses([]);
    api.warehouses(form.city).then(setWarehouses).catch(() => setWarehouses([]));
  }, [form.city, cities]);

  const rows = lines.flatMap((l) => { const p = products.find((x) => x.sku === l.sku); return p ? [{ ...l, p }] : []; });
  const total = rows.reduce((s, r) => s + r.qty * r.p.price, 0);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const res = await api.createOrder({
        ...form,
        note: form.note.trim() || null,
        items: lines.map((l) => ({ sku: l.sku, qty: l.qty })), // only sku + qty: the server knows the prices
      });
      savedOrders.push({ id: res.order_id, token: res.token, total: res.total, at: new Date().toISOString() });
      clear();
      startPayment(res.checkout, navigate);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не вдалося створити замовлення.");
      setBusy(false);
    }
  }

  if (lines.length === 0) return <div className="empty center"><h1>Кошик порожній</h1><Link to="/catalog" className="btn">До каталогу</Link></div>;
  return (
    <>
      <div className="page-head"><h1>Оформлення замовлення</h1></div>
      <ol className="stepbar" aria-label="Етапи">
        <li className="done">Кошик</li><li className="now" aria-current="step">Дані й доставка</li><li>Оплата</li><li>Статус</li>
      </ol>
      <div className="two">
        <form onSubmit={submit} className="form">
          <h3>Контакти</h3>
          <label>Ім'я та прізвище<input required minLength={2} maxLength={120} value={form.name} onChange={set("name")} autoComplete="name" /></label>
          <label>Email<input required type="email" maxLength={200} value={form.email} onChange={set("email")} autoComplete="email" /></label>
          <label>Телефон<input required placeholder="+380501234567" pattern="\+?[0-9 \(\)\-]{10,20}" value={form.phone} onChange={set("phone")} autoComplete="tel" /></label>
          <h3>Доставка Новою Поштою</h3>
          <label>Місто (Нова Пошта)
            <input required list="cities" minLength={2} maxLength={120} value={form.city} onChange={set("city")} autoComplete="off" />
            <datalist id="cities">{cities.map((c) => <option key={c} value={c} />)}</datalist>
          </label>
          <label>Відділення
            <select required value={form.warehouse} onChange={set("warehouse")} disabled={warehouses.length === 0}>
              <option value="">{warehouses.length ? "Оберіть відділення" : "Спершу оберіть місто зі списку"}</option>
              {warehouses.map((w) => <option key={w}>{w}</option>)}
            </select>
          </label>
          <label>Коментар (необов'язково)<textarea maxLength={500} rows={2} value={form.note} onChange={set("note")} /></label>
          {error && <p className="error">{error}</p>}
          <button disabled={busy}>{busy ? "Зачекайте…" : "Перейти до оплати"}</button>
          <small className="muted">Оплата тестова: кошти не списуються. Доставку оплачує отримувач у відділенні.</small>
        </form>
        <aside className="summary sticky">
          <h3>Ваше замовлення</h3>
          {rows.map(({ sku, qty, p }) => (
            <p key={sku} className="row"><span>{infoFor(sku, p.name).title} × {qty}</span><span>{money(qty * p.price)}</span></p>
          ))}
          <p className="row total"><strong>Разом</strong><strong>{money(total)}</strong></p>
        </aside>
      </div>
    </>
  );
}
