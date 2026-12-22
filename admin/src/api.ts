// All HTTP calls go through here. The only credential the browser ever holds is the short-lived session token
// from /auth/login (kept in sessionStorage: gone when the tab closes). The API key never reaches the frontend.

const KEY = "admin_token";

export const getToken = () => sessionStorage.getItem(KEY);
export const setToken = (t: string | null) => (t ? sessionStorage.setItem(KEY, t) : sessionStorage.removeItem(KEY));

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

type Listener = () => void;
let onUnauthorized: Listener = () => {};
export const setUnauthorizedHandler = (fn: Listener) => (onUnauthorized = fn);

function errorText(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => d?.msg ?? "invalid value").join("; "); // FastAPI 422
  return "Помилка запиту";
}

async function request<T>(url: string, init: RequestInit = {}, auth = true): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body) headers.set("Content-Type", "application/json");
  const token = getToken();
  if (auth && token) headers.set("Authorization", `Bearer ${token}`);
  let res: Response;
  try {
    res = await fetch(url, { ...init, headers });
  } catch {
    throw new ApiError(0, "Сервер недоступний");
  }
  if (res.status === 401 && auth) {
    setToken(null);
    onUnauthorized();
  }
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new ApiError(res.status, errorText(data?.detail));
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

const json = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const api = {
  login: (password: string) => request<{ token: string }>("/api/auth/login", json({ password }), false),
  get: <T>(path: string) => request<T>(`/api${path}`),
  post: <T>(path: string, body: unknown) => request<T>(`/api${path}`, json(body)),
  patch: <T>(path: string, body: unknown) => request<T>(`/api${path}`, { method: "PATCH", body: JSON.stringify(body) }),
  put: <T>(path: string, body: unknown) => request<T>(`/api${path}`, { method: "PUT", body: JSON.stringify(body) }),
  chat: <T>(path: string, body: unknown) => request<T>(`/chat${path}`, json(body)),
};

// ---- types (Decimal values arrive as strings: keep them as strings, format only for display) ----
export interface RawMaterial { id: number; name: string; unit: string; stock_qty: string; min_stock: string; unit_price: string }
export interface Product { id: number; sku: string; line: string; name: string; unit: string; price: string; stock_qty: string; reserved_qty: string; available_qty: string; to_produce_qty: string }
export interface Customer { id: number; name: string; type: string; email: string | null; phone: string | null; city: string | null }
export interface OrderItem { id: number; product_id: number; qty: string; unit_price: string }
export interface Shipment { carrier: string; city: string; warehouse: string; recipient_name: string; recipient_phone: string; ttn: string | null }
export interface Payment { provider: string; amount: string; status: string; paid_at: string | null }
export interface Order {
  id: number; customer_id: number; status: string; source: string; note?: string | null; created_at: string;
  items: OrderItem[]; total: string; shipment?: Shipment | null; payments?: Payment[];
}
export interface Audit { id: number; actor: string; action: string; payload: Record<string, unknown> | null; confirmed: boolean | null; created_at: string }
export interface SalesReport { period_days: number; orders: number }
export interface Batch { id: number; product_id: number; qty: string; status: string; planned_date: string | null; finished_at: string | null }
export interface ChatReply { text: string; pending: string[]; token: string | null }

/** The API caps a page at 200 rows: walk the pages until a short one comes back (demo data is small). */
export async function fetchAll<T>(path: string, maxPages = 5): Promise<T[]> {
  const out: T[] = [];
  const sep = path.includes("?") ? "&" : "?";
  for (let page = 0; page < maxPages; page++) {
    const rows = await api.get<T[]>(`${path}${sep}limit=200&offset=${page * 200}`);
    out.push(...rows);
    if (rows.length < 200) break;
  }
  return out;
}
