// Texts and colours of the Aurora line. Written for this demo; nothing is copied from any real brand.
export type Info = { title: string; color: string; kind: "mastic" | "gel" | "dry"; blurb: string; facts: string[] };

export const CONTENT: Record<string, Info> = {
  "NEW-PST-500": {
    title: "Мастика Aurora «Лаванда»",
    color: "#b9b8f2",
    kind: "mastic",
    blurb: "Ніжна пастельна мастика для обтягування тортів і ліплення дрібних деталей. Не липне до рук, не сохне за кілька хвилин.",
    facts: ["Вага: 500 г", "Колір: лавандовий", "Зберігання: у герметичній упаковці до 6 місяців"],
  },
  "AUR-MST-ROSE-500": {
    title: "Мастика Aurora «Рожевий світанок»",
    color: "#f7b6c8",
    kind: "mastic",
    blurb: "Теплий рожевий відтінок для весільних і дитячих тортів. Добре розкочується тонко, не тріскається на краях.",
    facts: ["Вага: 500 г", "Колір: ніжно-рожевий", "Зберігання: у герметичній упаковці до 6 місяців"],
  },
  "AUR-MST-MINT-500": {
    title: "Мастика Aurora «М'ятна свіжість»",
    color: "#a9e3cd",
    kind: "mastic",
    blurb: "Світло-м'ятна мастика для весняних десертів. Рівний колір по всій масі, без плям і прожилок.",
    facts: ["Вага: 500 г", "Колір: м'ятний", "Зберігання: у герметичній упаковці до 6 місяців"],
  },
  "AUR-GEL-PEARL-100": {
    title: "Гелевий барвник Aurora «Перлина»",
    color: "#bcd7ff",
    kind: "gel",
    blurb: "Концентрований гелевий барвник з перламутровим відтінком. Кількох крапель вистачає для крему на цілий торт.",
    facts: ["Об'єм: 100 мл", "Колір: перловий блакитний", "Дозування: 2–5 крапель на 500 г крему"],
  },
  "AUR-DRY-GLOW-50": {
    title: "Сухий барвник Aurora «Сяйво»",
    color: "#ffe28a",
    kind: "dry",
    blurb: "Сухий золотистий барвник для декору: наноситься пензликом або розчиняється у спирті для розписування.",
    facts: ["Вага: 50 г", "Колір: золотисто-жовтий", "Зберігання: у сухому місці"],
  },
};

export function infoFor(sku: string, fallbackName: string): Info {
  return CONTENT[sku] ?? { title: fallbackName, color: "#d9d4f5", kind: "mastic", blurb: "", facts: [] };
}

export const STATUS_LABEL: Record<string, string> = {
  new: "Прийнято",
  confirmed: "Підтверджено",
  in_production: "У виробництві",
  shipped: "Відправлено",
  delivered: "Доставлено",
  cancelled: "Скасовано",
};
