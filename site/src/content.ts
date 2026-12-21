// Texts and colours of the Aurora line. Written for this demo; nothing is copied from any real brand.
export type Cat = "mastic" | "gel" | "dry" | "powder";
export type Info = {
  title: string; color: string; colorName: string; cat: Cat; blurb: string; facts: string[];
  weight: string; short: string; code: string;
};

/** Mix two #rrggbb colours: t = 0 gives a, t = 1 gives b. */
export function mix(a: string, b: string, t: number): string {
  const p = (h: string, i: number) => parseInt(h.slice(1 + i * 2, 3 + i * 2), 16);
  const c = (i: number) => Math.round(p(a, i) + (p(b, i) - p(a, i)) * t).toString(16).padStart(2, "0");
  return `#${c(0)}${c(1)}${c(2)}`;
}
export const lighten = (c: string, t: number) => mix(c, "#ffffff", t);
export const darken = (c: string, t: number) => mix(c, "#1b1233", t);

/** Small deterministic hash: demo ratings stay stable between visits without any server data. */
export function hash(s: string): number {
  let h = 7;
  for (const ch of s) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return h;
}
export function ratingFor(sku: string): { value: number; count: number } {
  const h = hash(sku);
  return { value: 4.6 + (h % 4) / 10, count: 12 + (h % 47) };
}

export const CATEGORIES: { id: Cat; label: string; blurb: string }[] = [
  { id: "mastic", label: "Мастика", blurb: "Для обтягування тортів, ліплення й декору" },
  { id: "gel", label: "Гелеві барвники", blurb: "Для крему, глазурі та тіста" },
  { id: "dry", label: "Сухі барвники", blurb: "Для розпису, шоколаду й макаронс" },
  { id: "powder", label: "Цукрова пудра", blurb: "Для крему, глазурі й посипання" },
];
export const catLabel = (c: Cat) => CATEGORIES.find((x) => x.id === c)!.label;

const WEIGHT: Record<Cat, string> = { mastic: "500 г", gel: "100 мл", dry: "50 г", powder: "500 г" };
function mk(cat: Cat, title: string, colorName: string, color: string, blurb: string, weight = WEIGHT[cat]): Info {
  const code = "A-" + String(hash(title) % 90 + 10);
  return { title, color, colorName, cat, blurb, weight, code, short: title.replace(/^[^«]*«|»$/g, "").replace(/,.*$/, ""),
    facts: [`${cat === "gel" ? "Об'єм" : "Вага"}: ${weight}`, `Відтінок: ${colorName}`] };
}

