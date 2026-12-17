import { useEffect, useState } from "react";
import { api } from "../api";
import {
   assignHotkey,
  DEFAULT_HOTKEYS,
  formatHotkey,
  HOTKEY_ACTIONS,
  hotkeyFromKeyboardEvent,
  hotkeySummary,
  normalizeHotkeyMap,
} from "../hotkeys";
import { t } from "../i18n";
import type { HotkeyAction, HotkeyMap, LiveStatus } from "../types";

export function LiveCard({ onChange }: { onChange?: () => void }) {
  const [s, setS] = useState<LiveStatus | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [blockedAlert, setBlockedAlert] = useState<{ site: string; ts: number } | null>(null);
  const [dismissedTs, setDismissedTs] = useState<number>(0);
  const [showHotkeys, setShowHotkeys] = useState(false);

  const refresh = () =>
    api.live().then((data) => {
      setS(data);
      if (data.blocked && data.blocked.ts > dismissedTs) {
        setBlockedAlert((cur) => (!cur || data.blocked!.ts > cur.ts ? data.blocked! : cur));
      }
    }).catch(() => {});

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 2000);
    return () => clearInterval(timer);
  }, [dismissedTs]);

  const run = async (key: string, fn: () => Promise<{ ok: boolean; error?: string }>, okMsg?: string, failMsg?: string) => {
    setBusy(key); setMsg(null);
    try {
      const r = await fn();
      setMsg(r.ok ? okMsg ?? null : r.error || failMsg || t("common.failed"));
    } catch (e) { setMsg((e as Error).message); }
    setBusy(null); refresh(); onChange?.();
  };

  const startOverlay = async () => {
    setBusy("start"); setMsg(null);
    try {
      const r = await api.startOverlay();
      if (r.blocked) {
        setBlockedAlert({ site: r.site || "Online", ts: r.ts || Date.now() / 1000 });
      } else if (!r.ok) {
        setMsg(r.error || t("common.failed"));
      } else {
        setBlockedAlert(null);
      }
    } catch (e) { setMsg((e as Error).message); }
    setBusy(null); refresh(); onChange?.();
  };

  if (!s) return null;
  const ready = s.engine_ok && s.calibrated;
  const activeBlock = blockedAlert && blockedAlert.ts > dismissedTs ? blockedAlert : null;
  return (
    <section className="live">
      <div className="live-head">
        <div>
          <h2>{t("live.title")}</h2>
          <div className="live-chips">
            <span className={`st ${s.engine_ok ? "ok" : "bad"}`}>{s.engine_ok ? "✓" : "✗"} Stockfish</span>
            <span className={`st ${s.calibrated ? "ok" : "warn"}`}>{s.calibrated ? `✓ ${t("live.calibrated")}` : `○ ${t("live.not_calibrated")}`}</span>
            {s.overlay_running && <span className="st run">● {t("live.running")}</span>}
            {s.online_match && <span className="st bad">⛔ {t("fp.online_detected", { site: s.online_match })}</span>}
          </div>
        </div>
        <div className="live-actions">
          <button className="btn" disabled={!!busy || s.calibrating}
            onClick={async () => {
              setBusy("cal"); setMsg(null);
              try {
                const r = await api.calibrate();
                setMsg(r.ok ? (r.auto ? t("live.cal_auto_saved") : t("live.cal_saved")) : r.error || t("live.cal_cancelled"));
              } catch (e) { setMsg((e as Error).message); }
              setBusy(null); refresh(); onChange?.();
            }}>
            {busy === "cal" || s.calibrating ? t("live.cal_running") : s.calibrated ? t("live.recalibrate") : t("live.calibrate")}
          </button>
          {s.overlay_running ? (
            <button className="btn danger" disabled={!!busy} onClick={() => run("stop", api.stopOverlay, t("live.stopped"))}>
              {t("live.stop")}
            </button>
          ) : (
            <button className="btn primary" disabled={!!busy || !ready} onClick={startOverlay}
              title={ready ? "" : t("live.calibrate_first")}>
              {t("live.start")}
            </button>
          )}
          <button className="btn ghost" onClick={() => setShowHotkeys(true)}>⌨ {t("set.tab.hotkeys")}</button>
          <button className="btn ghost" onClick={() => api.openGamesFolder()} title={s.games_dir}>{t("live.games")}</button>
        </div>
      </div>
      {activeBlock && (
        <div key={activeBlock.ts} className="live-blocked" role="alert">
          <div className="live-blocked-content">
            <strong>⚠ {t("fp.warning_title")}</strong>
            <p>{t("fp.warning_body", { site: activeBlock.site })}</p>
          </div>
          <button
            className="btn small ghost"
            aria-label={t("fp.dismiss")}
            onClick={() => { setDismissedTs(activeBlock.ts); setBlockedAlert(null); }}
          >
            ✕
          </button>
        </div>
      )}
      <p className="muted small live-hint">
        {!s.calibrated
          ? t("live.hint_cal", { button: t("live.calibrate") })
          : s.overlay_running
            ? `${t("set.tab.hotkeys")}: ${hotkeySummary(s.hotkeys, t)}. ${t("live.auto_saved")}`
            : t("live.hint_idle")}
      </p>
      {msg && <p className="small live-msg">{msg}</p>}

      {showHotkeys && (
        <HotkeysModal
          initial={normalizeHotkeyMap(s.hotkeys)}
          onClose={() => setShowHotkeys(false)}
          onSaved={(hk) => {
            setS((prev) => (prev ? { ...prev, hotkeys: hk } : prev));
            setShowHotkeys(false);
          }}
        />
      )}
    </section>
  );
}

