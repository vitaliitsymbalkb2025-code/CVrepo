import { FormEvent, useEffect, useRef, useState } from "react";
import { api, ChatReply } from "../api";
import { PageHead } from "../ui";

interface Msg { role: "user" | "agent" | "system"; text: string; pending?: string[]; token?: string | null; done?: boolean }

const newSession = () => crypto.randomUUID();

export default function Chat() {
  const [sid, setSid] = useState(newSession);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [msgs, busy]);

  const add = (m: Msg) => setMsgs((prev) => [...prev, m]);
  // a new question or a decision makes every older confirmation block inactive (the server enforces it too)
  const closeOld = (prev: Msg[]) => prev.map((m) => (m.pending ? { ...m, done: true } : m));

  async function send(e: FormEvent) {
    e.preventDefault();
    const q = text.trim();
    if (!q || busy) return;
    setText("");
    setMsgs((p) => [...closeOld(p), { role: "user", text: q }]);
    setBusy(true);
    try {
      const r = await api.chat<ChatReply>("/message", { session_id: sid, text: q });
      add({ role: "agent", text: r.text, pending: r.pending.length ? r.pending : undefined, token: r.token });
    } catch (err) {
      add({ role: "system", text: `⚠️ ${err instanceof Error ? err.message : "Помилка"}` });
    } finally {
      setBusy(false);
    }
  }

  async function decide(index: number, approve: boolean) {
    const m = msgs[index];
    setMsgs((p) => p.map((x, i) => (i === index ? { ...x, done: true } : x)));
    setBusy(true);
    try {
      const r = await api.chat<{ text: string }>("/confirm", { session_id: sid, token: m.token, approve });
      add({ role: "system", text: r.text });
    } catch (err) {
      add({ role: "system", text: `⚠️ ${err instanceof Error ? err.message : "Помилка"}` });
    } finally {
      setBusy(false);
    }
  }

  async function reset() {
    await api.chat("/reset", { session_id: sid }).catch(() => {});
    setSid(newSession());
    setMsgs([]);
  }

  return (
    <div className="chat">
      <PageHead title="Агент" sub="Питання про склад, замовлення й закупівлі. Зміни виконуються лише після вашого «Так».">
        <button className="ghost" onClick={reset}>Нова розмова</button>
      </PageHead>
      <div className="log">
        {msgs.length === 0 && (
          <p className="muted">Наприклад: «що закінчується на складі?», «чи вистачить сировини на 20 кг мастики?», «що докупити цього тижня?».
            Дії, що змінюють дані, виконуються лише після вашого «Так».</p>
        )}
        {msgs.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            <div className="bubble">{m.text}</div>
            {m.pending && (
              <div className="confirm">
                <strong>Потрібне підтвердження:</strong>
                <ul>{m.pending.map((p, j) => <li key={j}>{p}</li>)}</ul>
                <button disabled={m.done || busy} onClick={() => decide(i, true)}>✅ Так</button>{" "}
                <button className="danger" disabled={m.done || busy} onClick={() => decide(i, false)}>❌ Ні</button>
              </div>
            )}
          </div>
        ))}
        {busy && <div className="msg agent"><div className="bubble muted">Думаю…</div></div>}
        <div ref={end} />
      </div>
      <form className="composer" onSubmit={send}>
        <input value={text} onChange={(e) => setText(e.target.value)} maxLength={2000} placeholder="Запитайте агента…" />
        <button disabled={busy || !text.trim()}>Надіслати</button>
      </form>
    </div>
  );
}
