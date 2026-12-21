import { Link } from "react-router-dom";
import { money } from "../api";
import { Art } from "../Art";
import { useCart } from "../cart";
import { ProductCard } from "../components/ProductCard";
import { infoFor, lighten } from "../content";
import { useProducts } from "../data";

export default function Cart() {
  const { lines, setQty, remove } = useCart();
  const { products } = useProducts();

  const rows = lines.flatMap((l) => {
    const p = products?.find((x) => x.sku === l.sku);
    return p ? [{ ...l, p }] : [];
  });
  // shown for information; the server recalculates the total from its own database
  const total = rows.reduce((s, r) => s + r.qty * r.p.price, 0);
  const upsell = (products ?? []).filter((p) => !lines.some((l) => l.sku === p.sku) && p.in_stock).slice(0, 3);

  if (lines.length === 0)
    return (
      <div className="empty center">
        <h1>Кошик порожній</h1>
        <p>Додайте щось із каталогу: усе, що ви оберете, з'явиться тут.</p>
        <Link to="/catalog" className="btn">Відкрити каталог</Link>
      </div>
    );
  return (
    <>
      <div className="page-head"><h1>Кошик</h1></div>
      <div className="two cart-grid">
        <ul className="lines">
          {rows.map(({ sku, qty, p }) => {
            const info = infoFor(sku, p.name);
            return (
              <li key={sku}>
                <Link to={`/product/${sku}`} className="thumb" style={{ ["--tone" as string]: lighten(info.color, 0.55) }}><Art info={info} size={72} label={false} /></Link>
                <div className="line-name"><Link to={`/product/${sku}`}>{info.title}</Link><small>{info.weight} · {money(p.price)} за шт.</small>
                  {!p.in_stock && <small className="pre-note">Під замовлення</small>}</div>
                <div className="stepper sm">
                  <button aria-label="Менше" onClick={() => (qty > 1 ? setQty(sku, qty - 1) : remove(sku))}>−</button>
                  <input type="number" min={1} max={50} value={qty} aria-label={`Кількість: ${info.title}`} onChange={(e) => setQty(sku, Number(e.target.value))} />
                  <button aria-label="Більше" onClick={() => setQty(sku, qty + 1)}>+</button>
                </div>
                <strong>{money(qty * p.price)}</strong>
                <button className="link" onClick={() => remove(sku)}>Прибрати</button>
              </li>
            );
          })}
        </ul>
        <aside className="summary sticky">
          <h3>Підсумок</h3>
          <p className="row"><span>Товарів</span><span>{rows.reduce((s, r) => s + r.qty, 0)}</span></p>
          <p className="row"><span>Доставка</span><span>за тарифом НП</span></p>
          <p className="row total"><strong>Разом</strong><strong>{money(total)}</strong></p>
          <Link to="/checkout" className="btn block-btn">Оформити замовлення</Link>
          <p className="muted small">Оплата тестова, кошти не списуються. Доставку оплачує отримувач у відділенні.</p>
        </aside>
      </div>
      {upsell.length > 0 && (
        <section className="block">
          <h2>Додайте до замовлення</h2>
          <div className="grid">{upsell.map((p) => <ProductCard key={p.sku} p={p} />)}</div>
        </section>
      )}
    </>
  );
}
