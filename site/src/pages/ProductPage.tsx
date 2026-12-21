import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { money } from "../api";
import { Art } from "../Art";
import { useCart } from "../cart";
import { ProductCard } from "../components/ProductCard";
import { catLabel, infoFor, USAGE } from "../content";
import { useProducts } from "../data";

export default function ProductPage() {
  const { sku = "" } = useParams();
  const { products, error } = useProducts();
  const [qty, setQty] = useState(1);
  const { add } = useCart();

  if (error) return <p className="error center">Не вдалося завантажити товар.</p>;
  if (!products) return <p className="muted">Завантаження…</p>;
  const product = products.find((p) => p.sku === sku);
  if (!product) return <p className="center">Такого товару немає. <Link to="/catalog">Відкрити каталог</Link></p>;

  const info = infoFor(product.sku, product.name);
  const usage = USAGE[info.cat];
  const related = products.filter((p) => p.sku !== sku && infoFor(p.sku, p.name).cat === info.cat).slice(0, 4);
  const more = related.length < 3 ? products.filter((p) => p.sku !== sku && !related.includes(p)).slice(0, 4 - related.length) : [];

  return (
    <>
      <nav className="crumbs" aria-label="Навігація">
        <Link to="/">Головна</Link> / <Link to="/catalog">Каталог</Link> / <Link to={`/catalog?cat=${info.cat}`}>{catLabel(info.cat)}</Link> / <span>{info.title}</span>
      </nav>
      <div className="product">
        <div className="product-art" style={{ ["--tone" as string]: info.color }}><Art info={info} size={300} /></div>
        <div className="product-info">
          <h1>{info.title}</h1>
          <p className={product.in_stock ? "stock in" : "stock pre"}>
            {product.in_stock ? "В наявності" : "Під замовлення: виготовимо партію, відправимо за кілька днів"}
          </p>
          <p className="lead-sm">{info.blurb}</p>
          <p className="price">{money(product.price)}</p>
          <div className="buy">
            <div className="stepper">
              <button aria-label="Менше" onClick={() => setQty((q) => Math.max(1, q - 1))}>−</button>
              <input type="number" min={1} max={50} value={qty} aria-label="Кількість"
                     onChange={(e) => setQty(Math.min(50, Math.max(1, Number(e.target.value) || 1)))} />
              <button aria-label="Більше" onClick={() => setQty((q) => Math.min(50, q + 1))}>+</button>
            </div>
            <button onClick={() => add(product.sku, qty)}>Додати в кошик</button>
          </div>
          <dl className="facts">
            {info.facts.map((f) => { const [k, v] = f.split(": "); return <div key={f}><dt>{k}</dt><dd>{v}</dd></div>; })}
            <div><dt>Артикул</dt><dd>{product.sku}</dd></div>
          </dl>
          <details open><summary>Як користуватися</summary><p>{usage.how}</p></details>
          <details><summary>Зберігання</summary><p>{usage.store}</p></details>
          <details><summary>Доставка й оплата</summary>
            <p>Відправляємо Новою Поштою у відділення. Оплата в цьому демо тестова. <Link to="/delivery">Докладніше</Link></p></details>
        </div>
      </div>
      {related.length + more.length > 0 && (
        <section className="block">
          <h2>{related.length ? "Схожі товари" : "Вам також може підійти"}</h2>
          <div className="grid">{[...related, ...more].map((p) => <ProductCard key={p.sku} p={p} />)}</div>
        </section>
      )}
    </>
  );
}
