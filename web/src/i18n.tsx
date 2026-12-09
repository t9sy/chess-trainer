import { Fragment, type ReactNode } from "react";

// Dieselben Sprachdateien wie im Python-Teil (../../locales/*.json)
const files = import.meta.glob("../../locales/*.json", { eager: true, import: "default" }) as Record<string, Dict>;

type Plural = Partial<Record<Intl.LDMLPluralRule, string>>;
type Dict = Record<string, string | Plural>;

export const LANGUAGES: { code: string; name: string; fallback: string | null }[] = [
  { code: "de", name: "Deutsch", fallback: "en-US" },
  { code: "en-US", name: "English (US)", fallback: null },
  { code: "en-GB", name: "English (UK)", fallback: "en-US" },
  { code: "fr", name: "Français", fallback: "en-US" },
  { code: "cs", name: "Čeština", fallback: "en-US" },
  { code: "pl", name: "Polski", fallback: "en-US" },
  { code: "ru", name: "Русский", fallback: "en-US" },
  { code: "ja", name: "日本語", fallback: "en-US" },
  { code: "zh-CN", name: "中文（简体）", fallback: "en-US" },
  { code: "ar-MA", name: "الدارجة المغربية", fallback: "fr" },
];
const RTL = new Set(["ar-MA"]);

const byCode: Record<string, Dict> = {};
for (const [path, dict] of Object.entries(files)) {
  byCode[path.split("/").pop()!.replace(".json", "")] = dict;
}

function chain(code: string): string[] {
  const out: string[] = [];
  let c: string | null = code;
  while (c && !out.includes(c)) {
    out.push(c);
    c = LANGUAGES.find((l) => l.code === c)?.fallback ?? null;
  }
  if (!out.includes("en-US")) out.push("en-US");
  return out;
}

let lang = "en-US";
let dict: Dict = {};
let plural = new Intl.PluralRules("en-US");

export function setLanguage(code: string) {
  lang = LANGUAGES.some((l) => l.code === code) ? code : "en-US";
  dict = {};
  for (const c of chain(lang).reverse()) Object.assign(dict, byCode[c] || {});
  try { plural = new Intl.PluralRules(lang); } catch { plural = new Intl.PluralRules("en-US"); }
  document.documentElement.lang = lang;
  document.documentElement.dir = RTL.has(lang) ? "rtl" : "ltr";
}

export const currentLanguage = () => lang;

function raw(key: string, n?: number): string {
  const v = dict[key];
  if (v === undefined) return key;
  if (typeof v === "string") return v;
  const form = n !== undefined ? plural.select(n) : "other";
  return v[form] ?? v.other ?? Object.values(v)[0] ?? key;
}

type Vars = Record<string, string | number>;

/** Text mit Platzhaltern: t("lib.moves", { n: 12 }) – ist n gesetzt, wird die Pluralform gewählt. */
export function t(key: string, vars?: Vars): string {
  const n = typeof vars?.n === "number" ? vars.n : undefined;
  let s = raw(key, n);
  if (vars) s = s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
  return s;
}

/** Wie t(), aber Platzhalter dürfen React-Elemente sein (z. B. fett gedruckte Züge). */
export function tr(key: string, vars: Record<string, ReactNode>): ReactNode {
  const n = typeof vars.n === "number" ? vars.n : undefined;
  const parts = raw(key, n).split(/(\{\w+\})/);
  return parts.map((p, i) => {
    const m = p.match(/^\{(\w+)\}$/);
    return <Fragment key={i}>{m && m[1] in vars ? vars[m[1]] : p}</Fragment>;
  });
}

/** Zahl mit Dezimalstellen im Format der Sprache (12,5 / 12.5). */
export function num(x: number, digits = 1): string {
  return x.toLocaleString(lang, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

/** Platzhalter-Namen aus gespeicherten Partien übersetzen ("Ich", "Me", "Weiß" …). */
const NAME_KEYS: Record<string, string> = {
  Ich: "common.me", Me: "common.me",
  Gegner: "common.opponent", Opponent: "common.opponent",
  "Weiß": "common.white", White: "common.white",
  Schwarz: "common.black", Black: "common.black",
  "Bildschirm-Scan": "common.screen_scan", "Screen scan": "common.screen_scan", Import: "common.imported",
};
export function displayName(name: string | undefined, fallbackKey?: string): string {
  if (!name || name === "?") return fallbackKey ? t(fallbackKey) : "?";
  return NAME_KEYS[name] ? t(NAME_KEYS[name]) : name;
}
export const isMeName = (name?: string) => name === "Ich" || name === "Me";
