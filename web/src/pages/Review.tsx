import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { Board, type Arrow } from "../components/Board";
import { Badge } from "../components/Badge";
import { Coach } from "../components/Coach";
import { EngineLines } from "../components/EngineLines";
import { EvalBar } from "../components/EvalBar";
import { EvalGraph } from "../components/EvalGraph";
import { MoveList } from "../components/MoveList";
import { Summary } from "../components/Summary";
import { PRACTICE, clsLabel } from "../classes";
import { displayName, isMeName, num, t, tr } from "../i18n";
import { fig, parsePgn, playUci } from "../notation";
import type { Color, GameDetail, JobStatus, Line, LiveEval, MoveInfo, Position } from "../types";

const winPct = (cp: number) => 50 + 50 * (2 / (1 + Math.exp(-0.00368208 * cp)) - 1);
const sq = (uci: string): [string, string] => [uci.slice(0, 2), uci.slice(2, 4)];

interface Variation { base: number; ucis: string[]; idx: number }
interface Practice {
  targets: number[];
  i: number;
  state: "think" | "checking" | "right" | "wrong" | "solution";
  userUci?: string;
  note?: string;
  solved: number;
}

const PRESETS = [["fast", 12], ["normal", 16], ["deep", 20]] as const;

export function Review({ id, onBack, startPractice }: { id: string; onBack: () => void; startPractice?: boolean }) {
  const [detail, setDetail] = useState<GameDetail | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [ply, setPly] = useState(0);
  const [orientation, setOrientation] = useState<Color>("white");
  const [tab, setTab] = useState<"review" | "summary">("review");
  const [variation, setVariation] = useState<Variation | null>(null);
  const [practice, setPractice] = useState<Practice | null>(null);
  const [job, setJob] = useState<JobStatus | null>(null);
  const [preset, setPreset] = useState("normal");
  const [live, setLive] = useState<Record<string, LiveEval>>({});
  const [liveLoading, setLiveLoading] = useState(false);
  const pendingPractice = useRef(!!startPractice);

  // ---------- Laden ----------
  const load = useCallback(async () => {
    try {
      const d = await api.game(id);
      setDetail(d);
      setJob(d.status);
      const me = (d.headers.Me as Color | undefined) || (isMeName(d.headers.Black) ? "black" : "white");
      setOrientation(me);
    } catch (e) {
      setErr(String((e as Error).message));
    }
  }, [id]);
  useEffect(() => { load(); }, [load]);

  const game = useMemo(() => (detail ? parsePgn(detail.pgn) : null), [detail?.pgn]);
  const a = detail?.analysis ?? null;
  const n = game ? game.sans.length : 0;
  const startPly = game && game.startFen.split(" ")[1] === "b" ? 1 : 0;

  useEffect(() => {
    if (a && ply === 0) setTab("review");
  }, [a]);

  // ---------- Analyse-Job ----------
  useEffect(() => {
    if (!job || !["queued", "running"].includes(job.state)) return;
    const t = setInterval(async () => {
      const s = await api.status(id).catch(() => null);
      if (!s) return;
      setJob(s);
      if (s.state === "done") { clearInterval(t); load(); }
      if (s.state === "error") clearInterval(t);
    }, 700);
    return () => clearInterval(t);
  }, [job?.state, id, load]);

  const startAnalysis = async () => {
    try { setJob(await api.analyze(id, preset)); } catch (e) { setErr(String((e as Error).message)); }
  };

  // ---------- aktuelle Stellung ----------
  let fen = game?.fens[ply] ?? "";
  let lastMove: [string, string] | null = game && ply > 0 ? sq(game.ucis[ply - 1]) : null;
  let varSans: string[] = [];
  if (game && variation) {
    const r = playUci(game.fens[variation.base], variation.ucis.slice(0, variation.idx));
    fen = r.fen;
    varSans = playUci(game.fens[variation.base], variation.ucis).sans;
    if (variation.idx > 0) lastMove = sq(variation.ucis[variation.idx - 1]);
    else lastMove = variation.base > 0 ? sq(game.ucis[variation.base - 1]) : null;
  }
  const target = practice ? practice.targets[practice.i] : null;
  if (game && practice && target) {
    const before = game.fens[target - 1];
    if (practice.userUci && (practice.state === "right" || practice.state === "checking")) {
      fen = playUci(before, [practice.userUci]).fen;
      lastMove = sq(practice.userUci);
    } else {
      fen = before;
      lastMove = target > 1 ? sq(game.ucis[target - 2]) : null;
    }
  }

  const needLive = !!game && (!a || !!variation);
  useEffect(() => {
    if (!needLive || !fen || live[fen]) return;
    let stop = false;
    setLiveLoading(true);
    const t = setTimeout(async () => {
      try {
        const ev = await api.evaluate(fen, 3);
        if (!stop) setLive((m) => ({ ...m, [fen]: ev }));
      } catch { /* Engine fehlt */ }
      if (!stop) setLiveLoading(false);
    }, 150);
    return () => { stop = true; clearTimeout(t); };
  }, [fen, needLive]);

  const pos: Position | undefined = variation || !a ? live[fen] : a.positions[ply];
  const move: MoveInfo | null = a && !variation && !practice && ply > 0 ? a.moves[ply - 1] : null;

  // ---------- Pfeile ----------
  const arrows: Arrow[] = [];
  if (practice && practice.state === "wrong" && practice.userUci) {
    arrows.push({ from: practice.userUci.slice(0, 2), to: practice.userUci.slice(2, 4), brush: "red" });
  } else if (practice && target && a && practice.state === "solution") {
    const b = a.positions[target - 1].lines[0];
    if (b) arrows.push({ from: b.uci.slice(0, 2), to: b.uci.slice(2, 4), brush: "green" });
  } else if (!practice && variation && pos?.lines?.[0]) {
    const u = pos.lines[0].uci;
    arrows.push({ from: u.slice(0, 2), to: u.slice(2, 4), brush: "blue" });
  } else if (move && move.best_uci && move.best_uci !== move.uci && !["book", "best", "brilliant", "great"].includes(move.cls)) {
    arrows.push({ from: move.best_uci.slice(0, 2), to: move.best_uci.slice(2, 4), brush: "green" });
  } else if (!a && pos?.lines?.[0]) {
    const u = pos.lines[0].uci;
    arrows.push({ from: u.slice(0, 2), to: u.slice(2, 4), brush: "blue" });
  }

  // ---------- Navigation ----------
  const go = useCallback((p: number) => {
    if (practice) return;
    if (variation) {
      setVariation((v) => (v ? { ...v, idx: Math.max(0, Math.min(v.ucis.length, p)) } : v));
      return;
    }
    setPly(Math.max(0, Math.min(n, p)));
  }, [n, variation, practice]);
  const cur = variation ? variation.idx : ply;
  const max = variation ? variation.ucis.length : n;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.tagName === "TEXTAREA") return;
      if (e.key === "ArrowLeft") { go(cur - 1); e.preventDefault(); }
      else if (e.key === "ArrowRight") { go(cur + 1); e.preventDefault(); }
      else if (e.key === "Home") go(0);
      else if (e.key === "End") go(max);
      else if (e.key === "f") setOrientation((o) => (o === "white" ? "black" : "white"));
      else if (e.key === "Escape") { setVariation(null); setPractice(null); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, cur, max]);

  // ---------- Erkunden ----------
  const onBoardMove = (uci: string) => {
    if (practice) return checkPractice(uci);
    if (variation) {
      const ucis = [...variation.ucis.slice(0, variation.idx), uci];
      setVariation({ ...variation, ucis, idx: ucis.length });
    } else {
      setVariation({ base: ply, ucis: [uci], idx: 1 });
    }
  };
  const showLine = (line: Line, base: number) => setVariation({ base, ucis: line.pv_uci, idx: 1 });

  // ---------- Fehler üben ----------
  const practiceTargets = useMemo(
    () => (a ? a.moves.filter((m) => m.color === orientation && PRACTICE.includes(m.cls)).map((m) => m.ply) : []),
    [a, orientation],
  );
  const beginPractice = (targets: number[]) => {
    if (!targets.length) return;
    setVariation(null);
    setPractice({ targets, i: 0, state: "think", solved: 0 });
  };
  useEffect(() => {
    if (pendingPractice.current && a) {
      pendingPractice.current = false;
      beginPractice(practiceTargets);
    }
  }, [a, practiceTargets]);

  const checkPractice = async (uci: string) => {
    if (!practice || !a || !game || !target) return;
    const before = a.positions[target - 1];
    const sign = game.fens[target - 1].split(" ")[1] === "w" ? 1 : -1;
    const bestWin = winPct(sign * (before.lines[0]?.cp ?? before.cp));
    const original = a.moves[target - 1];
    setPractice({ ...practice, state: "checking", userUci: uci, note: undefined });
    let w: number | null = null;
    const inLines = before.lines.find((l) => l.uci === uci);
    if (uci === before.lines[0]?.uci) w = bestWin;
    else if (inLines) w = winPct(sign * inLines.cp);
    else {
      try {
        const ev = await api.evaluate(playUci(game.fens[target - 1], [uci]).fen, 1);
        w = winPct(sign * ev.cp);
      } catch { w = null; }
    }
    if (w === null) return setPractice((p) => p && { ...p, state: "wrong", note: t("pr.eval_failed") });
    const loss = bestWin - w;
    if (uci === original.uci) {
      setPractice((p) => p && { ...p, state: "wrong", note: t("pr.same_move") });
    } else if (loss < 3) {
      const isBest = uci === before.lines[0]?.uci;
      setPractice((p) => p && { ...p, state: "right", solved: p.solved + 1,
        note: isBest ? t("pr.right_best") : t("pr.right_good") });
    } else {
      setPractice((p) => p && { ...p, state: "wrong", note: t("pr.wrong", { n: Math.round(loss) }) });
    }
  };
  const nextPractice = () => {
    if (!practice) return;
    if (practice.i + 1 >= practice.targets.length) {
      setPractice({ ...practice, i: practice.targets.length, state: "think" });
    } else setPractice({ ...practice, i: practice.i + 1, state: "think", userUci: undefined, note: undefined });
  };

  // ---------- Render ----------
  if (err) return <div className="page-msg">{t("common.error", { msg: err })} <button className="btn" onClick={onBack}>{t("common.back")}</button></div>;
  if (!detail || !game) return <div className="page-msg">{t("common.loading")}</div>;

  const h = detail.headers;
  const white = displayName(h.White, "common.white");
  const black = displayName(h.Black, "common.black");
  const top = orientation === "white" ? { name: black, color: "black" as Color } : { name: white, color: "white" as Color };
  const bottom = orientation === "white" ? { name: white, color: "white" as Color } : { name: black, color: "black" as Color };
  const acc = (c: Color) => a?.summary[c].accuracy;
  const practiceDone = practice && practice.i >= practice.targets.length;
  const badge = move ? { square: move.uci.slice(2, 4), cls: move.cls } : null;
  const openingNow = a ? (ply > 0 ? a.moves[ply - 1].opening : null) : (live[fen]?.opening ?? null);

  return (
    <div className="review">
      <header className="topbar">
        <button className="btn ghost" onClick={onBack}>{t("rev.library")}</button>
        <div className="tb-title">
          {white} – {black} <span className="muted">{h.Result && h.Result !== "*" ? h.Result : ""}</span>
        </div>
        <div className="tb-right muted small">{h.Date?.replace(/\./g, "-")} {h.Site && `· ${displayName(h.Site)}`}</div>
      </header>

      <div className="review-main">
        <div className="board-col">
          <PlayerBar name={top.name} color={top.color} acc={acc(top.color)} result={h.Result} />
          <div className="board-row">
            <EvalBar win={pos?.win ?? 50} cp={pos?.cp ?? 0} mate={pos?.mate ?? null} orientation={orientation}
              pending={!pos} />
            <Board fen={fen} orientation={orientation} lastMove={lastMove} arrows={arrows} badge={badge}
              movable={!practice || practice.state === "think" || practice.state === "wrong"} onMove={onBoardMove} />
          </div>
          <PlayerBar name={bottom.name} color={bottom.color} acc={acc(bottom.color)} result={h.Result} />
        </div>

        <aside className="panel">
          {practice ? (
            <PracticePanel
              practice={practice} done={!!practiceDone} move={target ? a!.moves[target - 1] : null}
              onRetry={() => setPractice({ ...practice, state: "think", userUci: undefined, note: undefined })}
              onSolution={() => setPractice({ ...practice, state: "solution", userUci: undefined })}
              onNext={nextPractice}
              onExit={() => { if (target) setPly(target - 1); setPractice(null); }}
            />
          ) : variation ? (
            <div className="variation-box">
              <div className="vb-head">
                <span className="pill blue">{t("rev.explore")}</span>
                <button className="btn small" onClick={() => setVariation(null)}>{t("rev.back_to_game")}</button>
              </div>
              <p className="muted small">{t("rev.explore_help")}</p>
              <div className="var-moves">
                {varSans.map((s, i) => (
                  <button key={i} className={`chip ${variation.idx === i + 1 ? "active" : ""}`}
                    onClick={() => setVariation({ ...variation, idx: i + 1 })}>{fig(s)}</button>
                ))}
              </div>
              {live[fen]?.opening && <div className="opening-line">📖 {live[fen]!.opening!.name}</div>}
              <EngineLines lines={pos?.lines ?? []} depth={pos?.depth} loading={liveLoading && !pos}
                onPlay={(l) => setVariation({ base: variation.base, ucis: [...variation.ucis.slice(0, variation.idx), ...l.pv_uci], idx: variation.idx + 1 })} />
            </div>
          ) : (
            <>
              {a && (
                <div className="tabs">
                  <button className={tab === "review" ? "on" : ""} onClick={() => setTab("review")}>{t("rev.tab_review")}</button>
                  <button className={tab === "summary" ? "on" : ""} onClick={() => setTab("summary")}>{t("rev.tab_summary")}</button>
                  <button className="tab-practice" disabled={!practiceTargets.length}
                    onClick={() => beginPractice(practiceTargets)}
                    title={practiceTargets.length ? "" : t("rev.practice_none")}>
                    🎯 {t("rev.practice_btn", { n: practiceTargets.length })}
                  </button>
                </div>
              )}

              {!a && (
                <AnalyzeBox job={job} preset={preset} setPreset={setPreset} onStart={startAnalysis} />
              )}

              {a && tab === "summary" && <Summary a={a} white={white} black={black} />}

              {a && tab === "review" && (
                <>
                  <div className="acc-row">
                    <AccPill name={white} acc={acc("white")} color="white" />
                    <AccPill name={black} acc={acc("black")} color="black" />
                  </div>
                  {move ? (
                    <Coach move={move} after={a.positions[ply]}
                      onShowBest={() => { const l = a.positions[ply - 1].lines[0]; if (l) showLine(l, ply - 1); }}
                      onRetry={() => beginPractice([ply])} />
                  ) : (
                    <div className="coach intro">
                      <div className="coach-title">
                        {a.opening ? <>📖 <b>{a.opening.name}</b> <span className="muted">({a.opening.eco})</span></> : t("rev.start_pos")}
                      </div>
                      <p className="coach-line muted">{t("rev.intro")}</p>
                    </div>
                  )}
                  <EvalGraph positions={a.positions} moves={a.moves} ply={ply} onSelect={go} />
                </>
              )}

              {(tab === "review" || !a) && (
                <>
                  {openingNow && !move && !a && <div className="opening-line">📖 {openingNow.name}</div>}
                  <MoveList sans={game.sans} moves={a?.moves} startPly={startPly} ply={ply} onSelect={go} />
                  <EngineLines lines={pos?.lines ?? []} depth={pos?.depth} loading={!a && liveLoading && !pos}
                    onPlay={(l) => showLine(l, ply)} />
                </>
              )}
            </>
          )}

          <nav className="navbar">
            <button className="btn icon" onClick={() => go(0)} disabled={!!practice} title={t("nav.start")}>⏮</button>
            <button className="btn icon" onClick={() => go(cur - 1)} disabled={!!practice} title={t("nav.prev")}>◀</button>
            <button className="btn icon" onClick={() => go(cur + 1)} disabled={!!practice} title={t("nav.next")}>▶</button>
            <button className="btn icon" onClick={() => go(max)} disabled={!!practice} title={t("nav.end")}>⏭</button>
            <button className="btn icon" onClick={() => setOrientation((o) => (o === "white" ? "black" : "white"))}
              title={t("nav.flip")}>⇅</button>
          </nav>
        </aside>
      </div>
    </div>
  );
}

