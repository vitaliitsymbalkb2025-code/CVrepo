import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, money, type Product } from "../api";
import { Art } from "../Art";
import { useCart } from "../cart";
import { infoFor } from "../content";

export default function Home() {
  const [products, setProducts] = useState<Product[] | null>(null);
  const [error, setError] = useState("");
  const { add } = useCart();

  useEffect(() => {
    api.products().then(setProducts).catch((e) => setError(e.message));
  }, []);

  return (
    <>
      <section className="hero">
        <h1>Aurora</h1>
        <p>Нова лінійка пастельних мастик і барвників для кондитерів. Колір, який ліпиться.</p>
        <small>Демонстраційний магазин: оплата тестова, гроші не списуються.</small>
      </section>
      <section>
        <h2>Каталог</h2>
        {error && <p className="error">{error}</p>}
        {!products && !error && <p className="muted">Завантаження…</p>}
        <div className="grid">
          {products?.map((p) => {
            const info = infoFor(p.sku, p.name);
            return (
              <article key={p.sku} className="card">
                <Link to={`/product/${p.sku}`} className="art"><Art info={info} /></Link>
                <h3><Link to={`/product/${p.sku}`}>{info.title}</Link></h3>
                <p className={p.in_stock ? "tag ok" : "tag pre"}>{p.in_stock ? "В наявності" : "Під замовлення"}</p>
                <div className="row">
                  <strong>{money(p.price)}</strong>
                  <button onClick={() => add(p.sku)}>У кошик</button>
                </div>
              </article>
            );
          })}
        </div>
      </section>
    </>
  );
}
