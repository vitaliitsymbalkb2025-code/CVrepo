import { useEffect, useState } from "react";
import { api, type Product } from "./api";

let cache: Promise<Product[]> | null = null;

/** One shared catalog request for all pages (the catalog is small). */
export function useProducts() {
  const [products, setProducts] = useState<Product[] | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    cache ??= api.products();
    cache.then(setProducts).catch(() => {
      cache = null;
      setError(true);
    });
  }, []);
  return { products, error };
}
