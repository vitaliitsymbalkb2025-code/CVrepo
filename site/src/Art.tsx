import { useId } from "react";
import { darken, lighten, type Info } from "./content";

/**
 * Own product renders (no photos, nothing copied): every pack is drawn from the product colour,
 * with soft light from the left, a printed label and a cast shadow. Four silhouettes mirror the real packaging:
 * tub (mastic), squeeze jar (gel), sifter jar (dry colour), paper bag (sugar powder).
 */
export function Art({ info, size = 200, label = true }: { info: Info; size?: number; label?: boolean }) {
  const uid = useId().replace(/:/g, "");
  const c = info.color;
  const deep = darken(c, 0.28);
  const pale = lighten(c, 0.55);
  const edge = "rgba(27,18,51,.16)";
  const body = `${uid}b`, shade = `${uid}s`, lid = `${uid}l`, cast = `${uid}c`;

  const Label = ({ x, y, w, h }: { x: number; y: number; w: number; h: number }) =>
    label ? (
      <g>
        <rect x={x} y={y} width={w} height={h} rx="5" fill="#fffdfb" />
        <rect x={x} y={y} width={w} height={h} rx="5" fill={`url(#${shade})`} />
        <circle cx={x + 13} cy={y + 14} r="6.5" fill={c} />
        <circle cx={x + 17} cy={y + 14} r="6.5" fill={deep} opacity=".55" />
        <text x={x + 27} y={y + 18} fontSize="10" fontWeight="700" fill="#1b1233" fontFamily="Unbounded Variable, sans-serif">Aurora</text>
        <rect x={x + 9} y={y + 27} width={w - 18} height="1.2" fill="#1b1233" opacity=".18" />
        <text x={x + 9} y={y + h - 14} fontSize="7.4" fontWeight="600" fill="#1b1233" fontFamily="Onest Variable, sans-serif">{info.short.slice(0, 18)}</text>
        <text x={x + 9} y={y + h - 5} fontSize="6.2" fill="#57526f" fontFamily="Onest Variable, sans-serif">{info.weight} · {info.code}</text>
      </g>
    ) : null;

  return (
    <svg width={size} height={size * 1.1} viewBox="0 0 200 220" role="img" aria-label={info.title} style={{ overflow: "visible" }}>
      <defs>
        {/* light from the left: a horizontal ramp that every body shares */}
        <linearGradient id={body} x1="0" x2="1">
          <stop offset="0" stopColor={lighten(c, 0.42)} />
          <stop offset=".38" stopColor={c} />
          <stop offset="1" stopColor={darken(c, 0.2)} />
        </linearGradient>
        <linearGradient id={lid} x1="0" x2="1">
          <stop offset="0" stopColor={lighten(deep, 0.35)} />
          <stop offset=".5" stopColor={deep} />
          <stop offset="1" stopColor={darken(deep, 0.35)} />
        </linearGradient>
        <linearGradient id={shade} x1="0" x2="1">
          <stop offset="0" stopColor="#fff" stopOpacity=".35" />
          <stop offset="1" stopColor="#1b1233" stopOpacity=".08" />
        </linearGradient>
        <radialGradient id={cast} cx=".5" cy=".5" r=".5">
          <stop offset="0" stopColor="#1b1233" stopOpacity=".28" />
          <stop offset="1" stopColor="#1b1233" stopOpacity="0" />
        </radialGradient>
      </defs>

      <ellipse cx="104" cy="205" rx="74" ry="9" fill={`url(#${cast})`} />

      {info.cat === "mastic" && (
        <g>
          <path d="M34 78 H166 L158 196 Q100 212 42 196 Z" fill={`url(#${body})`} stroke={edge} />
          <path d="M40 140 Q100 156 160 140" stroke="#fff" strokeOpacity=".35" fill="none" strokeWidth="1.5" />
          <ellipse cx="100" cy="78" rx="66" ry="13" fill={`url(#${lid})`} stroke={edge} />
          <path d="M34 78 V66 Q34 56 46 56 H154 Q166 56 166 66 V78 Q100 94 34 78 Z" fill={`url(#${lid})`} stroke={edge} />
          <ellipse cx="100" cy="56" rx="66" ry="12" fill={lighten(deep, 0.25)} stroke={edge} />
          <ellipse cx="100" cy="56" rx="54" ry="8.5" fill={deep} opacity=".55" />
          <Label x={58} y={102} w={84} h={68} />
        </g>
      )}

      {info.cat === "gel" && (
        <g>
          <rect x="82" y="22" width="36" height="22" rx="4" fill={`url(#${lid})`} stroke={edge} />
          <path d="M92 8 H108 L112 24 H88 Z" fill={`url(#${lid})`} stroke={edge} />
          <rect x="62" y="44" width="76" height="14" rx="5" fill={`url(#${lid})`} stroke={edge} />
          <path d="M56 70 Q56 58 68 58 H132 Q144 58 144 70 V186 Q144 200 130 200 H70 Q56 200 56 186 Z" fill={`url(#${body})`} stroke={edge} />
          <path d="M66 70 V180" stroke="#fff" strokeOpacity=".5" strokeWidth="4" strokeLinecap="round" />
          <Label x={66} y={92} w={68} h={64} />
        </g>
      )}

      {info.cat === "dry" && (
        <g>
          <path d="M60 52 H140 V70 H60 Z" fill={`url(#${lid})`} stroke={edge} />
          {[72, 84, 96, 108, 120, 132].map((x) => <circle key={x} cx={x} cy="61" r="1.6" fill={lighten(deep, 0.6)} />)}
          <rect x="56" y="70" width="88" height="10" rx="3" fill={pale} stroke={edge} />
          <path d="M56 84 H144 V190 Q144 202 132 202 H68 Q56 202 56 190 Z" fill={`url(#${body})`} stroke={edge} />
          <path d="M65 90 V190" stroke="#fff" strokeOpacity=".5" strokeWidth="4" strokeLinecap="round" />
          <Label x={64} y={104} w={72} h={64} />
        </g>
      )}

      {info.cat === "powder" && (
        <g>
          <path d="M44 56 Q100 44 156 56 L164 194 Q100 210 36 194 Z" fill={`url(#${body})`} stroke={edge} />
          <path d="M44 56 Q100 68 156 56 L156 74 Q100 86 44 74 Z" fill={lighten(c, 0.5)} stroke={edge} />
          {[0, 1, 2, 3, 4, 5, 6, 7].map((i) => <path key={i} d={`M${54 + i * 13} 62 v12`} stroke={edge} strokeWidth="1" />)}
          <path d="M44 56 Q100 44 156 56" fill="none" stroke="#fff" strokeOpacity=".7" strokeWidth="2" />
          <Label x={58} y={98} w={84} h={72} />
        </g>
      )}
    </svg>
  );
}

