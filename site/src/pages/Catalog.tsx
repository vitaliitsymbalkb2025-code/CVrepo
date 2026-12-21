import { Link, useSearchParams } from "react-router-dom";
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
  const sort = (params.get("sort") && params.get("sort")! in SORTS ? params.get("sort") : "default") as Sort;

  const set = (k: string, v: string) => {
    const next = new URLSearchParams(params);
    if (v) next.set(k, v); else next.delete(k);
    setParams(next, { replace: true });
  };

  const base = (products ?? []).filter((p) => (!q || matches(p.sku, p.name, q)) && (!stock || p.in_stock));
  const counts = (id: Cat) => base.filter((p) => infoFor(p.sku, p.name).cat === id).length;
  const list = base
    .filter((p) => !cat || infoFor(p.sku, p.name).cat === cat)
    .sort((a, b) =>
      sort === "asc" ? a.price - b.price : sort === "desc" ? b.price - a.price
      : sort === "name" ? infoFor(a.sku, a.name).title.localeCompare(infoFor(b.sku, b.name).title, "uk") : 0);
  const title = cat ? CATEGORIES.find((c) => c.id === cat)!.label : "Каталог";

  return (
    <>
      <nav className="crumbs" aria-label="Навігація"><Link to="/">Головна</Link> / <span>{title}</span></nav>
      <h1>{q ? `Пошук: «${q}»` : title}</h1>
      <div className="catalog">
        <aside className="filters" aria-label="Фільтри">
          <label className="field">Пошук у каталозі
            <input type="search" value={q} maxLength={60} placeholder="Назва, відтінок, артикул"
                   onChange={(e) => set("q", e.target.value)} />
          </label>
          <fieldset>
            <legend>Категорія</legend>
            <ul className="chips">
              <li><button className={!cat ? "chip on" : "chip"} aria-pressed={!cat} onClick={() => set("cat", "")}>Усі <i>{base.length}</i></button></li>
              {CATEGORIES.map((c) => (
                <li key={c.id}><button className={cat === c.id ? "chip on" : "chip"} aria-pressed={cat === c.id}
                                       onClick={() => set("cat", c.id)}>{c.label} <i>{counts(c.id)}</i></button></li>
              ))}
            </ul>
          </fieldset>
          <label className="check"><input type="checkbox" checked={stock} onChange={(e) => set("stock", e.target.checked ? "1" : "")} /> Лише в наявності</label>
          <label className="field">Сортування
            <select value={sort} onChange={(e) => set("sort", e.target.value === "default" ? "" : e.target.value)}>
              {Object.entries(SORTS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
        </aside>
        <section aria-live="polite">
          {error && <p className="error">Не вдалося завантажити каталог. Оновіть сторінку.</p>}
          {!products && !error && <p className="muted">Завантаження…</p>}
          {products && <p className="muted count">Знайдено: {list.length}</p>}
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
