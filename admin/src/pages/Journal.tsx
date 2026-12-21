import { useEffect, useState } from "react";
import { fetchAll, type Audit } from "../api";
import { DataTable, PageHead, dateTime, type Col } from "../ui";

/** Append-only audit log: who (user, bot, agent) did what, and whether the person confirmed it. */
export default function Journal() {
  const [rows, setRows] = useState<Audit[] | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { fetchAll<Audit>("/audit-log", 2).then(setRows).catch((e) => setError(e instanceof Error ? e.message : "Помилка")); }, []);

  const cols: Col<Audit>[] = [
    { key: "t", head: "Час", cell: (a) => dateTime(a.created_at), sort: (a) => a.created_at, width: "150px" },
    { key: "actor", head: "Хто", cell: (a) => a.actor, sort: (a) => a.actor },
    { key: "action", head: "Дія", cell: (a) => <code>{a.action}</code>, sort: (a) => a.action },
    { key: "ok", head: "Підтверджено", cell: (a) => (a.confirmed === null ? "—" : a.confirmed ? "Так" : "Ні") },
    { key: "p", head: "Деталі", cell: (a) => <span className="muted clip">{a.payload ? JSON.stringify(a.payload) : "—"}</span> },
  ];
  return (
    <>
      <PageHead title="Журнал дій" sub="Кожна зміна даних, зроблена людьми, ботом або агентом" />
      {error && <p className="error">{error}</p>}
      {!rows ? <p className="muted">Завантаження…</p> : (
        <DataTable rows={rows} cols={cols} rowKey={(a) => a.id} initialSort={{ key: "t", dir: -1 }}
                   search={(a) => `${a.actor} ${a.action} ${JSON.stringify(a.payload ?? {})}`} searchPlaceholder="Дія, хто, деталі…" />
      )}
    </>
  );
}
