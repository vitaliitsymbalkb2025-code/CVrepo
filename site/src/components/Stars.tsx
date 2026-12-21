import { ratingFor } from "../content";

export function Stars({ sku, showCount = true }: { sku: string; showCount?: boolean }) {
  const { value, count } = ratingFor(sku);
  return (
    <span className="stars" role="img" aria-label={`Демо-оцінка ${value.toFixed(1)} з 5, ${count} відгуків`}>
      <span className="stars-bar" style={{ ["--fill" as string]: `${(value / 5) * 100}%` }} aria-hidden />
      <b>{value.toFixed(1)}</b>
      {showCount && <small>({count})</small>}
    </span>
  );
}