function HotkeysModal({
  initial,
  onClose,
  onSaved,
}: {
  initial: HotkeyMap;
  onClose: () => void;
  onSaved: (hk: HotkeyMap) => void;
}) {
  const [draft, setDraft] = useState<HotkeyMap>(initial);
  const [recording, setRecording] = useState<HotkeyAction | null>(null);
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!recording) return;
    const onKey = (e: KeyboardEvent) => {
      e.preventDefault();
      e.stopPropagation();
      const res = hotkeyFromKeyboardEvent(e);
      if (res === null) return;
      if (res === "CANCEL") {
        setRecording(null);
        return;
      }
      setDraft((cur) => assignHotkey(cur, recording, res));
      setRecording(null);
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [recording]);

  const save = async () => {
    setSaving(true);
    setErr(null);
    try {
      const r = await api.saveHotkeys(draft);
      onSaved(r.hotkeys);
    } catch (e) {
      setErr((e as Error).message);
    }
    setSaving(false);
  };

  return (
    <div className="modal-bg" onClick={() => { if (!recording) onClose(); }}>
      <div className="modal hk-modal" onClick={(e) => e.stopPropagation()}>
        <h3>⌨ {t("set.tab.hotkeys")}</h3>
        <p className="muted small">{t("hk.note")}</p>

        <div className="hk-list">
          {HOTKEY_ACTIONS.map((act) => {
            const active = recording === act;
            const disp = formatHotkey(draft[act]);
            return (
              <div className="hk-row" key={act}>
                <span className="hk-label">{t(`hk.${act}`)}</span>
                <div className="hk-controls">
                  <button
                    className={`btn small hk-key-btn ${active ? "recording" : ""} ${!disp && !active ? "none" : ""}`}
                    onClick={() => setRecording(active ? null : act)}
                  >
                    {active ? t("hk.press") : disp || t("hk.none")}
                  </button>
                  <button
                    className="btn small ghost hk-clear-btn"
                    title={t("hk.clear")}
                    disabled={!draft[act] && !active}
                    onClick={() => {
                      setRecording(null);
                      setDraft((cur) => assignHotkey(cur, act, ""));
                    }}
                  >
                    ✕
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        {err && <p className="error small">{err}</p>}

        <div className="modal-actions">
          <button className="btn ghost" onClick={() => { setRecording(null); setDraft({ ...DEFAULT_HOTKEYS }); }}>
            {t("set.defaults")}
          </button>
          <span style={{ flex: 1 }} />
          <button className="btn" onClick={onClose}>{t("common.cancel")}</button>
          <button className="btn primary" disabled={saving} onClick={save}>
            {saving ? "…" : t("set.save")}
          </button>
        </div>
      </div>
    </div>
  );
}
