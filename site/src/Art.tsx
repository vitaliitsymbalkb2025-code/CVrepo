import { type Info } from "./content";

/** Own simple illustration (jar / tub / sachet / pouch) tinted with the product colour. */
export function Art({ info, size = 160 }: { info: Info; size?: number }) {
  const c = info.color;
  const id = `g${c.slice(1)}${info.cat}`;
  const stroke = "rgba(32,28,56,.18)";
  return (
    <svg width={size} height={size} viewBox="0 0 160 160" role="img" aria-label={info.title}>
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#fff" stopOpacity=".9" />
          <stop offset="1" stopColor={c} />
        </linearGradient>
      </defs>
      <ellipse cx="80" cy="146" rx="46" ry="6" fill="#201c38" opacity=".1" />
      {info.cat === "gel" && (
        <>
          <rect x="54" y="26" width="52" height="18" rx="6" fill="#fff" stroke={stroke} />
          <rect x="44" y="44" width="72" height="94" rx="16" fill={`url(#${id})`} stroke={stroke} />
          <rect x="53" y="72" width="54" height="40" rx="8" fill="#fff" opacity=".85" />
        </>
      )}
      {info.cat === "mastic" && (
        <>
          <path d="M32 60 Q80 38 128 60 L122 134 Q80 150 38 134 Z" fill={`url(#${id})`} stroke={stroke} />
          <path d="M32 60 Q80 82 128 60" fill="none" stroke="#fff" strokeWidth="3" opacity=".85" />
          <rect x="52" y="88" width="56" height="30" rx="8" fill="#fff" opacity=".85" />
        </>
      )}
      {info.cat === "dry" && (
        <>
          <path d="M44 38 H116 L122 138 H38 Z" fill={`url(#${id})`} stroke={stroke} />
          <rect x="44" y="38" width="72" height="12" fill="#fff" opacity=".75" />
          <circle cx="80" cy="96" r="20" fill="#fff" opacity=".85" />
        </>
      )}
      {info.cat === "powder" && (
        <>
          <path d="M40 34 H120 L126 136 Q80 146 34 136 Z" fill={`url(#${id})`} stroke={stroke} />
          <path d="M40 34 H120 M44 44 H116" stroke="#fff" strokeWidth="3" strokeDasharray="4 4" opacity=".9" />
          <rect x="52" y="76" width="56" height="34" rx="8" fill="#fff" opacity=".85" />
        </>
      )}
      <path d="M64 96 Q80 80 96 96" fill="none" stroke={c} strokeWidth="4" strokeLinecap="round" />
    </svg>
  );
}
