import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useProducts } from "../data";
import { infoFor, matches } from "../content";

/** Header search with live suggestions. Enter opens the catalog filtered by the query. */
export function SearchBox() {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const { products } = useProducts();
  const navigate = useNavigate();
  const box = useRef<HTMLFormElement>(null);

  const hits = q.trim().length >= 2 && products ? products.filter((p) => matches(p.sku, p.name, q)).slice(0, 5) : [];

  useEffect(() => {
    const close = (e: MouseEvent) => !box.current?.contains(e.target as Node) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  function submit(e: FormEvent) {
    e.preventDefault();
    setOpen(false);
    if (active >= 0 && hits[active]) navigate(`/product/${hits[active].sku}`);
    else if (q.trim()) navigate(`/catalog?q=${encodeURIComponent(q.trim())}`);
  }
  function onKey(e: KeyboardEvent) {
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(hits.length - 1, a + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(-1, a - 1)); }
    else if (e.key === "Escape") setOpen(false);
  }

  return (
    <form className="search" role="search" onSubmit={submit} ref={box}>
      <input
        type="search" value={q} placeholder="Пошук: рожева, гель, пудра…" aria-label="Пошук по каталогу" maxLength={60}
        role="combobox" aria-expanded={open && hits.length > 0} aria-controls="search-list" aria-autocomplete="list"
        onChange={(e) => { setQ(e.target.value); setOpen(true); setActive(-1); }} onFocus={() => setOpen(true)} onKeyDown={onKey}
      />
      {open && q.trim().length >= 2 && (
        <ul id="search-list" role="listbox" className="suggest">
          {hits.map((p, i) => (
            <li key={p.sku} role="option" aria-selected={i === active}
                className={i === active ? "on" : ""}
                onMouseDown={() => { setOpen(false); navigate(`/product/${p.sku}`); }}>
              <span className="dot" style={{ background: infoFor(p.sku, p.name).color }} />
              {infoFor(p.sku, p.name).title}
            </li>
          ))}
          {hits.length === 0 && <li className="none">Нічого не знайдено. Спробуйте «мастика» або «пудра».</li>}
        </ul>
      )}
    </form>
  );
}