export const CONTENT: Record<string, Info> = {
  "NEW-PST-500": mk("mastic", "Мастика «Лаванда»", "лавандовий", "#b3b1ee", "Ніжна пастельна мастика для обтягування тортів і ліплення дрібних деталей. Не липне до рук."),
  "AUR-MST-ROSE-500": mk("mastic", "Мастика «Рожевий світанок»", "рожевий", "#f4a6bf", "Теплий рожевий для весільних і дитячих тортів. Тонко розкочується й не тріскається на краях."),
  "AUR-MST-MINT-500": mk("mastic", "Мастика «М'ятна свіжість»", "м'ятний", "#9bdcc3", "Світло-м'ятна мастика для весняних десертів. Колір рівний по всій масі, без плям і прожилок."),
  "AUR-MST-PEACH-500": mk("mastic", "Мастика «Персик»", "персиковий", "#ffc3a0", "М'який персиковий тон для квіткового декору та нюдових тортів."),
  "AUR-MST-WHT-1K": mk("mastic", "Мастика біла, 1 кг", "білий", "#ebe8f3", "Базова біла мастика у великій упаковці. Підходить і для фарбування в будь-який колір.", "1 кг"),
  "AUR-GEL-PEARL-100": mk("gel", "Гелевий барвник «Перлина»", "перловий блакитний", "#a8cdf6", "Концентрований барвник з перламутровим відтінком. Кількох крапель вистачає на крем для цілого торта."),
  "AUR-GEL-ROSE-100": mk("gel", "Гелевий барвник «Рожева пудра»", "рожевий", "#f4a6bf", "Насичений рожевий, який не змінює густину крему й не дає присмаку."),
  "AUR-GEL-SKY-100": mk("gel", "Гелевий барвник «Небо»", "небесно-блакитний", "#8fc2f0", "Чистий блакитний для глазурі, безе й тіста. Легко змішується з іншими відтінками."),
  "AUR-DRY-GLOW-50": mk("dry", "Сухий барвник «Сяйво»", "золотисто-жовтий", "#ffd978", "Золотистий барвник для декору: наноситься пензликом або розводиться спиртом для розпису."),
  "AUR-DRY-ROSE-50": mk("dry", "Сухий барвник «Троянда»", "рожевий", "#f4a6bf", "Сухий рожевий для шоколаду, макаронс і мастики, де не можна додавати рідину."),
  "AUR-PWD-VAN-500": mk("powder", "Цукрова пудра, 500 г", "білий", "#f3f1ec", "Дрібного помелу, з додаванням крохмалю проти злипання. Для крему, глазурі й посипання."),
  "AUR-PWD-FINE-1K": mk("powder", "Цукрова пудра, 1 кг", "білий", "#f3f1ec", "Те саме для тих, хто пече багато: велика упаковка для щоденної роботи.", "1 кг"),
};

const PREFIX: Record<string, Cat> = { MST: "mastic", PST: "mastic", GEL: "gel", DRY: "dry", PWD: "powder" };
export function infoFor(sku: string, fallbackName: string): Info {
  if (CONTENT[sku]) return CONTENT[sku];
  const cat = sku.split("-").map((p) => PREFIX[p]).find(Boolean) ?? "mastic";
  return mk(cat, fallbackName, "—", "#d9d4f5", "");
}

export const USAGE: Record<Cat, { how: string; store: string }> = {
  mastic: {
    how: "Розімніть у руках до м'якості, розкачайте між двома шарами плівки або на цукровій пудрі. Для кращого зчеплення змастіть торт тонким шаром крему.",
    store: "Зберігайте в герметичній упаковці при кімнатній температурі, подалі від світла. Відкриту мастику загорніть у плівку.",
  },
  gel: {
    how: "Додавайте зубочисткою по краплі й перемішуйте: гелю потрібно значно менше, ніж рідкого барвника. Колір трохи темнішає за 10–15 хвилин.",
    store: "Тримайте банку закритою в сухому прохолодному місці. Перед використанням струсіть.",
  },
  dry: {
    how: "Змішайте з краплею спирту чи лимонного соку для розпису, або додайте до сухих інгредієнтів, щоб рівномірно забарвити масу.",
    store: "Зберігайте в сухому місці, у закритій баночці. Вологи боїться.",
  },
  powder: {
    how: "Просійте перед використанням: так крем і глазур вийдуть без грудочок. Для посипання наносіть через сито.",
    store: "Зберігайте в закритій упаковці в сухому місці, подалі від різко пахучих продуктів.",
  },
};

export const STATUS_LABEL: Record<string, string> = {
  new: "Прийнято",
  confirmed: "Підтверджено",
  in_production: "У виробництві",
  shipped: "Відправлено",
  delivered: "Доставлено",
  cancelled: "Скасовано",
};

/** Search: every word typed must occur in title, colour, category, SKU or catalog name. */
export function matches(sku: string, name: string, q: string): boolean {
  const info = infoFor(sku, name);
  const hay = [info.title, info.colorName, catLabel(info.cat), sku, name].join(" ").toLowerCase().replace(/ё/g, "е");
  return q.toLowerCase().split(/\s+/).filter(Boolean).every((tok) => hay.includes(tok));
}
