import { useEffect, useState, type FormEvent } from "react";
import { Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { useCart } from "./cart";
import { CartDrawer } from "./components/CartDrawer";
import { IconBag, IconBox, IconHeart, IconMenu } from "./components/Icons";
import { SearchBox } from "./components/SearchBox";
import About from "./pages/About";
import Cart from "./pages/Cart";
import Catalog from "./pages/Catalog";
import Checkout from "./pages/Checkout";
import Delivery from "./pages/Delivery";
import Help from "./pages/Help";
import Home from "./pages/Home";
import MockPay from "./pages/MockPay";
import MyOrders from "./pages/MyOrders";
import OrderPage from "./pages/OrderPage";
import ProductPage from "./pages/ProductPage";
import Wishlist from "./pages/Wishlist";
import { useWish } from "./wish";

function ScrollTop() {
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  return null;
}

function Newsletter() {
  const [done, setDone] = useState(false);
  function submit(e: FormEvent) {
    e.preventDefault();
    setDone(true); // demo only: nothing is sent or stored
  }
  return done ? (
    <p className="news-done" role="status">Дякуємо! Це демо: адресу ніде не збережено.</p>
  ) : (
    <form className="news" onSubmit={submit}>
      <label>Новинки лінійки на пошту
        <span><input type="email" required placeholder="you@example.com" maxLength={120} /><button>Підписатися</button></span>
      </label>
    </form>
  );
}

export default function App() {
  const { count, setDrawer } = useCart();
  const { skus } = useWish();
  const [menu, setMenu] = useState(false);
  const { pathname } = useLocation();
  useEffect(() => { document.title = "Aurora — концепт-демо"; }, []);
  useEffect(() => { setMenu(false); }, [pathname]);

  return (
    <div className="shell">
      <a href="#main" className="skip">До змісту</a>
      <ScrollTop />
      <p className="announce">Концепт-демо: оплата тестова, товари не відправляються</p>
      <header className="top">
        <button className="icon-btn menu-btn" aria-expanded={menu} aria-controls="nav" aria-label="Меню" onClick={() => setMenu((m) => !m)}><IconMenu /></button>
        <Link to="/" className="logo"><span className="logo-mark" aria-hidden />Aurora</Link>
        <nav id="nav" aria-label="Основна" className={menu ? "open" : ""}>
          <NavLink to="/catalog">Каталог</NavLink>
          <NavLink to="/delivery">Доставка й оплата</NavLink>
          <NavLink to="/about">Про Aurora</NavLink>
          <NavLink to="/help">Питання</NavLink>
        </nav>
        <SearchBox />
        <div className="tools">
          <NavLink to="/orders" className="icon-btn" aria-label="Мої замовлення" title="Мої замовлення"><IconBox /></NavLink>
          <NavLink to="/wishlist" className="icon-btn" aria-label={`Список бажань: ${skus.length}`} title="Список бажань">
            <IconHeart />{skus.length > 0 && <b className="badge">{skus.length}</b>}
          </NavLink>
          <button className="icon-btn" aria-label={`Кошик: ${count}`} title="Кошик" onClick={() => setDrawer(true)}>
            <IconBag />{count > 0 && <b className="badge">{count}</b>}
          </button>
        </div>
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
          <Route path="/orders" element={<MyOrders />} />
          <Route path="/wishlist" element={<Wishlist />} />
          <Route path="/delivery" element={<Delivery />} />
          <Route path="/about" element={<About />} />
          <Route path="/help" element={<Help />} />
          <Route path="*" element={
            <div className="empty center"><h1>Сторінку не знайдено</h1>
              <p>Можливо, посилання застаріло. Почніть з каталогу.</p>
              <Link to="/catalog" className="btn">Відкрити каталог</Link></div>} />
        </Routes>
      </main>
      <CartDrawer />
      {/* Required on every page */}
      <footer className="foot">
        <div className="foot-grid">
          <div>
            <p className="foot-logo">Aurora</p>
            <p className="foot-note">Вигадана лінійка для кондитерів: мастики, барвники й пудра в одній палітрі.</p>
            <Newsletter />
          </div>
          <nav aria-label="Магазин"><h2>Магазин</h2>
            <Link to="/catalog?cat=mastic">Мастика</Link><Link to="/catalog?cat=gel">Гелеві барвники</Link>
            <Link to="/catalog?cat=dry">Сухі барвники</Link><Link to="/catalog?cat=powder">Цукрова пудра</Link>
          </nav>
          <nav aria-label="Допомога"><h2>Допомога</h2>
            <Link to="/delivery">Доставка й оплата</Link><Link to="/orders">Мої замовлення</Link>
            <Link to="/help">Питання</Link><Link to="/about">Про Aurora</Link>
          </nav>
        </div>
        <p className="disclaimer">Концепт-демо, створено Віталієм Цимбалом для заявки на вакансію. Не є офіційним сайтом компанії</p>
      </footer>
    </div>
  );
}
