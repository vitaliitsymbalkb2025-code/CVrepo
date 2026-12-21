import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { type Product } from "../api";
import { infoFor } from "../content";

/** Colour fan: the shade card every confectioner knows. Pick a blade and the page tint follows. */
export function Fan({ products, onTone }: { products: Product[]; onTone: (c: string) => void }) {
  const blades = products.filter((p, i, all) => all.findIndex((q) => infoFor(q.sku, q.name).color === infoFor(p.sku, p.name).color) === i).slice(0, 9);
  const [sel, setSel] = useState(Math.floor(blades.length / 2));
  const step = 11;
  const mid = (blades.length - 1) / 2;
  const cur = blades[sel];
  const curColor = cur ? infoFor(cur.sku, cur.name).color : null;
  useEffect(() => { if (curColor) onTone(curColor); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const curInfo = cur ? infoFor(cur.sku, cur.name) : null;

  return (
    <div className="fan-wrap">
      <div className="fan" role="group" aria-label="Відтінки лінійки">
        {blades.map((p, i) => {
          const info = infoFor(p.sku, p.name);
          const angle = (i - mid) * step;
          return (
            <button
              key={p.sku} className={"blade" + (i === sel ? " sel" : "")} aria-pressed={i === sel}
              aria-label={`Відтінок: ${info.colorName}`}
              style={{ background: info.color, ["--a" as string]: `${angle}deg` }}
              onClick={() => { setSel(i); onTone(info.color); }}
              onMouseEnter={() => { setSel(i); onTone(info.color); }}
              onFocus={() => { setSel(i); onTone(info.color); }}
            />
          );
        })}
        <span className="fan-pin" aria-hidden />
      </div>
      {cur && curInfo && (
        <p className="fan-label" aria-live="polite">
          <span>{curInfo.colorName}</span>
          <Link to={`/product/${cur.sku}`}>{curInfo.title}</Link>
        </p>
      )}
    </div>
  );
}
