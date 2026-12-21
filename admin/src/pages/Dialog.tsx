import { FormEvent, ReactNode, useState } from "react";

export interface Field {
  key: string;
  label: string;
  type?: "text" | "number" | "date" | "select";
  options?: { value: string; label: string }[];
  value?: string;
  required?: boolean;
}

/** Small modal form. onSave must throw (Error) to show a message and keep the dialog open. */
export default function Dialog(props: {
  title: string;
  fields: Field[];
  onSave: (values: Record<string, string>) => Promise<void>;
  onClose: () => void;
  extra?: ReactNode;
}) {
  const [values, setValues] = useState<Record<string, string>>(
    Object.fromEntries(props.fields.map((f) => [f.key, f.value ?? f.options?.[0]?.value ?? ""])),
  );
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await props.onSave(values);
      props.onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Помилка");
      setBusy(false);
    }
  }

  return (
    <div className="overlay" onClick={props.onClose}>
      <form className="dialog" onClick={(e) => e.stopPropagation()} onSubmit={submit}>
        <h3>{props.title}</h3>
        {props.fields.map((f) => (
          <label key={f.key}>
            {f.label}
            {f.type === "select" ? (
              <select value={values[f.key]} onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}>
                {f.options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
              </select>
            ) : (
              <input type={f.type ?? "text"} step="any" required={f.required ?? f.type !== "date"} value={values[f.key]}
                     onChange={(e) => setValues({ ...values, [f.key]: e.target.value })} />
            )}
          </label>
        ))}
        {props.extra}
        {error && <p className="error">{error}</p>}
        <div className="row">
          <button disabled={busy}>Зберегти</button>
          <button type="button" className="danger" onClick={props.onClose}>Скасувати</button>
        </div>
      </form>
    </div>
  );
}
