import { useState } from "react";
import { Link } from "react-router-dom";
import { Art } from "../Art";
import { ProductCard } from "../components/ProductCard";
import { Fan } from "../components/Fan";
import { CATEGORIES, infoFor } from "../content";
import { useProducts } from "../data";

export default function Home() {
  const { products, error } = useProducts();
  const [tone, setTone] = useState("#b3b1ee");
  const picks = products?.filter((p) => p.in_stock).slice(0, 4) ?? [];

  return (
    <>
      <section className="hero" style={{ ["--tone" as string]: tone }}>
        <div className="hero-text">
          <h1>Колір, який ліпиться</h1>
          <p className="lead">
            Aurora: пастельні мастики, гелеві й сухі барвники та цукрова пудра для тих, хто робить торти руками.
          </p>
          <div className="actions">
            <Link to="/catalog" className="btn">Відкрити каталог</Link>
            <Link to="/delivery" className="btn ghost">Доставка й оплата</Link>
          </div>
        </div>
        {products && <Fan products={products} onTone={setTone} />}
        {error && <p className="error">Не вдалося завантажити каталог.</p>}
      </section>

      <section className="block">
        <h2>Що вам потрібно</h2>
        <div className="cats">
          {CATEGORIES.map((c) => {
            const items = products?.filter((p) => infoFor(p.sku, p.name).cat === c.id) ?? [];
            const sample = items[0] && infoFor(items[0].sku, items[0].name);
            return (
              <Link key={c.id} to={`/catalog?cat=${c.id}`} className={`cat cat-${c.id}`} style={{ ["--tone" as string]: sample?.color }}>
                <span className="cat-art">{sample && <Art info={sample} size={110} />}</span>
                <span className="cat-name">{c.label}</span>
                <span className="cat-note">{c.blurb}</span>
                <span className="cat-count">{items.length} {items.length === 1 ? "товар" : "товарів"}</span>
              </Link>
            );
          })}
        </div>
      </section>

      {picks.length > 0 && (
        <section className="block">
          <div className="head-row"><h2>Товари в наявності</h2><Link to="/catalog?stock=1">Усі в наявності</Link></div>
          <div className="grid">{picks.map((p) => <ProductCard key={p.sku} p={p} />)}</div>
        </section>
      )}

      <section className="block how">
        <h2>Як це працює</h2>
        <ol>
          <li><b>Оберіть</b><span>Знайдіть потрібне через пошук або категорії й додайте в кошик.</span></li>
          <li><b>Вкажіть доставку</b><span>Місто й відділення Нової Пошти підказуються під час введення.</span></li>
          <li><b>Оплатіть</b><span>У цьому демо оплата тестова: гроші не списуються.</span></li>
          <li><b>Стежте за замовленням</b><span>На сторінці замовлення видно статус, ТТН і де зараз посилка.</span></li>
        </ol>
      </section>
    </>
  );
}
