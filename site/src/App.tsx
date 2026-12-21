import { Link, NavLink, Route, Routes } from "react-router-dom";
import { useCart } from "./cart";
import Cart from "./pages/Cart";
import Checkout from "./pages/Checkout";
import Home from "./pages/Home";
import MockPay from "./pages/MockPay";
import OrderPage from "./pages/OrderPage";
import ProductPage from "./pages/ProductPage";

export default function App() {
  const { count } = useCart();
  return (
    <div className="shell">
      <header className="top">
        <Link to="/" className="logo">
          <span className="logo-dot" /> Aurora
        </Link>
        <nav>
          <NavLink to="/" end>Каталог</NavLink>
          <NavLink to="/cart">Кошик{count > 0 && <b className="badge">{count}</b>}</NavLink>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/product/:sku" element={<ProductPage />} />
          <Route path="/cart" element={<Cart />} />
          <Route path="/checkout" element={<Checkout />} />
          <Route path="/pay/:paymentId" element={<MockPay />} />
          <Route path="/order/:id" element={<OrderPage />} />
          <Route path="*" element={<p className="center">Сторінку не знайдено. <Link to="/">На головну</Link></p>} />
        </Routes>
      </main>
      {/* Required on every page */}
      <footer className="foot">
        Концепт-демо, створено Віталієм Цимбалом для заявки на вакансію. Не є офіційним сайтом компанії
      </footer>
    </div>
  );
}