function PlayerBar({ name, color, acc, result }: { name: string; color: Color; acc?: number | null; result?: string }) {
  const won = (result === "1-0" && color === "white") || (result === "0-1" && color === "black");
  return (
    <div className="playerbar">
      <span className={`pcolor ${color}`} />
      <span className="pname">{name}</span>
      {won && <span className="pill green small">{t("rev.win")}</span>}
      {acc != null && <span className="pacc">{num(acc)} %</span>}
    </div>
  );
}

function AccPill({ name, acc, color }: { name: string; acc?: number | null; color: Color }) {
  return (
    <div className={`accpill ${color}`}>
      <span className="ap-name">{name}</span>
      <span className="ap-val">{acc != null ? num(acc) : "–"}</span>
      <span className="ap-label">{t("rev.accuracy")}</span>
    </div>
  );
}

function AnalyzeBox({ job, preset, setPreset, onStart }: {
  job: JobStatus | null; preset: string; setPreset: (p: string) => void; onStart: () => void;
}) {
  const running = job && ["queued", "running"].includes(job.state);
  return (
    <div className="analyze-box">
      <h3>{t("an.title")}</h3>
      <p className="muted small">{t("an.help")}</p>
      {running ? (
        <div className="progress">
          <div className="progress-bar" style={{ width: `${Math.round((job!.progress || 0) * 100)}%` }} />
          <span>{job!.state === "queued" ? t("an.waiting") : `${Math.round((job!.progress || 0) * 100)} %`}</span>
        </div>
      ) : (
        <div className="ab-row">
          <select value={preset} onChange={(e) => setPreset(e.target.value)}>
            {PRESETS.map(([k, d]) => <option key={k} value={k}>{t(`rev.preset.${k}`)} ({t("common.depth", { n: d })})</option>)}
          </select>
          <button className="btn primary" onClick={onStart}>{t("an.start")}</button>
        </div>
      )}
      {job?.state === "error" && <p className="error small">{t("common.error", { msg: job.error ?? "" })}</p>}
    </div>
  );
}

