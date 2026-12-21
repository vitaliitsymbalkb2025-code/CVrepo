import { useCallback, useEffect, useState } from "react";
import { api } from "../api";

/** Loads a list from the API; `reload` refetches after a change. */
export function useList<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const reload = useCallback(() => {
    api.get<T>(path).then((d) => { setData(d); setError(""); }).catch((e) => setError(String(e.message)));
  }, [path]);
  useEffect(reload, [reload]);
  return { data, error, reload };
}

export const num = (s: string) => Number(s).toLocaleString("uk-UA", { maximumFractionDigits: 3 });
export const money = (s: string) => Number(s).toLocaleString("uk-UA", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
