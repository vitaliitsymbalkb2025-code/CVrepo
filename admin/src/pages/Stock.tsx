import { Product, RawMaterial } from "../api";
import { money, num, useList } from "./hooks";

export default function Stock() {
  const raw = useList<RawMaterial[]>("/raw-materials?limit=200");
  const prod = useList<Product[]>("/products?limit=200");
  const error = raw.error || prod.error;

  return (
    <>
      <h2>Сировина</h2>
      {error && <p className="error">{error}</p>}
      <table>
        <thead><tr><th>Назва</th><th className="n">Залишок</th><th className="n">Мін. запас</th><th className="n">Ціна</th><th /></tr></thead>
        <tbody>
          {raw.data?.map((m) => {
            const low = Number(m.stock_qty) < Number(m.min_stock);
            return (
              <tr key={m.id} className={low ? "low" : ""}>
                <td>{m.name}</td>
                <td className="n">{num(m.stock_qty)} {m.unit}</td>
                <td className="n">{num(m.min_stock)} {m.unit}</td>
                <td className="n">{money(m.unit_price)}</td>
                <td>{low && <span className="badge warn">мало</span>}</td>
              </tr>
            );
          })}
        </tbody>
      </table>

      <h2>Продукція</h2>
      <table>
        <thead><tr><th>SKU</th><th>Лінійка</th><th>Назва</th><th className="n">Залишок</th><th className="n">Ціна</th></tr></thead>
        <tbody>
          {prod.data?.map((p) => (
            <tr key={p.id}>
              <td>{p.sku}</td><td>{p.line}</td><td>{p.name}</td>
              <td className="n">{num(p.stock_qty)} {p.unit}</td><td className="n">{money(p.price)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
