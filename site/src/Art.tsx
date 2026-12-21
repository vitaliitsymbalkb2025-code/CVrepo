import type { Info } from "./content";

/** Own simple illustration (jar / pack / sachet) tinted with the product colour. */
export function Art({ info, size = 160 }: { info: Info; size?: number }) {
  const c = info.color;
  return (
    <svg width={size} height={size} viewBox="0 0 160 160" role="img" aria-label={info.title}>
      <defs>
        <linearGradient id={`g${c.slice(1)}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#fff" stopOpacity=".85" />
          <stop offset="1" stopColor={c} />
        </linearGradient>
      </defs>
      <ellipse cx="80" cy="146" rx="46" ry="7" fill="#000" opacity=".08" />
      {info.kind === "gel" && (
        <>
          <rect x="52" y="30" width="56" height="16" rx="5" fill="#fff" stroke="#cfc9e8" />
          <rect x="44" y="46" width="72" height="92" rx="14" fill={`url(#g${c.slice(1)})`} stroke="#cfc9e8" />
          <rect x="54" y="72" width="52" height="38" rx="8" fill="#fff" opacity=".8" />
        </>
      )}
      {info.kind === "mastic" && (
        <>
          <path d="M34 62 Q80 40 126 62 L120 134 Q80 150 40 134 Z" fill={`url(#g${c.slice(1)})`} stroke="#cfc9e8" />
          <path d="M34 62 Q80 84 126 62" fill="none" stroke="#fff" strokeWidth="3" opacity=".8" />
          <rect x="52" y="88" width="56" height="30" rx="8" fill="#fff" opacity=".8" />
        </>
      )}
      {info.kind === "dry" && (
        <>
          <path d="M44 40 H116 L122 138 H38 Z" fill={`url(#g${c.slice(1)})`} stroke="#cfc9e8" />
          <rect x="44" y="40" width="72" height="12" fill="#fff" opacity=".7" />
          <circle cx="80" cy="96" r="20" fill="#fff" opacity=".8" />
        </>
      )}
      <path d="M62 100 Q80 82 98 100" fill="none" stroke={c} strokeWidth="4" strokeLinecap="round" />
    </svg>
  );
}
