import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, money, type Product } from "../api";
import { useCart } from "../cart";
import { infoFor } from "../content";

export default function Cart() {
  const { lines, setQty, remove } = useCart();
  const [products, setProducts] = useState<Product[]>([]);

  useEffect(() => {
    api.products().then(setProducts).catch(() => setProducts([]));
  }, []);

  const rows = lines.flatMap((l) => {
    const p = products.find((x) => x.sku === l.sku);
    return p ? [{ ...l, p }] : [];
  });
  // prices shown here are for information; the server recalculates the total from its own database
  const total = rows.reduce((s, r) => s + r.qty * r.p.price, 0);

  if (lines.length === 0) return <p className="center">Кошик порожній. <Link to="/">До каталогу</Link></p>;
  return (
    <>
      <h1>Кошик</h1>
      <table className="table">
        <tbody>
          {rows.map(({ sku, qty, p }) => (
            <tr key={sku}>
              <td><Link to={`/product/${sku}`}>{infoFor(sku, p.name).title}</Link></td>
              <td>{money(p.price)}</td>
              <td><input type="number" min={1} max={50} value={qty} aria-label="Кількість"
                         onChange={(e) => setQty(sku, Number(e.target.value))} /></td>
              <td>{money(qty * p.price)}</td>
              <td><button className="link" onClick={() => remove(sku)}>Прибрати</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="row"><strong>Разом: {money(total)}</strong>
        <Link to="/checkout" className="btn">Оформити замовлення</Link></div>
    </>
  );
}
