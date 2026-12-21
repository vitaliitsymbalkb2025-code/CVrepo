import { Link } from "react-router-dom";
import { money, type Product } from "../api";
import { Art } from "../Art";
import { useCart } from "../cart";
import { catLabel, infoFor } from "../content";

export function ProductCard({ p }: { p: Product }) {
  const info = infoFor(p.sku, p.name);
  const { add } = useCart();
  return (
    <article className="card">
      <Link to={`/product/${p.sku}`} className="card-art" style={{ ["--tone" as string]: info.color }} aria-label={info.title}>
        <Art info={info} size={150} />
      </Link>
      <div className="card-body">
        <p className="card-cat">{catLabel(info.cat)}</p>
        <h3><Link to={`/product/${p.sku}`}>{info.title}</Link></h3>
        <p className={p.in_stock ? "stock in" : "stock pre"}>{p.in_stock ? "В наявності" : "Під замовлення"}</p>
        <div className="card-foot">
          <strong className="price-sm">{money(p.price)}</strong>
          <button onClick={() => add(p.sku)} aria-label={`Додати в кошик: ${info.title}`}>У кошик</button>
        </div>
      </div>
    </article>
  );
}
