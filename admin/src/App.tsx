import { useCallback, useEffect, useState } from "react";
import { getToken, setToken, setUnauthorizedHandler } from "./api";
import Login from "./pages/Login";
import Stock from "./pages/Stock";
import Orders from "./pages/Orders";
import Batches from "./pages/Batches";
import Chat from "./pages/Chat";

const TABS = [
  { id: "stock", label: "Склад", view: Stock },
  { id: "orders", label: "Замовлення", view: Orders },
  { id: "batches", label: "Партії", view: Batches },
  { id: "chat", label: "Агент", view: Chat },
] as const;

export default function App() {
  const [authed, setAuthed] = useState(() => getToken() !== null);
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("stock");

  useEffect(() => setUnauthorizedHandler(() => setAuthed(false)), []);
  const logout = useCallback(() => {
    setToken(null);
    setAuthed(false);
  }, []);

  if (!authed) return <Login onSuccess={() => setAuthed(true)} />;

  return (
    <div className="app">
      <header>
        <strong>Облік виробництва</strong>
        <nav>
          {TABS.map((t) => (
            <button key={t.id} className={t.id === tab ? "tab active" : "tab"} onClick={() => setTab(t.id)}>
              {t.label}
            </button>
          ))}
        </nav>
        <button className="link" onClick={logout}>Вийти</button>
      </header>
      <main>
        {/* Chat stays mounted so the conversation survives switching tabs */}
        {TABS.map((t) => (
          <section key={t.id} hidden={t.id !== tab}>
            {(t.id === tab || t.id === "chat") && <t.view />}
          </section>
        ))}
      </main>
    </div>
  );
}