function PracticePanel({ practice, done, move, onRetry, onSolution, onNext, onExit }: {
  practice: Practice; done: boolean; move: MoveInfo | null;
  onRetry: () => void; onSolution: () => void; onNext: () => void; onExit: () => void;
}) {
  if (done) {
    return (
      <div className="practice">
        <div className="pr-head"><span className="pill green">🎯 {t("pr.title")}</span></div>
        <h3>{t("pr.done")}</h3>
        <p>{t("pr.solved", { a: practice.solved, b: practice.targets.length })}</p>
        <button className="btn primary" onClick={onExit}>{t("pr.back")}</button>
      </div>
    );
  }
  return (
    <div className="practice">
      <div className="pr-head">
        <span className="pill green">🎯 {t("pr.title")}</span>
        <span className="muted small">{practice.i + 1} / {practice.targets.length}</span>
        <button className="btn small ghost" onClick={onExit}>{t("pr.exit")}</button>
      </div>
      {move && (
        <p className="pr-task">
          {tr("pr.task", { move: <b>{fig(move.san)}</b>, badge: <Badge cls={move.cls} size={18} />,
            label: <span className="muted">{clsLabel(move.cls)}</span> })}<br />
          {t(move.color === "white" ? "pr.find.white" : "pr.find.black")}
        </p>
      )}
      {practice.state === "checking" && <p className="muted">{t("pr.checking")}</p>}
      {practice.note && (
        <p className={`pr-note ${practice.state === "right" ? "ok" : practice.state === "wrong" ? "bad" : ""}`}>
          {practice.state === "right" ? "✓ " : practice.state === "wrong" ? "✗ " : ""}{practice.note}
        </p>
      )}
      {practice.state === "solution" && move?.best_san && (
        <p className="pr-note">{tr("pr.solution", { move: <b>{fig(move.best_san)}</b> })}</p>
      )}
      <div className="coach-actions">
        {(practice.state === "wrong") && <button className="btn small" onClick={onRetry}>{t("pr.again")}</button>}
        {(practice.state === "think" || practice.state === "wrong") && (
          <button className="btn small" onClick={onSolution}>{t("pr.show_solution")}</button>
        )}
        {(practice.state === "right" || practice.state === "solution") && (
          <button className="btn small primary" onClick={onNext}>{t("pr.next")}</button>
        )}
      </div>
    </div>
  );
}

