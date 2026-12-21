import { useWish } from "../wish";
import { IconHeart } from "./Icons";

export function WishButton({ sku, title }: { sku: string; title: string }) {
  const { has, toggle } = useWish();
  const on = has(sku);
  return (
    <button type="button" className={"wish" + (on ? " on" : "")} aria-pressed={on} onClick={() => toggle(sku)}
            aria-label={on ? `Прибрати зі списку бажань: ${title}` : `У список бажань: ${title}`}>
      <IconHeart />
    </button>
  );
}
