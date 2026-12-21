import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { money } from "../api";
import { Art } from "../Art";
import { ProductCard } from "../components/ProductCard";
import { IconBox, IconShield, IconTruck } from "../components/Icons";
import { CATEGORIES, infoFor, lighten, mix } from "../content";
import { useProducts } from "../data";
import { recent } from "../memory";

export default function Home() {
  const { products, error } = useProducts();
  const [sel, setSel] = useState(0);

  // One chip per colour: the "colour deck" in the hero
  const deck = useMemo(
    () => (products ?? []).filter((p, i, all) => all.findIndex((q) => infoFor(q.sku, q.name).color === infoFor(p.sku, p.name).color) === i).slice(0, 8),
    [products],
  );
  const cur = deck[Math.min(sel, Math.max(deck.length - 1, 0))];
  const info = cur && infoFor(cur.sku, cur.name);
  const tone = lighten(info?.color ?? "#b3b1ee", 0.5);
  const picks = products?.filter((p) => p.in_stock).slice(0, 4) ?? [];
  const seen = recent.list().flatMap((s) => products?.find((p) => p.sku === s) ?? []).slice(0, 4);

  return (
    <>
      <section className="hero" style={{ ["--tone" as string]: tone }}>
        <div className="hero-text">
          <p className="hero-kicker">Пастельні мастики, барвники й пудра</p>
          <h1>Колір, який ліпиться</h1>
          <p className="lead">Одна лінійка, де відтінки мастики, гелю й сухого барвника збігаються між собою. Вибирайте колір, а не метод.</p>
          <div className="actions">
            <Link to="/catalog" className="btn">Відкрити каталог</Link>
            <Link to="/catalog?stock=1" className="btn ghost">Лише в наявності</Link>
          </div>
        </div>

        <div className="hero-stage">
          {cur && info ? (
            <>
              <div className="hero-pack" key={cur.sku}><Art info={info} size={330} /></div>
              <p className="hero-name" aria-live="polite">
                <span>{info.code}</span> {info.colorName}
                <Link to={`/product/${cur.sku}`}>{info.title}, {money(cur.price)}</Link>
              </p>
            </>
          ) : (
            <div className="hero-pack skeleton" aria-hidden />
          )}
        </div>

        <div className="deck" role="group" aria-label="Відтінки лінійки">
          {deck.map((p, i) => {
            const x = infoFor(p.sku, p.name);
            return (
              <button key={p.sku} className={"chip-card" + (i === sel ? " on" : "")} aria-pressed={i === sel}
                      aria-label={`Відтінок: ${x.colorName}`} style={{ background: x.color }}
                      onClick={() => setSel(i)} onMouseEnter={() => setSel(i)} onFocus={() => setSel(i)}>
                <span>{x.code}</span>
              </button>
            );
          })}
        </div>
        {error && <p className="error">Не вдалося завантажити каталог.</p>}
      </section>

      <ul className="perks">
        <li><IconTruck /><span><b>Нова Пошта</b> у відділення, з ТТН і трекінгом</span></li>
        <li><IconShield /><span><b>Тестова оплата</b> без списання коштів</span></li>
        <li><IconBox /><span><b>Статус на сторінці</b> від «Прийнято» до «Доставлено»</span></li>
      </ul>

      <section className="block">
        <div className="head-row"><h2>Що ви печете сьогодні</h2></div>
        <div className="cats">
          {CATEGORIES.map((c) => {
            const items = products?.filter((p) => infoFor(p.sku, p.name).cat === c.id) ?? [];
            const sample = items.find((p) => p.in_stock) ?? items[0];
            const x = sample && infoFor(sample.sku, sample.name);
            return (
              <Link key={c.id} to={`/catalog?cat=${c.id}`} className={`cat cat-${c.id}`}
                    style={{ ["--tone" as string]: x ? lighten(x.color, 0.5) : "#e8e6f5" }}>
                <span className="cat-art">{x && <Art info={x} size={150} />}</span>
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
          <div className="head-row"><h2>В наявності зараз</h2><Link to="/catalog?stock=1">Усі в наявності</Link></div>
          <div className="grid">{picks.map((p) => <ProductCard key={p.sku} p={p} />)}</div>
        </section>
      )}

      {products && <Mixer products={products.map((p) => infoFor(p.sku, p.name))} />}

      {seen.length > 0 && (
        <section className="block">
          <h2>Ви дивилися</h2>
          <div className="grid">{seen.map((p) => <ProductCard key={p.sku} p={p} />)}</div>
        </section>
      )}

      <section className="block how">
        <h2>Від кошика до дверей</h2>
        <ol>
          <li><b>Оберіть</b><span>Знайдіть потрібне через пошук або категорії й додайте в кошик.</span></li>
          <li><b>Вкажіть доставку</b><span>Місто й відділення Нової Пошти підказуються під час введення.</span></li>
          <li><b>Оплатіть</b><span>У цьому демо оплата тестова: гроші не списуються.</span></li>
          <li><b>Стежте</b><span>На сторінці замовлення видно статус, ТТН і де зараз посилка.</span></li>
        </ol>
      </section>
    </>
  );
}

/** Colour lab: blend two shades of the line and see roughly what the mix gives. The one playful tool on the site. */
function Mixer({ products }: { products: ReturnType<typeof infoFor>[] }) {
  const shades = products.filter((p, i, all) => all.findIndex((q) => q.color === p.color) === i && p.colorName !== "білий");
  const [a, setA] = useState(0);
  const [b, setB] = useState(Math.min(2, shades.length - 1));
  const [t, setT] = useState(50);
  if (shades.length < 2) return null;
  const out = mix(shades[a].color, shades[b].color, t / 100);
  return (
    <section className="block lab">
      <div className="lab-copy">
        <h2>Лабораторія кольору</h2>
        <p>Не впевнені, який відтінок вийде? Змішайте два кольори лінійки й подивіться на орієнтовний результат. Реальний колір залежить від основи й часу: гель темнішає за 10–15 хвилин.</p>
      </div>
      <div className="lab-tool">
        <fieldset>
          <legend>Колір А</legend>
          <div className="dots">
            {shades.map((s, i) => (
              <button key={s.code + "a"} className={"dotbtn" + (i === a ? " on" : "")} style={{ background: s.color }}
                      aria-pressed={i === a} aria-label={`Колір А: ${s.colorName}`} onClick={() => setA(i)} />
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend>Колір Б</legend>
          <div className="dots">
            {shades.map((s, i) => (
              <button key={s.code + "b"} className={"dotbtn" + (i === b ? " on" : "")} style={{ background: s.color }}
                      aria-pressed={i === b} aria-label={`Колір Б: ${s.colorName}`} onClick={() => setB(i)} />
            ))}
          </div>
        </fieldset>
        <label className="range">Пропорція Б: {t}%
          <input type="range" min={0} max={100} step={5} value={t} onChange={(e) => setT(Number(e.target.value))} />
        </label>
        <div className="lab-out" style={{ background: out }} role="img" aria-label={`Результат змішування ${out}`}>
          <span>{shades[a].colorName} + {shades[b].colorName}</span>
          <b>{out.toUpperCase()}</b>
        </div>
      </div>
    </section>
  );
}
