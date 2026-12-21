import { Link, useSearchParams } from "react-router-dom";
import { money } from "../api";
import { ProductCard } from "../components/ProductCard";
import { CATEGORIES, infoFor, matches, type Cat } from "../content";
import { useProducts } from "../data";

const SORTS = { default: "За замовчуванням", asc: "Спершу дешевші", desc: "Спершу дорожчі", name: "За назвою" } as const;
type Sort = keyof typeof SORTS;

export default function Catalog() {
  const [params, setParams] = useSearchParams();
  const { products, error } = useProducts();
  const q = params.get("q") ?? "";
  const cat = (CATEGORIES.some((c) => c.id === params.get("cat")) ? params.get("cat") : "") as Cat | "";
  const stock = params.get("stock") === "1";
  const color = params.get("color") ?? "";
  const max = Number(params.get("max")) || 0;
  const sort = (params.get("sort") && params.get("sort")! in SORTS ? params.get("sort") : "default") as Sort;

  const set = (k: string, v: string) => {
    const next = new URLSearchParams(params);
    if (v) next.set(k, v); else next.delete(k);
    setParams(next, { replace: true });
  };

  const all = products ?? [];
  const priceTop = Math.ceil(Math.max(0, ...all.map((p) => p.price)) / 10) * 10;
  const colours = [...new Map(all.map((p) => { const i = infoFor(p.sku, p.name); return [i.colorName, i.color] as const; })).entries()];

  const base = all.filter((p) => (!q || matches(p.sku, p.name, q)) && (!stock || p.in_stock) && (!max || p.price <= max)
    && (!color || infoFor(p.sku, p.name).colorName === color));
  const counts = (id: Cat) => base.filter((p) => infoFor(p.sku, p.name).cat === id).length;
  const list = base
    .filter((p) => !cat || infoFor(p.sku, p.name).cat === cat)
    .sort((a, b) =>
      sort === "asc" ? a.price - b.price : sort === "desc" ? b.price - a.price
      : sort === "name" ? infoFor(a.sku, a.name).title.localeCompare(infoFor(b.sku, b.name).title, "uk") : 0);
  const title = cat ? CATEGORIES.find((c) => c.id === cat)!.label : "Каталог";
  const active = [
    q && { k: "q", label: `«${q}»` }, cat && { k: "cat", label: title }, color && { k: "color", label: color },
    stock && { k: "stock", label: "В наявності" }, max > 0 && { k: "max", label: `до ${money(max)}` },
  ].filter(Boolean) as { k: string; label: string }[];

  return (
    <>
      <nav className="crumbs" aria-label="Навігація"><Link to="/">Головна</Link><span>{title}</span></nav>
      <div className="page-head">
        <h1>{q ? `Пошук: «${q}»` : title}</h1>
        {products && <p className="muted">{list.length} {list.length === 1 ? "товар" : "товарів"}</p>}
      </div>
      <div className="catalog">
        <aside className="filters" aria-label="Фільтри">
          <label className="field">Пошук у каталозі
            <input type="search" value={q} maxLength={60} placeholder="Назва, відтінок, артикул" onChange={(e) => set("q", e.target.value)} />
          </label>
          <fieldset>
            <legend>Категорія</legend>
            <ul className="chips">
              <li><button className={!cat ? "chip on" : "chip"} aria-pressed={!cat} onClick={() => set("cat", "")}>Усі <i>{base.length}</i></button></li>
              {CATEGORIES.map((c) => (
                <li key={c.id}><button className={cat === c.id ? "chip on" : "chip"} aria-pressed={cat === c.id} onClick={() => set("cat", c.id)}>{c.label} <i>{counts(c.id)}</i></button></li>
              ))}
            </ul>
          </fieldset>
          <fieldset>
            <legend>Відтінок</legend>
            <div className="dots">
              {colours.map(([name, hex]) => (
                <button key={name} className={"dotbtn" + (color === name ? " on" : "")} style={{ background: hex }}
                        aria-pressed={color === name} aria-label={name} title={name} onClick={() => set("color", color === name ? "" : name)} />
              ))}
            </div>
          </fieldset>
          {priceTop > 0 && (
            <label className="range">Ціна: {max ? `до ${money(max)}` : "будь-яка"}
              <input type="range" min={50} max={priceTop} step={10} value={max || priceTop}
                     onChange={(e) => set("max", Number(e.target.value) >= priceTop ? "" : e.target.value)} />
            </label>
          )}
          <label className="check"><input type="checkbox" checked={stock} onChange={(e) => set("stock", e.target.checked ? "1" : "")} /> Лише в наявності</label>
        </aside>
        <section aria-live="polite">
          <div className="toolbar">
            <ul className="active-filters">
              {active.map((a) => <li key={a.k}><button className="pill" onClick={() => set(a.k, "")} aria-label={`Зняти фільтр: ${a.label}`}>{a.label} ×</button></li>)}
            </ul>
            <label className="field inline">Сортування
              <select value={sort} onChange={(e) => set("sort", e.target.value === "default" ? "" : e.target.value)}>
                {Object.entries(SORTS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </label>
          </div>
          {error && <p className="error">Не вдалося завантажити каталог. Оновіть сторінку.</p>}
          {!products && !error && <div className="grid">{[0, 1, 2].map((i) => <div key={i} className="card skeleton tall" aria-hidden />)}</div>}
          {products && list.length === 0 && (
            <div className="empty">
              <p><b>Нічого не знайдено.</b> Спробуйте коротше слово, наприклад «мастик» або «рожев», чи зніміть фільтри.</p>
              <button className="ghost" onClick={() => setParams({}, { replace: true })}>Скинути фільтри</button>
            </div>
          )}
          <div className="grid">{list.map((p) => <ProductCard key={p.sku} p={p} />)}</div>
        </section>
      </div>
    </>
  );
}
