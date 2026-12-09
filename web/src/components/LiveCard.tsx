import { useEffect, useState } from "react";
import { api } from "../api";
import type { LiveStatus } from "../types";
import { t } from "../i18n";

export function LiveCard({ onChange }: { onChange?: () => void }) {
  const [s, setS] = useState<LiveStatus | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const refresh = () => api.live().then(setS).catch(() => {});
  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 2000);
    return () => clearInterval(t);
  }, []);

  const run = async (key: string, fn: () => Promise<{ ok: boolean; error?: string }>, okMsg?: string, failMsg?: string) => {
    setBusy(key); setMsg(null);
    try {
      const r = await fn();
      setMsg(r.ok ? okMsg ?? null : r.error || failMsg || t("common.failed"));
    } catch (e) { setMsg((e as Error).message); }
    setBusy(null); refresh(); onChange?.();
  };

  if (!s) return null;
  const ready = s.engine_ok && s.calibrated;
  return (
    <section className="live">
      <div className="live-head">
        <div>
          <h2>{t("live.title")}</h2>
          <div className="live-chips">
            <span className={`st ${s.engine_ok ? "ok" : "bad"}`}>{s.engine_ok ? "✓" : "✗"} Stockfish</span>
            <span className={`st ${s.calibrated ? "ok" : "warn"}`}>{s.calibrated ? `✓ ${t("live.calibrated")}` : `○ ${t("live.not_calibrated")}`}</span>
            {s.overlay_running && <span className="st run">● {t("live.running")}</span>}
          </div>
        </div>
        <div className="live-actions">
          <button className="btn" disabled={!!busy || s.calibrating}
            onClick={() => run("cal", api.calibrate, t("live.cal_saved"), t("live.cal_cancelled"))}>
            {busy === "cal" || s.calibrating ? t("live.cal_running") : s.calibrated ? t("live.recalibrate") : t("live.calibrate")}
          </button>
          {s.overlay_running ? (
            <button className="btn danger" disabled={!!busy} onClick={() => run("stop", api.stopOverlay, t("live.stopped"))}>
              {t("live.stop")}
            </button>
          ) : (
            <button className="btn primary" disabled={!!busy || !ready} onClick={() => run("start", api.startOverlay)}
              title={ready ? "" : t("live.calibrate_first")}>
              {t("live.start")}
            </button>
          )}
          <button className="btn ghost" onClick={() => api.openGamesFolder()} title={s.games_dir}>{t("live.games")}</button>
        </div>
      </div>
      <p className="muted small live-hint">
        {!s.calibrated
          ? t("live.hint_cal", { button: t("live.calibrate") })
          : s.overlay_running
            ? t("live.hint_running")
            : t("live.hint_idle")}
      </p>
      {msg && <p className="small live-msg">{msg}</p>}
    </section>
  );
}
