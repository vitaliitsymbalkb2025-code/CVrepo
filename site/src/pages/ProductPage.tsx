import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, money, type Product } from "../api";
import { Art } from "../Art";
import { useCart } from "../cart";
import { infoFor } from "../content";

export default function ProductPage() {
  const { sku = "" } = useParams();
  const [product, setProduct] = useState<Product | null | undefined>(undefined);
  const [qty, setQty] = useState(1);
  const { add } = useCart();
  const navigate = useNavigate();

  useEffect(() => {
    api.products().then((all) => setProduct(all.find((p) => p.sku === sku) ?? null)).catch(() => setProduct(null));
  }, [sku]);

  if (product === undefined) return <p className="muted">Завантаження…</p>;
  if (product === null) return <p className="center">Товар не знайдено. <Link to="/">До каталогу</Link></p>;
  const info = infoFor(product.sku, product.name);

  return (
    <div className="product">
      <div className="art big"><Art info={info} size={280} /></div>
      <div>
        <p><Link to="/">← Каталог</Link></p>
        <h1>{info.title}</h1>
        <p className={product.in_stock ? "tag ok" : "tag pre"}>
          {product.in_stock ? "В наявності" : "Під замовлення: виготовимо партію під ваше замовлення"}
        </p>
        <p>{info.blurb}</p>
        <ul>{info.facts.map((f) => <li key={f}>{f}</li>)}</ul>
        <p className="price">{money(product.price)}</p>
        <div className="row left">
          <input type="number" min={1} max={50} value={qty} aria-label="Кількість"
                 onChange={(e) => setQty(Math.min(50, Math.max(1, Number(e.target.value) || 1)))} />
          <button onClick={() => { add(product.sku, qty); navigate("/cart"); }}>У кошик</button>
        </div>
      </div>
    </div>
  );
}
