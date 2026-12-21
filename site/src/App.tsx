import { useEffect } from "react";
import { Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { useCart } from "./cart";
import { SearchBox } from "./components/SearchBox";
import { infoFor } from "./content";
import About from "./pages/About";
import Cart from "./pages/Cart";
import Catalog from "./pages/Catalog";
import Checkout from "./pages/Checkout";
import Delivery from "./pages/Delivery";
import Help from "./pages/Help";
import Home from "./pages/Home";
import MockPay from "./pages/MockPay";
import OrderPage from "./pages/OrderPage";
import ProductPage from "./pages/ProductPage";

function ScrollTop() {
  const { pathname } = useLocation();
  useEffect(() => window.scrollTo(0, 0), [pathname]);
  return null;
}

function Toast() {
  const { toast } = useCart();
  return (
    <div className="toast-area" role="status" aria-live="polite">
      {toast && (
        <p className="toast" key={toast.key}>
          Додано: {infoFor(toast.sku, toast.sku).title}. <Link to="/cart">Відкрити кошик</Link>
        </p>
      )}
    </div>
  );
}

export default function App() {
  const { count } = useCart();
  useEffect(() => {
    document.title = "Aurora — концепт-демо";
  }, []);
  return (
    <div className="shell">
      <a href="#main" className="skip">До змісту</a>
      <ScrollTop />
      <header className="top">
        <Link to="/" className="logo"><span className="logo-mark" aria-hidden /> Aurora</Link>
        <SearchBox />
        <nav aria-label="Основна">
          <NavLink to="/catalog">Каталог</NavLink>
          <NavLink to="/delivery">Доставка й оплата</NavLink>
          <NavLink to="/about">Про Aurora</NavLink>
          <NavLink to="/help">Питання</NavLink>
          <NavLink to="/cart" className="cart-link">Кошик{count > 0 && <b className="badge">{count}</b>}</NavLink>
        </nav>
      </header>
      <main id="main">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/catalog" element={<Catalog />} />
          <Route path="/product/:sku" element={<ProductPage />} />
          <Route path="/cart" element={<Cart />} />
          <Route path="/checkout" element={<Checkout />} />
          <Route path="/pay/:paymentId" element={<MockPay />} />
          <Route path="/order/:id" element={<OrderPage />} />
          <Route path="/delivery" element={<Delivery />} />
          <Route path="/about" element={<About />} />
          <Route path="/help" element={<Help />} />
          <Route path="*" element={
            <div className="empty center"><h1>Сторінку не знайдено</h1>
              <p>Можливо, посилання застаріло. Почніть з каталогу.</p>
              <Link to="/catalog" className="btn">Відкрити каталог</Link></div>} />
        </Routes>
      </main>
      <Toast />
      {/* Required on every page */}
      <footer className="foot">
        <nav aria-label="Нижня">
          <Link to="/catalog">Каталог</Link><Link to="/delivery">Доставка й оплата</Link>
          <Link to="/about">Про Aurora</Link><Link to="/help">Питання</Link>
        </nav>
        <p>Концепт-демо, створено Віталієм Цимбалом для заявки на вакансію. Не є офіційним сайтом компанії</p>
      </footer>
    </div>
  );
}