/** A smear of the product itself: the second picture in the gallery, so the colour can be judged on its own. */
export function Swatch({ info, size = 360 }: { info: Info; size?: number }) {
  const uid = useId().replace(/:/g, "");
  const c = info.color;
  return (
    <svg width={size} height={size * 0.82} viewBox="0 0 300 246" role="img" aria-label={`Відтінок: ${info.colorName}`}>
      <defs>
        <linearGradient id={uid} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor={lighten(c, 0.35)} />
          <stop offset=".55" stopColor={c} />
          <stop offset="1" stopColor={darken(c, 0.18)} />
        </linearGradient>
      </defs>
      <path d="M30 120 Q22 50 100 40 Q170 28 236 54 Q290 80 270 150 Q250 220 160 214 Q70 214 40 180 Q32 160 30 120Z" fill={`url(#${uid})`} />
      <path d="M70 80 Q130 52 200 70" stroke="#fff" strokeOpacity=".5" strokeWidth="7" strokeLinecap="round" fill="none" />
      <path d="M62 150 Q110 176 170 168" stroke={darken(c, 0.3)} strokeOpacity=".25" strokeWidth="9" strokeLinecap="round" fill="none" />
      <text x="150" y="132" textAnchor="middle" fontSize="15" fontWeight="600" fill="#1b1233" fontFamily="Unbounded Variable, sans-serif">{info.code}</text>
      <text x="150" y="152" textAnchor="middle" fontSize="11" fill="#1b1233" fontFamily="Onest Variable, sans-serif">{info.colorName}</text>
    </svg>
  );
}
