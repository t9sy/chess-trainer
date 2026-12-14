import type { HotkeyAction, HotkeyMap } from "./types";

export const HOTKEY_ACTIONS: HotkeyAction[] = [
  "settings",
  "reveal",
  "toggle",
  "flip_turn",
  "flip_board",
  "reset",
  "quit",
];

export const DEFAULT_HOTKEYS: HotkeyMap = {
  settings: "<f6>",
  reveal: "<f7>",
  toggle: "<f8>",
  flip_turn: "<f9>",
  flip_board: "<f10>",
  reset: "<f11>",
  quit: "<f12>",
};

const DISPLAY_NAMES: Record<string, string> = {
  ctrl: "Ctrl",
  alt: "Alt",
  shift: "Shift",
  space: "Space",
  tab: "Tab",
  enter: "Enter",
  backspace: "Backspace",
  delete: "Del",
  insert: "Ins",
  home: "Home",
  end: "End",
  page_up: "PgUp",
  page_down: "PgDn",
  up: "Up",
  down: "Down",
  left: "Left",
  right: "Right",
  pause: "Pause",
  scroll_lock: "ScrollLock",
  print_screen: "PrtSc",
};

const CODE_MAP: Record<string, string> = {
  Space: "<space>",
  Tab: "<tab>",
  Enter: "<enter>",
  NumpadEnter: "<enter>",
  Backspace: "<backspace>",
  Delete: "<delete>",
  NumpadDecimal: ".",
  NumpadDivide: "/",
  NumpadSubtract: "-",
  Insert: "<insert>",
  Home: "<home>",
  End: "<end>",
  PageUp: "<page_up>",
  PageDown: "<page_down>",
  ArrowUp: "<up>",
  ArrowDown: "<down>",
  ArrowLeft: "<left>",
  ArrowRight: "<right>",
  Pause: "<pause>",
  ScrollLock: "<scroll_lock>",
  PrintScreen: "<print_screen>",
  Minus: "-",
  Equal: "=",
  BracketLeft: "[",
  BracketRight: "]",
  Backslash: "\\",
  Semicolon: ";",
  Quote: "'",
  Comma: ",",
  Period: ".",
  Slash: "/",
  Backquote: "`",
};

const MODIFIER_KEYS = new Set([
  "Control",
  "Shift",
  "Alt",
  "AltGraph",
  "Meta",
  "OS",
  "CapsLock",
  "NumLock",
]);

const ALLOWED_CHARS = new Set("abcdefghijklmnopqrstuvwxyz0123456789`-=[]\\;',./".split(""));

export function normalizeHotkeyMap(raw?: Partial<HotkeyMap> | null): HotkeyMap {
  return { ...DEFAULT_HOTKEYS, ...(raw || {}) };
}

export function formatHotkey(spec?: string): string {
  if (!spec) return "";
  return spec
    .split("+")
    .map((part) => {
      if (part.startsWith("<") && part.endsWith(">")) {
        const inner = part.slice(1, -1).toLowerCase();
        if (DISPLAY_NAMES[inner]) return DISPLAY_NAMES[inner];
        if (/^f\d+$/.test(inner)) return inner.toUpperCase();
        return inner.charAt(0).toUpperCase() + inner.slice(1);
      }
      return part.toUpperCase();
    })
    .join("+");
}

export function assignHotkey(current: HotkeyMap, action: HotkeyAction, spec: string): HotkeyMap {
  const next: HotkeyMap = { ...current };
  if (spec) {
    for (const k of HOTKEY_ACTIONS) {
      if (k !== action && next[k] === spec) next[k] = "";
    }
  }
  next[action] = spec;
  return next;
}

export function hotkeyFromKeyboardEvent(e: KeyboardEvent): string | "CANCEL" | null {
  if (MODIFIER_KEYS.has(e.key)) return null;
  if (e.key === "Escape" && !e.ctrlKey && !e.altKey && !e.shiftKey) return "CANCEL";

  let main: string | null = null;
  const code = e.code || "";
  if (/^Key[A-Z]$/.test(code)) {
    main = code.slice(3).toLowerCase();
  } else if (/^Digit[0-9]$/.test(code)) {
    main = code.slice(5);
  } else if (/^Numpad[0-9]$/.test(code)) {
    main = code.slice(6);
  } else if (/^F([1-9]|1\d|20)$/.test(code)) {
    main = `<${code.toLowerCase()}>`;
  } else if (CODE_MAP[code]) {
    main = CODE_MAP[code];
  } else if (e.key && e.key.length === 1 && ALLOWED_CHARS.has(e.key.toLowerCase())) {
    main = e.key.toLowerCase();
  }

  if (!main) return null;

  const parts: string[] = [];
  if (e.ctrlKey) parts.push("<ctrl>");
  if (e.altKey) parts.push("<alt>");
  if (e.shiftKey) parts.push("<shift>");
  parts.push(main);
  return parts.join("+");
}

export function hotkeySummary(map: Partial<HotkeyMap> | undefined, tr: (k: string) => string): string {
  const m = normalizeHotkeyMap(map);
  const items = HOTKEY_ACTIONS.filter((a) => !!m[a]).map((a) => `${formatHotkey(m[a])} ${tr(`hk.short.${a}`)}`);
  return items.length ? items.join(" · ") : tr("hk.none_active");
}
