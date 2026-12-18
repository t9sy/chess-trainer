"""Einstellungsfenster (F6 oder Zahnrad im Panel). Aenderungen werden live uebernommen."""
from __future__ import annotations

import tkinter as tk
from tkinter import colorchooser, ttk

import config
import hotkeys
import i18n
import winutil
from i18n import font, t

BG, FG, ACC, MUTED = "#1e1f22", "#e6e7ea", "#15c34a", "#8a8f98"

_CHOICE_KEYS = {
    "strength_mode": ("set.strength", ["max", "elo", "skill"]),
    "hint_mode": ("set.hint", ["always", "after_move", "hotkey", "off"]),
    "my_side": ("set.side", ["bottom", "white", "black", "both"]),
    "arrow_style": ("set.style", ["arrows", "squares", "both"]),
}


def _hint_hotkey_label(hk_map: dict[str, str] | None) -> str:
    rev_key = hotkeys.format_key((hk_map or {}).get("reveal", hotkeys.DEFAULTS["reveal"]))
    return t("set.hint.hotkey_key", key=rev_key) if rev_key else t("set.hint.hotkey_none")


def choices(hk_map: dict[str, str] | None = None) -> dict[str, list[tuple[str, str]]]:
    """Auswahlwerte mit Texten in der aktuellen Sprache."""
    out = {k: [(v, t(f"{prefix}.{v}")) for v in vals] for k, (prefix, vals) in _CHOICE_KEYS.items()}
    out["hint_mode"] = [
        (v, _hint_hotkey_label(hk_map) if v == "hotkey" else lbl)
        for v, lbl in out["hint_mode"]
    ]
    out["language"] = [("auto", t("lang.auto"))] + [(c, name) for c, name, _ in i18n.LANGUAGES]
    return out


CHOICES = choices()


