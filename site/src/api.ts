// The browser talks only to its own origin: nginx forwards /api/public/* to the backend.
// No API key and no admin token exist in this bundle.
export type Product = { sku: string; name: string; line: string; price: number; unit: string; in_stock: boolean };

export type Checkout =
  | { mode: "mock"; url: string }
  | { mode: "liqpay"; url: string; data: string; signature: string };

export type OrderView = {
  id: number;
  status: "new" | "confirmed" | "in_production" | "shipped" | "delivered" | "cancelled";
  created_at: string;
  items: { sku: string; name: string; qty: number; unit_price: number }[];
  total: number;
  payment: "pending" | "paid" | "failed" | "refund_needed" | null;
  shipment: { city: string; warehouse: string; ttn: string | null } | null;
};

export type Tracking = { ttn: string | null; status: string; code: string };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api/public${path}`, {
    ...init,
    headers: { "Content-Type": "application/json" },
  });
  if (!res.ok) {
    let msg = res.status === 429 ? "Забагато спроб, спробуйте трохи пізніше." : "Щось пішло не так, спробуйте ще раз.";
    try {
      const body = await res.json();
      if (res.status === 422) msg = "Перевірте правильність введених даних.";
      else if (typeof body.detail === "string" && res.status !== 429 && res.status < 500) msg = body.detail;
    } catch {
      /* keep the default message */
    }
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  products: () => request<Product[]>("/products"),
  cities: (q: string) => request<string[]>(`/shipping/cities?q=${encodeURIComponent(q)}`),
  warehouses: (city: string) => request<string[]>(`/shipping/warehouses?city=${encodeURIComponent(city)}`),
  createOrder: (body: unknown) =>
    request<{ order_id: number; token: string; total: number; checkout: Checkout }>("/orders", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  order: (id: number, t: string) => request<OrderView>(`/orders/${id}?t=${encodeURIComponent(t)}`),
  tracking: (id: number, t: string) => request<Tracking>(`/orders/${id}/tracking?t=${encodeURIComponent(t)}`),
  retryPayment: (id: number, t: string) =>
    request<{ checkout: Checkout }>(`/orders/${id}/payment?t=${encodeURIComponent(t)}`, { method: "POST" }),
  simulate: (paymentId: number, t: string, outcome: "success" | "failure") =>
    request<{ payment: string; order_id: number }>(
      `/payments/${paymentId}/simulate?t=${encodeURIComponent(t)}&outcome=${outcome}`,
      { method: "POST" },
    ),
};

/** Start paying: LiqPay needs a form POST (data + signature), the mock checkout is just a page of ours. */
export function startPayment(c: Checkout, navigate: (to: string) => void) {
  if (c.mode === "mock") return navigate(c.url);
  const form = document.createElement("form");
  form.method = "POST";
  form.action = c.url;
  for (const [name, value] of [["data", c.data], ["signature", c.signature]]) {
    const input = document.createElement("input");
    input.type = "hidden";
    input.name = name;
    input.value = value;
    form.appendChild(input);
  }
  document.body.appendChild(form);
  form.submit();
}

export const money = (n: number) => `${n.toLocaleString("uk-UA", { minimumFractionDigits: 0, maximumFractionDigits: 2 })} ₴`;
