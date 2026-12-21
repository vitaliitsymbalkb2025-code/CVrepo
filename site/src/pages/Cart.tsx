import { Link } from "react-router-dom";
import { money } from "../api";
import { Art } from "../Art";
import { useCart } from "../cart";
import { infoFor } from "../content";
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
      <h1>Кошик</h1>
      <ul className="lines">
        {rows.map(({ sku, qty, p }) => {
          const info = infoFor(sku, p.name);
          return (
            <li key={sku}>
              <Link to={`/product/${sku}`} className="thumb" style={{ ["--tone" as string]: info.color }}><Art info={info} size={64} /></Link>
              <div className="line-name"><Link to={`/product/${sku}`}>{info.title}</Link><small>{money(p.price)} за шт.</small></div>
              <input type="number" min={1} max={50} value={qty} aria-label={`Кількість: ${info.title}`}
                     onChange={(e) => setQty(sku, Number(e.target.value))} />
              <strong>{money(qty * p.price)}</strong>
              <button className="link" onClick={() => remove(sku)}>Прибрати</button>
            </li>
          );
        })}
      </ul>
      <div className="cart-total">
        <p>Разом: <strong>{money(total)}</strong></p>
        <p className="muted">Доставку Новою Поштою оплачує отримувач у відділенні.</p>
        <Link to="/checkout" className="btn">Оформити замовлення</Link>
      </div>
    </>
  );
}
