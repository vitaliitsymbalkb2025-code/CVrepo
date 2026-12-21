import { useCallback, useEffect, useState, type ReactNode } from "react";
import { getToken, setToken, setUnauthorizedHandler } from "./api";
import Batches from "./pages/Batches";
import Chat from "./pages/Chat";
import Customers from "./pages/Customers";
import Dashboard from "./pages/Dashboard";
import Journal from "./pages/Journal";
import Login from "./pages/Login";
import Orders from "./pages/Orders";
import Stock from "./pages/Stock";
import { DataProvider } from "./store";

const icon = (d: string) => <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d={d} /></svg>;
const PAGES: { id: string; label: string; icon: ReactNode }[] = [
  { id: "dashboard", label: "Дашборд", icon: icon("M4 13h6V4H4v9Zm10 7h6V4h-6v16ZM4 20h6v-3H4v3Z") },
  { id: "orders", label: "Замовлення", icon: icon("M6 3h12l2 4v13H4V7l2-4ZM4 7h16M9 11h6") },
  { id: "customers", label: "Клієнти", icon: icon("M16 19v-1a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v1M10 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM20 19v-1a3.5 3.5 0 0 0-2.5-3.3") },
  { id: "stock", label: "Склад", icon: icon("M3 8l9-5 9 5v8l-9 5-9-5V8Zm9 5L3 8m9 5 9-5m-9 5v8") },
  { id: "batches", label: "Виробництво", icon: icon("M4 20V9l5 3V9l5 3V5h6v15H4Z") },
  { id: "chat", label: "Агент", icon: icon("M4 5h16v11H9l-5 4V5Z") },
  { id: "journal", label: "Журнал", icon: icon("M7 3h10v18H7V3Zm3 5h4m-4 4h4m-4 4h2") },
];

const fromHash = () => { const h = location.hash.replace(/^#\/?/, ""); return PAGES.some((p) => p.id === h) ? h : "dashboard"; };

export default function App() {
  const [authed, setAuthed] = useState(() => getToken() !== null);
  const [page, setPage] = useState(fromHash);
  const [nav, setNav] = useState(false);

  useEffect(() => { setUnauthorizedHandler(() => setAuthed(false)); }, []);
  useEffect(() => {
    const on = () => setPage(fromHash());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  const go = useCallback((id: string) => { location.hash = `/${id}`; setNav(false); }, []);
  const logout = useCallback(() => { setToken(null); setAuthed(false); }, []);

  if (!authed) return <Login onSuccess={() => setAuthed(true)} />;

  const title = PAGES.find((p) => p.id === page)?.label ?? "";
  return (
    <DataProvider>
      <div className={"shell" + (nav ? " nav-open" : "")}>
        <aside className="side">
          <div className="brand"><span className="brand-mark" aria-hidden />Облік <small>виробництво</small></div>
          <nav aria-label="Розділи">
            {PAGES.map((p) => (
              <button key={p.id} className={"nav" + (p.id === page ? " on" : "")} aria-current={p.id === page ? "page" : undefined} onClick={() => go(p.id)}>
                {p.icon}{p.label}
              </button>
            ))}
          </nav>
          <button className="nav logout" onClick={logout}>Вийти</button>
        </aside>
        <div className="main-col">
          <header className="topbar">
            <button className="icon menu" aria-label="Меню" aria-expanded={nav} onClick={() => setNav((n) => !n)}>☰</button>
            <span className="crumb">{title}</span>
            <span className="muted who">Адмін · демо-дані</span>
          </header>
          <main>
            {page === "dashboard" && <Dashboard go={go} />}
            {page === "orders" && <Orders />}
            {page === "customers" && <Customers />}
            {page === "stock" && <Stock />}
            {page === "batches" && <Batches />}
            {page === "journal" && <Journal />}
            {/* Chat stays mounted so the conversation survives switching pages */}
            <section hidden={page !== "chat"}><Chat /></section>
          </main>
        </div>
      </div>
    </DataProvider>
  );
}
