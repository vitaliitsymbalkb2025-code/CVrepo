import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { money } from "../api";
import { Art, Swatch } from "../Art";
import { useCart } from "../cart";
import { IconBox, IconShield, IconTruck } from "../components/Icons";
import { ProductCard } from "../components/ProductCard";
import { Stars } from "../components/Stars";
import { WishButton } from "../components/WishButton";
import { catLabel, hash, infoFor, lighten, USAGE } from "../content";
import { useProducts } from "../data";
import { recent } from "../memory";

const REVIEWS = [
  ["Марина, Київ", "Колір точно як на малюнку, мастика не липне й не сохне, поки ліплю."],
  ["Олена, Львів", "Беру вже втретє. Відтінки між собою поєднуються, підбирати не довелося."],
  ["Андрій, Харків", "Для першого торта було легко: розкачується тонко й не рветься на краях."],
  ["Софія, Одеса", "Упаковка щільна, нічого не просипалося дорогою."],
];
const TABS = ["Опис", "Як користуватися", "Зберігання", "Відгуки"] as const;

export default function ProductPage() {
  const { sku = "" } = useParams();
  const { products, error } = useProducts();
  const [qty, setQty] = useState(1);
  const [view, setView] = useState<"pack" | "swatch">("pack");
  const [tab, setTab] = useState<(typeof TABS)[number]>("Опис");
  const { add } = useCart();

  useEffect(() => { setQty(1); setView("pack"); setTab("Опис"); recent.push(sku); }, [sku]);

  if (error) return <p className="error center">Не вдалося завантажити товар.</p>;
  if (!products) return <div className="product"><div className="skeleton gallery-main" aria-hidden /><div className="skeleton tall" aria-hidden /></div>;
  const product = products.find((p) => p.sku === sku);
  if (!product) return <div className="empty center"><h1>Такого товару немає</h1><Link to="/catalog" className="btn">Відкрити каталог</Link></div>;

  const info = infoFor(product.sku, product.name);
  const usage = USAGE[info.cat];
  const siblings = products.filter((p) => infoFor(p.sku, p.name).cat === info.cat);
  const related = products.filter((p) => p.sku !== sku && infoFor(p.sku, p.name).cat !== info.cat).slice(0, 4);
  const tone = lighten(info.color, 0.55);
  const reviews = [...REVIEWS].sort((a, b) => hash(sku + a[0]) - hash(sku + b[0])).slice(0, 3);

  return (
    <>
      <nav className="crumbs" aria-label="Навігація">
        <Link to="/">Головна</Link><Link to="/catalog">Каталог</Link><Link to={`/catalog?cat=${info.cat}`}>{catLabel(info.cat)}</Link><span>{info.short}</span>
      </nav>
      <div className="product">
        <div className="gallery">
          <div className="gallery-main" style={{ ["--tone" as string]: tone }}>
            {view === "pack" ? <Art info={info} size={380} /> : <Swatch info={info} size={430} />}
            <WishButton sku={product.sku} title={info.title} />
            <span className="chip-code">{info.code}</span>
          </div>
          <div className="thumbs" role="group" aria-label="Фото товару">
            <button className={view === "pack" ? "on" : ""} aria-pressed={view === "pack"} aria-label="Упаковка" onClick={() => setView("pack")} style={{ ["--tone" as string]: tone }}><Art info={info} size={54} label={false} /></button>
            <button className={view === "swatch" ? "on" : ""} aria-pressed={view === "swatch"} aria-label="Відтінок крупно" onClick={() => setView("swatch")} style={{ ["--tone" as string]: tone }}><Swatch info={info} size={64} /></button>
          </div>
        </div>

        <div className="buybox">
          <p className="card-cat">{catLabel(info.cat)} · {info.weight}</p>
          <h1>{info.title}</h1>
          <div className="meta-row"><Stars sku={sku} /><span className="muted">Артикул {product.sku}</span></div>
          <p className="price">{money(product.price)}</p>
          <p className={product.in_stock ? "stock in" : "stock pre"}>
            {product.in_stock ? "В наявності, відправимо після підтвердження" : "Під замовлення: виготовимо партію, відправимо за кілька днів"}
          </p>
          {siblings.length > 1 && (
            <div className="variants">
              <p className="label">Інші відтінки: {info.colorName}</p>
              <div className="dots">
                {siblings.map((s) => {
                  const x = infoFor(s.sku, s.name);
                  return <Link key={s.sku} to={`/product/${s.sku}`} className={"dotbtn" + (s.sku === sku ? " on" : "")} style={{ background: x.color }}
                               aria-label={x.title} aria-current={s.sku === sku} title={x.colorName} />;
                })}
              </div>
            </div>
          )}
          <div className="buy">
            <div className="stepper">
              <button aria-label="Менше" onClick={() => setQty((q) => Math.max(1, q - 1))}>−</button>
              <input type="number" min={1} max={50} value={qty} aria-label="Кількість"
                     onChange={(e) => setQty(Math.min(50, Math.max(1, Number(e.target.value) || 1)))} />
              <button aria-label="Більше" onClick={() => setQty((q) => Math.min(50, q + 1))}>+</button>
            </div>
            <button className="grow" onClick={() => add(product.sku, qty)}>Додати в кошик · {money(product.price * qty)}</button>
          </div>
          <ul className="assure">
            <li><IconTruck /> Нова Пошта у відділення, оплачує отримувач</li>
            <li><IconShield /> Тестова оплата, кошти не списуються</li>
            <li><IconBox /> Статус і ТТН на сторінці замовлення</li>
          </ul>
        </div>
      </div>

      <section className="tabs-block">
        <div role="tablist" aria-label="Про товар" className="tablist">
          {TABS.map((t) => (
            <button key={t} role="tab" id={`tab-${t}`} aria-selected={tab === t} aria-controls="tabpanel" className={tab === t ? "on" : ""} onClick={() => setTab(t)}>{t}</button>
          ))}
        </div>
        <div role="tabpanel" id="tabpanel" aria-labelledby={`tab-${tab}`} className="tabpanel">
          {tab === "Опис" && (
            <>
              <p className="lead-sm">{info.blurb}</p>
              <dl className="facts">
                {info.facts.map((f) => { const [k, v] = f.split(": "); return <div key={f}><dt>{k}</dt><dd>{v}</dd></div>; })}
                <div><dt>Код відтінку</dt><dd>{info.code}</dd></div>
                <div><dt>Артикул</dt><dd>{product.sku}</dd></div>
              </dl>
            </>
          )}
          {tab === "Як користуватися" && <p className="lead-sm">{usage.how}</p>}
          {tab === "Зберігання" && <p className="lead-sm">{usage.store}</p>}
          {tab === "Відгуки" && (
            <>
              <p className="muted small">Демо-відгуки: вигадані для концепту, справжніх покупців на цьому сайті немає.</p>
              <ul className="reviews">
                {reviews.map(([who, text]) => <li key={who}><b>{who}</b><p>{text}</p></li>)}
              </ul>
            </>
          )}
        </div>
      </section>

      {related.length > 0 && (
        <section className="block">
          <h2>З цим беруть</h2>
          <div className="grid">{related.map((p) => <ProductCard key={p.sku} p={p} />)}</div>
        </section>
      )}

      <div className="sticky-buy" aria-hidden={false}>
        <span><b>{info.short}</b> · {money(product.price)}</span>
        <button onClick={() => add(product.sku, qty)}>У кошик</button>
      </div>
    </>
  );
}
