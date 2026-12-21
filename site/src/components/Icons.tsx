import type { ReactNode } from "react";

const base = { width: 20, height: 20, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.7, strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true } as const;
const I = (d: ReactNode) => () => <svg {...base}>{d}</svg>;

export const IconBag = I(<><path d="M5 8h14l-1 12H6L5 8Z" /><path d="M9 8V6a3 3 0 0 1 6 0v2" /></>);
export const IconHeart = I(<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10Z" />);
export const IconSearch = I(<><circle cx="11" cy="11" r="6.5" /><path d="m16 16 4 4" /></>);
export const IconBox = I(<><path d="M4 8l8-4 8 4v8l-8 4-8-4V8Z" /><path d="m4 8 8 4 8-4M12 12v8" /></>);
export const IconClose = I(<path d="M6 6l12 12M18 6 6 18" />);
export const IconTruck = I(<><path d="M3 6h11v10H3zM14 10h4l3 3v3h-7" /><circle cx="7" cy="17" r="1.6" /><circle cx="17" cy="17" r="1.6" /></>);
export const IconShield = I(<><path d="M12 3l7 3v6c0 4.2-3 7.4-7 9-4-1.6-7-4.8-7-9V6l7-3Z" /><path d="m9 12 2 2 4-4" /></>);
export const IconPin = I(<><path d="M12 21s7-5.6 7-11a7 7 0 0 0-14 0c0 5.4 7 11 7 11Z" /><circle cx="12" cy="10" r="2.4" /></>);
export const IconMenu = I(<path d="M4 7h16M4 12h16M4 17h16" />);
export const IconPlus = I(<path d="M12 5v14M5 12h14" />);
export const IconCheck = I(<path d="m5 12.5 4.5 4.5L19 7" />);
