import { useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { money } from "../api";
import { Art } from "../Art";
import { useCart } from "../cart";
import { infoFor, lighten } from "../content";
import { useProducts } from "../data";
import { IconClose } from "./Icons";

/** Slide-over mini cart: opens after "У кошик", closes on Esc or a click outside. */
export function CartDrawer() {
  const { drawer, setDrawer, lines, setQty, remove } = useCart();
  const { products } = useProducts();
  const closeBtn = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!drawer) return;
    closeBtn.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setDrawer(false);
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [drawer, setDrawer]);

  const rows = lines.flatMap((l) => { const p = products?.find((x) => x.sku === l.sku); return p ? [{ ...l, p }] : []; });
  const total = rows.reduce((s, r) => s + r.qty * r.p.price, 0);

  return (
    <div className={"drawer-wrap" + (drawer ? " open" : "")} aria-hidden={!drawer}>
      <div className="scrim" onClick={() => setDrawer(false)} />
      <aside className="drawer" role="dialog" aria-modal="true" aria-label="Кошик" {...(!drawer && { inert: "" })}>
        <header>
          <h2>Кошик</h2>
          <button ref={closeBtn} className="icon-btn" onClick={() => setDrawer(false)} aria-label="Закрити кошик"><IconClose /></button>
        </header>
        {rows.length === 0 ? (
          <div className="drawer-empty">
            <p><b>Тут поки порожньо.</b></p>
            <p className="muted">Оберіть мастику чи барвник, і вони з'являться тут.</p>
            <Link to="/catalog" className="btn" onClick={() => setDrawer(false)}>Відкрити каталог</Link>
          </div>
        ) : (
          <>
            <ul className="drawer-lines">
              {rows.map(({ sku, qty, p }) => {
                const info = infoFor(sku, p.name);
                return (
                  <li key={sku}>
                    <span className="thumb" style={{ ["--tone" as string]: lighten(info.color, 0.55) }}><Art info={info} size={52} label={false} /></span>
                    <div>
                      <Link to={`/product/${sku}`} onClick={() => setDrawer(false)}>{info.title}</Link>
                      <small>{money(p.price)} · {info.weight}</small>
                      <div className="qty">
                        <button aria-label="Менше" onClick={() => (qty > 1 ? setQty(sku, qty - 1) : remove(sku))}>−</button>
                        <span aria-live="polite">{qty}</span>
                        <button aria-label="Більше" onClick={() => setQty(sku, qty + 1)}>+</button>
                      </div>
                    </div>
                    <div className="right">
                      <strong>{money(qty * p.price)}</strong>
                      <button className="link" onClick={() => remove(sku)}>Прибрати</button>
                    </div>
                  </li>
                );
              })}
            </ul>
            <footer>
              <p className="row"><span>Разом</span><strong>{money(total)}</strong></p>
              <p className="muted small">Доставку Новою Поштою оплачує отримувач у відділенні.</p>
              <Link to="/checkout" className="btn block-btn" onClick={() => setDrawer(false)}>Оформити замовлення</Link>
              <Link to="/cart" className="btn ghost block-btn" onClick={() => setDrawer(false)}>Відкрити кошик</Link>
            </footer>
          </>
        )}
      </aside>
    </div>
  );
}
