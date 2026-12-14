import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { LiveCard } from "../components/LiveCard";
import { LanguagePicker } from "../components/LanguagePicker";
import { displayName, isMeName, num, t, tr } from "../i18n";
import type { AccountsConfig, Color, GameListItem, JobStatus } from "../types";

interface Props { onOpen: (id: string, practice?: boolean) => void; onOpenCourses: () => void }

type Filter = "all" | "online" | "scan" | "import";

const isOnlineGame = (id: string) => id.startsWith("lichess_") || id.startsWith("chesscom_");

function myColor(g: GameListItem): Color | null {
  if (g.me) return g.me;
  if (isMeName(g.white)) return "white";
  if (isMeName(g.black)) return "black";
  return null;
}

function outcome(g: GameListItem): "win" | "loss" | "draw" | null {
  const me = myColor(g);
  if (!me || g.result === "*") return null;
  if (g.result === "1/2-1/2") return "draw";
  return (g.result === "1-0") === (me === "white") ? "win" : "loss";
}

export function Library({ onOpen, onOpenCourses }: Props) {
  const [games, setGames] = useState<GameListItem[] | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [showImport, setShowImport] = useState(false);
  const [showAccounts, setShowAccounts] = useState(false);
  const [accountsCfg, setAccountsCfg] = useState<AccountsConfig | null>(null);
  const [jobs, setJobs] = useState<Record<string, JobStatus>>({});
  const [confirmDel, setConfirmDel] = useState<string | null>(null);
  const [engineOk, setEngineOk] = useState(true);
  const [langSetting, setLangSetting] = useState<string | null>(null);

  const refresh = useCallback(() => {
    api.games()
      .then((items) => {
        setGames(items);
        const active: Record<string, JobStatus> = {};
        for (const g of items) {
          if (g.status && ["queued", "running", "error"].includes(g.status.state)) {
            active[g.id] = g.status;
          }
        }
        setJobs(active);
      })
      .catch(() => setGames([]));
  }, []);

  const refreshAccounts = useCallback(() => {
    api.accounts().then(setAccountsCfg).catch(() => {});
  }, []);

  useEffect(() => {
    refresh();
    refreshAccounts();
    api.config().then((c) => { setEngineOk(c.engine_ok); setLangSetting(c.language_setting); }).catch(() => setLangSetting("auto"));
  }, [refresh, refreshAccounts]);

  const activeAnalysisCount = useMemo(
    () => Object.values(jobs).filter((j) => j.state === "queued" || j.state === "running").length,
    [jobs],
  );
  const isSyncing = accountsCfg?.sync.state === "syncing";

  // Laufende Hintergrund-Analysen und Konto-Sync beobachten
  useEffect(() => {
    if (!activeAnalysisCount && !isSyncing) return;
    const timer = setInterval(() => {
      refresh();
      if (isSyncing) refreshAccounts();
    }, 1000);
    return () => clearInterval(timer);
  }, [activeAnalysisCount, isSyncing, refresh, refreshAccounts]);

  const analyze = async (id: string) => {
    const s = await api.analyze(id, "normal").catch(() => null);
    if (s) setJobs((j) => ({ ...j, [id]: s }));
  };

  const syncNow = async () => {
    const st = await api.syncAccounts().catch(() => null);
    if (st) setAccountsCfg((prev) => (prev ? { ...prev, sync: st } : prev));
    setTimeout(refresh, 500);
  };

  const list = useMemo(() => (games || []).filter((g) => {
    if (filter === "all") return true;
    if (filter === "online") return isOnlineGame(g.id);
    if (filter === "import") return g.id.startsWith("import_");
    return !g.id.startsWith("import_") && !isOnlineGame(g.id);
  }), [games, filter]);

  const stats = useMemo(() => {
    const mine = (games || []).filter((g) => myColor(g));
    const res = { win: 0, loss: 0, draw: 0 };
    mine.forEach((g) => { const o = outcome(g); if (o) res[o]++; });
    const accs = mine.filter((g) => g.analyzed).slice(0, 10)
      .map((g) => g.accuracy?.[myColor(g)!]).filter((x): x is number => x != null);
    return { ...res, total: (games || []).length, avg: accs.length ? accs.reduce((s, x) => s + x, 0) / accs.length : null, n: accs.length };
  }, [games]);

  const hasAccounts = !!(accountsCfg?.lichess_user || accountsCfg?.chesscom_user);
  const syncErrors = Object.entries(accountsCfg?.sync.errors || {});

  return (
    <div className="library">
      <header className="topbar">
        <div className="brand-nav">
          <div className="brand">♞ Chess Trainer</div>
          <nav className="topnav">
            <button className="nav-tab active">{t("nav.games")}</button>
            <button className="nav-tab" onClick={onOpenCourses}>{t("nav.courses")}</button>
          </nav>
        </div>
        <div className="topbar-right">
          {langSetting !== null && <LanguagePicker setting={langSetting} />}
          <button className="btn" onClick={() => setShowAccounts(true)}>🔗 {t("acc.btn")}</button>
          <button className="btn primary" onClick={() => setShowImport(true)}>{t("lib.import")}</button>
        </div>
      </header>

      {!engineOk && (
        <div className="warn">{tr("lib.no_engine", { exe: <code>stockfish.exe</code>, folder: <code>stockfish</code>, cfg: <code>config.json</code> })}</div>
      )}

      <LiveCard onChange={refresh} />

      {accountsCfg && (
        <section className="acc-bar">
          <div className="acc-bar-left">
            {hasAccounts ? (
              <>
                {accountsCfg.chesscom_user && (
                  <span className="st ok">♟ Chess.com: <b>{accountsCfg.chesscom_user}</b></span>
                )}
                {accountsCfg.lichess_user && (
                  <span className="st ok">♞ Lichess: <b>{accountsCfg.lichess_user}</b></span>
                )}
                {isSyncing && <span className="st run">⟳ {t("acc.syncing")}</span>}
                {!isSyncing && accountsCfg.sync.state === "done" && accountsCfg.sync.last_sync && (
                  <span className="muted small">
                    {accountsCfg.sync.imported > 0
                      ? t("acc.synced_new", { n: accountsCfg.sync.imported })
                      : t("acc.up_to_date")}
                  </span>
                )}
                {syncErrors.map(([site, msg]) => (
                  <span key={site} className="st bad" title={msg}>✗ {site}: {msg}</span>
                ))}
              </>
            ) : (
              <span className="muted small">{t("acc.empty_hint")}</span>
            )}
          </div>
          <div className="acc-bar-actions">
            {hasAccounts && (
              <button className="btn small" disabled={isSyncing} onClick={syncNow}>
                {isSyncing ? "…" : `⟳ ${t("acc.sync_now")}`}
              </button>
            )}
            <button className="btn small ghost" onClick={() => setShowAccounts(true)}>
              {hasAccounts ? t("acc.manage") : `🔗 ${t("acc.connect")}`}
            </button>
          </div>
        </section>
      )}

      <section className="stats">
        <Stat label={t("lib.stat_games")} value={String(stats.total)} />
        <Stat label={t("lib.stat_wdl")} value={`${stats.win} / ${stats.draw} / ${stats.loss}`} />
        <Stat label={t("lib.stat_acc", { n: stats.n || 10 })} value={stats.avg != null ? `${num(stats.avg)} %` : "–"} />
      </section>

      <div className="filters-row">
        <div className="filters">
          {(["all", "online", "scan", "import"] as Filter[]).map((f) => (
            <button key={f} className={`chip ${filter === f ? "active" : ""}`} onClick={() => setFilter(f)}>
              {t(`lib.filter_${f}`)}
            </button>
          ))}
        </div>
        {activeAnalysisCount > 0 && (
          <span className="st ok auto-pill">⚙ {t("acc.auto_analyzing", { n: activeAnalysisCount })}</span>
        )}
      </div>

      {games === null ? <p className="muted pad">{t("common.loading")}</p> : list.length === 0 ? (
        <div className="empty">
          <p>{t("lib.empty")}</p>
          <p className="muted small">{t("lib.empty_hint")}</p>
        </div>
      ) : (
        <div className="game-list">
          {list.map((g) => {
            const me = myColor(g);
            const o = outcome(g);
            const job = jobs[g.id];
            const running = job && ["queued", "running"].includes(job.state);
            return (
              <div className="game-row" key={g.id}>
                <div className={`res ${o ?? "none"}`}>{o ? t(`lib.res_${o}`) : g.result === "*" ? "·" : g.result}</div>
                <div className="g-main" onClick={() => onOpen(g.id)}>
                  <div className="g-players">
                    <span className="pcolor white" /> {displayName(g.white, "common.white")}
                    <span className="muted"> {t("lib.vs")} </span>
                    <span className="pcolor black" /> {displayName(g.black, "common.black")}
                  </div>
                  <div className="g-meta muted small">
                    {g.date.replace(/\./g, "-")} {g.time && g.time.slice(0, 5)} · {t("lib.moves", { n: Math.ceil(g.plies / 2) })}
                    {g.opening && <> · {g.opening.name}</>}
                    {g.site && <> · {displayName(g.site)}</>}
                  </div>
                </div>
                <div className="g-acc">
                  {g.analyzed && g.accuracy ? (
                    <>
                      <span className={`acc-badge ${me === "white" ? "mine" : ""}`} title={t("lib.acc_white")}>{g.accuracy.white != null ? num(g.accuracy.white) : "–"}</span>
                      <span className={`acc-badge dark ${me === "black" ? "mine" : ""}`} title={t("lib.acc_black")}>{g.accuracy.black != null ? num(g.accuracy.black) : "–"}</span>
                    </>
                  ) : running ? (
                    <div className="progress mini">
                      <div className="progress-bar" style={{ width: `${Math.round(job.progress * 100)}%` }} />
                      <span>{job.state === "queued" ? t("an.waiting") : `${Math.round(job.progress * 100)} %`}</span>
                    </div>
                  ) : (
                    <button className="btn small" disabled={!engineOk} onClick={() => analyze(g.id)}>{t("lib.analyze")}</button>
                  )}
                </div>
                <div className="g-actions">
                  <button className="btn small primary" onClick={() => onOpen(g.id)}>{g.analyzed ? t("lib.review") : t("lib.open")}</button>
                  {g.analyzed && <button className="btn small" onClick={() => onOpen(g.id, true)} title={t("pr.title")}>🎯</button>}
                  {confirmDel === g.id ? (
                    <>
                      <button className="btn small danger" onClick={async () => { await api.remove(g.id); setConfirmDel(null); refresh(); }}>{t("common.delete")}</button>
                      <button className="btn small ghost" onClick={() => setConfirmDel(null)}>{t("common.cancel")}</button>
                    </>
                  ) : (
                    <button className="btn small ghost" onClick={() => setConfirmDel(g.id)} title={t("common.delete")}>🗑</button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {showImport && <ImportDialog onClose={() => setShowImport(false)} onDone={(id) => { setShowImport(false); onOpen(id); }} />}
      {showAccounts && accountsCfg && (
        <AccountsDialog
          initial={accountsCfg}
          onClose={() => setShowAccounts(false)}
          onSaved={(next) => {
            setAccountsCfg(next);
            setShowAccounts(false);
            setTimeout(refresh, 400);
          }}
        />
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="stat">
      <div className="stat-val">{value}</div>
      <div className="stat-label muted small">{label}</div>
    </div>
  );
}

function AccountsDialog({
  initial,
  onClose,
  onSaved,
}: {
  initial: AccountsConfig;
  onClose: () => void;
  onSaved: (cfg: AccountsConfig) => void;
}) {
  const [chesscom, setChesscom] = useState(initial.chesscom_user);
  const [lichess, setLichess] = useState(initial.lichess_user);
  const [limit, setLimit] = useState(initial.sync_limit || 50);
  const [autoAnalyze, setAutoAnalyze] = useState(initial.auto_analyze);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const submit = async () => {
    setBusy(true);
    setErr(null);
    try {
      const res = await api.saveAccounts({
        chesscom_user: chesscom,
        lichess_user: lichess,
        sync_limit: limit,
        auto_analyze: autoAnalyze,
        sync: true,
      });
      onSaved(res);
    } catch (e) {
      setErr((e as Error).message);
    }
    setBusy(false);
  };

  return (
    <div className="modal-bg" onClick={onClose}>
      <div className="modal acc-modal" onClick={(e) => e.stopPropagation()}>
        <h3>🔗 {t("acc.title")}</h3>
        <p className="muted small">{t("acc.help")}</p>

        <div className="acc-form">
          <label className="acc-field">
            <span>♟ {t("acc.chesscom")}</span>
            <input
              type="text"
              value={chesscom}
              onChange={(e) => setChesscom(e.target.value)}
              placeholder="e.g. MagnusCarlsen"
              autoFocus
            />
          </label>
          <label className="acc-field">
            <span>♞ {t("acc.lichess")}</span>
            <input
              type="text"
              value={lichess}
              onChange={(e) => setLichess(e.target.value)}
              placeholder="e.g. DrNykterstein"
            />
          </label>
          <label className="acc-field">
            <span>{t("acc.limit")}</span>
            <select value={limit} onChange={(e) => setLimit(Number(e.target.value))}>
              {[25, 50, 100, 200].map((n) => (
                <option key={n} value={n}>{n}</option>
              ))}
            </select>
          </label>
          <label className="acc-check">
            <input type="checkbox" checked={autoAnalyze} onChange={(e) => setAutoAnalyze(e.target.checked)} />
            <span>{t("acc.auto_analyze")}</span>
          </label>
        </div>

        {err && <p className="error small">{err}</p>}
        <div className="modal-actions">
          <span style={{ flex: 1 }} />
          <button className="btn" onClick={onClose}>{t("common.cancel")}</button>
          <button className="btn primary" disabled={busy} onClick={submit}>
            {busy ? "…" : t("acc.save_sync")}
          </button>
        </div>
      </div>
    </div>
  );
}

function ImportDialog({ onClose, onDone }: { onClose: () => void; onDone: (id: string) => void }) {
  const [pgn, setPgn] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const file = useRef<HTMLInputElement>(null);

  const submit = async () => {
    setBusy(true); setErr(null);
    try {
      const { id } = await api.importPgn(pgn);
      await api.analyze(id, "normal").catch(() => {});
      onDone(id);
    } catch (e) { setErr((e as Error).message); }
    setBusy(false);
  };

  return (
    <div className="modal-bg" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <h3>{t("import.title")}</h3>
        <p className="muted small">{t("import.help")}</p>
        <textarea value={pgn} onChange={(e) => setPgn(e.target.value)} placeholder={'[White "..."]\n[Black "..."]\n\n1. e4 e5 2. Nf3 ...'} autoFocus />
        {err && <p className="error small">{err}</p>}
        <div className="modal-actions">
          <input ref={file} type="file" accept=".pgn,.txt" hidden onChange={async (e) => {
            const f = e.target.files?.[0]; if (f) setPgn(await f.text());
          }} />
          <button className="btn ghost" onClick={() => file.current?.click()}>{t("import.file")}</button>
          <span style={{ flex: 1 }} />
          <button className="btn" onClick={onClose}>{t("common.cancel")}</button>
          <button className="btn primary" disabled={!pgn.trim() || busy} onClick={submit}>{busy ? "…" : t("import.submit")}</button>
        </div>
      </div>
    </div>
  );
}
