import { Link } from "react-router-dom";
import { ProductCard } from "../components/ProductCard";
import { useProducts } from "../data";
import { useWish } from "../wish";

export default function Wishlist() {
  const { skus } = useWish();
  const { products } = useProducts();
  const list = skus.flatMap((s) => products?.find((p) => p.sku === s) ?? []);
  return (
    <>
      <div className="page-head"><h1>Список бажань</h1></div>
      {products && list.length === 0 ? (
        <div className="empty center">
          <p><b>Ви ще нічого не зберегли.</b></p>
          <p className="muted">Натисніть серце на картці товару, і він з'явиться тут.</p>
          <Link to="/catalog" className="btn">Відкрити каталог</Link>
        </div>
      ) : (
        <div className="grid">{list.map((p) => <ProductCard key={p.sku} p={p} />)}</div>
      )}
    </>
  );
}
