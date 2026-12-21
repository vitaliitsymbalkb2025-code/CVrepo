import { useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, ApiError } from "../api";

/** Built-in test checkout (PAYMENTS_MODE=mock). It plays the role of the payment provider's page. */
export default function MockPay() {
  const { paymentId = "" } = useParams();
  const t = useSearchParams()[0].get("t") ?? "";
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function pay(outcome: "success" | "failure") {
    setBusy(true);
    try {
      const res = await api.simulate(Number(paymentId), t, outcome);
      navigate(`/order/${res.order_id}?t=${encodeURIComponent(t)}`);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Помилка");
      setBusy(false);
    }
  }

  return (
    <div className="pay">
      <span className="status-pill s-new">Тестовий режим</span>
      <h1>Тестова оплата</h1>
      <p>Це імітація платіжної сторінки. Жодні реальні гроші не списуються і картки не потрібні.</p>
      {error && <p className="error">{error}</p>}
      <div className="row left">
        <button disabled={busy} onClick={() => pay("success")}>Оплатити (успіх)</button>
        <button disabled={busy} className="ghost" onClick={() => pay("failure")}>Імітувати відмову</button>
      </div>
    </div>
  );
}