class SettingsWindow:
    def __init__(self, root: tk.Tk, cfg: dict, on_apply, elo_range=(1320, 3190)):
        global CHOICES
        self.hotkeys = hotkeys.normalize_map(cfg.get("hotkeys"))
        CHOICES = choices(self.hotkeys)
        self.root, self.elo_range = root, elo_range
        self.cfg = cfg
        self.on_apply = on_apply
        self.vars: dict[str, tk.Variable] = {}
        self.colors = list(cfg["arrow_colors"])
        self._recording_action: str | None = None
        self.hk_btns: dict[str, tk.Button] = {}

        w = self.win = tk.Toplevel(root)
        w.title(t("set.title"))
        w.configure(bg=BG)
        w.attributes("-topmost", True)
        w.resizable(False, False)
        w.protocol("WM_DELETE_WINDOW", self.close)
        w.bind("<KeyPress>", self._on_key_press)
        self._style()

        nb = ttk.Notebook(w)
        nb.pack(fill="both", expand=True, padx=10, pady=(10, 0))
        eng, hint, look, hk_tab, gen = (
            self._tab(nb, t(f"set.tab.{k}")) for k in ("engine", "hints", "look", "hotkeys", "general")
        )

        # ---------- Engine ----------
        self._combo(eng, "strength_mode", t("set.strength_mode"), self._update_states)
        self.elo_scale = self._scale(eng, "elo", t("set.elo"), elo_range[0], elo_range[1], 10, int)
        self.skill_scale = self._scale(eng, "skill", t("set.skill"), 0, 20, 1, int)
        self._scale(eng, "think_time", t("set.think_time"), 0.1, 5.0, 0.1, float)
        self._scale(eng, "depth", t("set.depth"), 0, 40, 1, int)
        self.multipv_scale = self._scale(eng, "multipv", t("set.multipv"), 1, 5, 1, int)
        self._scale(eng, "threads", t("set.threads"), 1, 16, 1, int)
        self._scale(eng, "hash_mb", t("set.hash"), 16, 2048, 16, int)
        self._note(eng, t("set.engine_note"))

        # ---------- Hinweise ----------
        self.hint_mode_cmb = self._combo(hint, "hint_mode", t("set.hint_mode"), self._update_states)
        self._combo(hint, "my_side", t("set.my_side"))
        self.delay_scale = self._scale(hint, "hint_delay", t("set.delay"), 0, 30, 0.5, float)
        self._check(hint, "show_eval", t("set.show_eval"))
        self._check(hint, "show_lines", t("set.show_lines"))
        self._check(hint, "show_grade", t("set.show_grade"))
        self._note(hint, t("set.hint_note"))

        # ---------- Darstellung ----------
        self._combo(look, "arrow_style", t("set.style"))
        self._scale(look, "arrow_width", t("set.arrow_width"), 0.4, 2.5, 0.1, float)
        self._scale(look, "overlay_alpha", t("set.alpha"), 0.2, 1.0, 0.05, float)
        self._check(look, "panel_visible", t("set.panel"))
        row = self._row(look, t("set.colors"))
        self.color_btns = []
        for i, name in enumerate(("1.", "2.", "3.")):
            def _pick(idx: int = i) -> None:
                self._pick_color(idx)
            b = tk.Button(row, text=name, width=4, relief="flat", bg=self.colors[i], fg="black",
                          activebackground=self.colors[i], command=_pick)
            b.pack(side="left", padx=2)
            self.color_btns.append(b)

        # ---------- Hotkeys ----------
        for act in hotkeys.ACTIONS:
            r = self._row(hk_tab, t(f"hk.{act}"))
            def _rec(a: str = act) -> None:
                self._toggle_record(a)
            def _clr(a: str = act) -> None:
                self._clear_hotkey(a)
            btn = tk.Button(
                r, text="", width=22, relief="flat", bg="#2b2d31", fg=FG,
                activebackground="#3a3c42", activeforeground=FG, font=font(10),
                command=_rec,
            )
            btn.pack(side="left", padx=(0, 4))
            self.hk_btns[act] = btn
            clr = tk.Button(
                r, text="✕", width=3, relief="flat", bg="#2b2d31", fg=MUTED,
                activebackground="#3a3c42", activeforeground=FG, font=font(9),
                command=_clr,
            )
            clr.pack(side="left")
        self._note(hk_tab, t("hk.note"))

        # ---------- Allgemein ----------
        self._combo(gen, "language", "🌐 " + t("lang.label"), self._language_changed)
        self._scale(gen, "scan_interval", t("set.scan_interval"), 0.1, 2.0, 0.05, float)
        self._scale(gen, "fg_threshold", t("set.threshold"), 10, 60, 1, int)
        self.gen_note_lbl = self._note(gen, self._general_note_text())

        # ---------- Buttons ----------
        bar = tk.Frame(w, bg=BG)
        bar.pack(fill="x", padx=10, pady=10)
        self._button(bar, t("set.defaults"), self.defaults).pack(side="left")
        self._button(bar, t("set.close"), self.close).pack(side="right")
        self._button(bar, t("set.save"), self.save, primary=True).pack(side="right", padx=6)
        self.saved_lbl = tk.Label(bar, text="", bg=BG, fg=MUTED, font=font(9))
        self.saved_lbl.pack(side="right", padx=6)

        self._refresh_hotkey_ui()
        self._update_states()
        w.update_idletasks()
        winutil.exclude_from_capture(w)
        w.focus_force()

    def _general_note_text(self) -> str:
        return f"{t('set.general_note')}\n\n{t('set.tab.hotkeys')}: {hotkeys.summary(self.hotkeys, sep=' · ')}"

    # ---------- Hotkey-Aufnahme ----------
    def _toggle_record(self, action: str):
        if self._recording_action == action:
            self._recording_action = None
        else:
            self._recording_action = action
            self.win.focus_force()
        self._refresh_hotkey_ui()

    def _clear_hotkey(self, action: str):
        self._recording_action = None
        self.hotkeys = hotkeys.assign(self.hotkeys, action, "")
        self._refresh_hotkey_ui()
        self._live()

    def _on_key_press(self, event):
        if not self._recording_action:
            return None
        spec = hotkeys.from_tk_event(event)
        if spec is None:
            return "break"
        if spec == "CANCEL":
            self._recording_action = None
            self._refresh_hotkey_ui()
            return "break"
        self.hotkeys = hotkeys.assign(self.hotkeys, self._recording_action, spec)
        self._recording_action = None
        self._refresh_hotkey_ui()
        self._live()
        return "break"

    def _refresh_hotkey_ui(self):
        global CHOICES
        cur_hint_mode = self._value("hint_mode") if "hint_mode" in self.vars else self.cfg["hint_mode"]
        CHOICES = choices(self.hotkeys)
        if hasattr(self, "hint_mode_cmb"):
            opts = CHOICES["hint_mode"]
            self.hint_mode_cmb.config(values=[lbl for _, lbl in opts])
            self.vars["hint_mode"].set(dict(opts).get(cur_hint_mode, opts[0][1]))
        for act, btn in self.hk_btns.items():
            if self._recording_action == act:
                btn.config(text=t("hk.press"), bg="#1f3a28", fg=ACC)
            else:
                disp = hotkeys.format_key(self.hotkeys.get(act, ""))
                btn.config(
                    text=disp if disp else t("hk.none"),
                    bg="#2b2d31",
                    fg=FG if disp else MUTED,
                )
        if hasattr(self, "gen_note_lbl"):
            self.gen_note_lbl.config(text=self._general_note_text())

    # ---------- Bausteine ----------
    def _style(self):
        s = ttk.Style(self.win)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        s.configure("TNotebook", background=BG, borderwidth=0)
        s.configure("TNotebook.Tab", background="#2b2d31", foreground=MUTED, padding=(14, 6), font=font(10))
        s.configure("TCombobox", font=font(10))
        self.win.option_add("*TCombobox*Listbox.font", font(10))
        s.map("TNotebook.Tab", background=[("selected", BG)], foreground=[("selected", FG)])
        s.configure("TFrame", background=BG)
        s.configure("TCombobox", fieldbackground="#2b2d31", background="#2b2d31", foreground=FG,
                    arrowcolor=FG)
        s.map("TCombobox", fieldbackground=[("readonly", "#2b2d31")], foreground=[("readonly", FG)])
        s.configure("Horizontal.TScale", background=BG, troughcolor="#2b2d31")

    def _tab(self, nb, title):
        f = ttk.Frame(nb, padding=12)
        f.columnconfigure(0 if i18n.is_rtl() else 1, weight=1)
        f._next = 0  # type: ignore[attr-defined]
        nb.add(f, text=title)
        return f

    @staticmethod
    def _grid_row(parent) -> int:
        r = parent._next
        parent._next += 1
        return r

    def _row(self, parent, label):
        """Zeile im Raster: Beschriftung links (Breite passt sich der Sprache an), Bedienelement rechts."""
        r = self._grid_row(parent)
        rtl = i18n.is_rtl()                       # Rechts-nach-links: Beschriftung rechts
        lbl = tk.Label(parent, text=label, bg=BG, fg=FG, anchor="e" if rtl else "w", font=font(10))
        lbl.grid(row=r, column=1 if rtl else 0, sticky="ew", pady=4, padx=(12, 0) if rtl else (0, 12))
        row = tk.Frame(parent, bg=BG)
        row.grid(row=r, column=0 if rtl else 1, sticky="e" if rtl else "w", pady=4)
        row.lbl = lbl  # type: ignore[attr-defined]
        return row

    def _combo(self, parent, key, label, cb=None):
        row = self._row(parent, label)
        opts = CHOICES[key]
        var = tk.StringVar(value=dict(opts).get(self.cfg[key], opts[0][1]))
        cmb = ttk.Combobox(row, textvariable=var, values=[t for _, t in opts], state="readonly", width=34)
        cmb.pack(side="left")
        cmb.bind("<<ComboboxSelected>>", lambda e: (cb and cb(), self._live()))
        self.vars[key] = var
        return cmb

    def _scale(self, parent, key, label, lo, hi, step, typ):
        row = self._row(parent, label)
        var = tk.DoubleVar(value=float(self.cfg[key]))
        val = tk.Label(row, bg=BG, fg=ACC, width=7, anchor="e", font=("Consolas", 10))

        def snap(_=None):
            v = round(round(var.get() / step) * step, 3)
            if v != var.get():
                var.set(v)

        var.trace_add("write", lambda *_: val.config(text=str(typ(round(var.get(), 3)))))
        sc = ttk.Scale(row, from_=lo, to=hi, variable=var, length=230, command=snap)
        sc.pack(side="left")
        sc.bind("<ButtonRelease-1>", lambda e: self._live())
        val.pack(side="left")
        val.config(text=str(typ(var.get())))
        sc.lbl, sc.val = row.lbl, val  # type: ignore[attr-defined]
        var._typ = typ  # type: ignore[attr-defined]
        self.vars[key] = var
        return sc

    def _check(self, parent, key, label):
        var = tk.BooleanVar(value=bool(self.cfg[key]))
        tk.Checkbutton(parent, text=label, variable=var, bg=BG, fg=FG, selectcolor="#2b2d31",
                       activebackground=BG, activeforeground=FG, font=font(10),
                       anchor="e" if i18n.is_rtl() else "w",
                       command=self._live).grid(row=self._grid_row(parent), column=0, columnspan=2,
                                                sticky="ew", pady=2)
        self.vars[key] = var

    def _note(self, parent, text):
        rtl = i18n.is_rtl()
        lbl = tk.Label(parent, text=text, bg=BG, fg=MUTED, justify="right" if rtl else "left", font=font(9),
                       wraplength=620)
        lbl.grid(row=self._grid_row(parent), column=0, columnspan=2, sticky="e" if rtl else "w", pady=(10, 0))
        return lbl

    def _button(self, parent, text, cmd, primary=False):
        return tk.Button(parent, text=text, command=cmd, relief="flat", padx=12, pady=4,
                         bg=ACC if primary else "#2b2d31", fg="black" if primary else FG,
                         activebackground="#1fa64a" if primary else "#3a3c42", font=font(10))

    def _pick_color(self, i):
        c = colorchooser.askcolor(self.colors[i], parent=self.win)[1]
        if c:
            self.colors[i] = c
            self.color_btns[i].config(bg=c, activebackground=c)
            self._live()

    @staticmethod
    def _enable(sc, on: bool):
        sc.state(["!disabled"] if on else ["disabled"])
        sc.lbl.config(fg=FG if on else "#55585e")
        sc.val.config(fg=ACC if on else "#55585e")

    def _update_states(self):
        mode = self._value("strength_mode")
        self._enable(self.elo_scale, mode == "elo")
        self._enable(self.skill_scale, mode == "skill")
        self._enable(self.multipv_scale, mode == "max")
        self._enable(self.delay_scale, self._value("hint_mode") == "always")

    # ---------- Werte ----------
    def _value(self, key):
        var = self.vars[key]
        if key in CHOICES:
            rev = {t: v for v, t in CHOICES[key]}
            return rev.get(var.get(), CHOICES[key][0][0])
        if isinstance(var, tk.BooleanVar):
            return bool(var.get())
        return var._typ(var.get())  # type: ignore[attr-defined]

    def collect(self) -> dict:
        new = dict(self.cfg)
        for k in self.vars:
            new[k] = self._value(k)
        new["arrow_colors"] = list(self.colors)
        new["hotkeys"] = dict(self.hotkeys)
        return new

    def _live(self):
        self.saved_lbl.config(text="")
        self.on_apply(self.collect())

    def save(self):
        self._recording_action = None
        self._refresh_hotkey_ui()
        new = self.collect()
        stored = config.load()
        for k in self.vars:
            stored[k] = new[k]
        stored["arrow_colors"] = list(new["arrow_colors"])
        stored["hotkeys"] = dict(new["hotkeys"])
        self.cfg = dict(stored)
        self.on_apply(stored)
        config.save(stored)
        self.saved_lbl.config(text=t("set.saved"))

    def defaults(self):
        self._recording_action = None
        self.hotkeys = dict(hotkeys.DEFAULTS)
        self._refresh_hotkey_ui()
        for k, var in self.vars.items():
            if k == "language":
                continue                  # Sprache bleibt beim Zuruecksetzen erhalten
            d = config.DEFAULTS[k]
            if k in CHOICES:
                var.set(dict(CHOICES[k])[str(d)])
            else:
                var.set(d)
        self.colors = list(config.DEFAULTS["arrow_colors"])
        for b, c in zip(self.color_btns, self.colors, strict=False):
            b.config(bg=c, activebackground=c)
        self._update_states()
        self._live()

    def _language_changed(self):
        """Neue Sprache sofort speichern und das Fenster in der neuen Sprache neu aufbauen."""
        new = self.collect()
        stored = config.load()
        stored["language"] = new["language"]
        config.save(stored)
        i18n.set_language(new["language"])
        self.on_apply(new)
        geo = self.win.geometry().split("+", 1)
        self.win.destroy()
        again = SettingsWindow(self.root, new, self.on_apply, self.elo_range)
        if len(geo) == 2:
            again.win.geometry("+" + geo[1])
        self.replaced_by = again

    def close(self):
        self._recording_action = None
        self.win.destroy()

    def is_recording(self) -> bool:
        if getattr(self, "replaced_by", None) is not None:
            return self.replaced_by.is_recording()
        return self._recording_action is not None and self.exists()

    def exists(self) -> bool:
        if getattr(self, "replaced_by", None) is not None:
            return self.replaced_by.exists()
        try:
            return bool(self.win.winfo_exists())
        except tk.TclError:
            return False

    def lift(self):
        if getattr(self, "replaced_by", None) is not None:
            return self.replaced_by.lift()
        self.win.deiconify()
        self.win.lift()
        self.win.focus_force()
