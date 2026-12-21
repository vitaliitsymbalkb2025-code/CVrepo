import { Link } from "react-router-dom";
import { money, type Product } from "../api";
import { Art } from "../Art";
import { useCart } from "../cart";
import { catLabel, infoFor, lighten } from "../content";
import { IconPlus } from "./Icons";
import { Stars } from "./Stars";
import { WishButton } from "./WishButton";

export function ProductCard({ p }: { p: Product }) {
  const info = infoFor(p.sku, p.name);
  const { add } = useCart();
  return (
    <article className="card">
      <div className="card-art" style={{ ["--tone" as string]: lighten(info.color, 0.55) }}>
        <Link to={`/product/${p.sku}`} aria-label={info.title} tabIndex={-1}><Art info={info} size={170} /></Link>
        {!p.in_stock && <span className="tag">Під замовлення</span>}
        <WishButton sku={p.sku} title={info.title} />
        <span className="chip-code">{info.code}</span>
      </div>
      <div className="card-body">
        <p className="card-cat">{catLabel(info.cat)} · {info.weight}</p>
        <h3><Link to={`/product/${p.sku}`}>{info.title}</Link></h3>
        <Stars sku={p.sku} />
        <div className="card-foot">
          <strong className="price-sm">{money(p.price)}</strong>
          <button className="add" onClick={() => add(p.sku)} aria-label={`Додати в кошик: ${info.title}`}>
            <IconPlus /> У кошик
          </button>
        </div>
      </div>
    </article>
  );
}
