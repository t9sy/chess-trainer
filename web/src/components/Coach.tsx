import { Badge } from "./Badge";
import { CLS, clsSentence, fmtScore } from "../classes";
import { t } from "../i18n";
import { fig } from "../notation";
import type { MoveInfo, Position } from "../types";

interface Props {
  move: MoveInfo;
  after: Position;
  onShowBest: () => void;
  onRetry: () => void;
}

const mate = (n: number) => t("common.mate_in", { n });

export function coachText(m: MoveInfo): string[] {
  const out: string[] = [];
  const best = m.best_san ? fig(m.best_san) : "";
  const differs = m.best_uci && m.best_uci !== m.uci;
  switch (m.cls) {
    case "book":
      if (m.opening) out.push(`${m.opening.name} (${m.opening.eco})`);
      break;
    case "brilliant":
      out.push(t(m.sacrifice ? "coach.sacrifice" : "coach.brilliant"));
      break;
    case "great":
      out.push(t("coach.great"));
      break;
    case "best":
      if (differs && best) out.push(t("coach.equal", { best }));
      break;
    case "excellent":
    case "good":
      if (differs && best) out.push(t("coach.best_was", { best }));
      break;
    case "miss":
      if (m.missed_mate) out.push(t("coach.mate_with", { mate: mate(m.missed_mate), best }));
      else out.push(t("coach.punish", { best }));
      break;
    default:
      if (best) out.push(t("coach.better_was", { best }));
  }
  if (m.allows_mate) out.push(t("coach.allows_mate", { mate: mate(m.allows_mate) }));
  if (m.missed_mate && m.cls !== "miss") out.push(t("coach.missed_mate", { mate: mate(m.missed_mate) }));
  if (["inaccuracy", "mistake", "blunder", "miss"].includes(m.cls) && m.loss >= 1)
    out.push(t("coach.win_loss", { n: Math.round(m.loss) }));
  return out;
}

export function Coach({ move, after, onShowBest, onRetry }: Props) {
  const meta = CLS[move.cls];
  const bad = ["inaccuracy", "mistake", "blunder", "miss"].includes(move.cls);
  const differs = move.best_uci && move.best_uci !== move.uci && move.cls !== "book";
  return (
    <div className="coach" style={{ borderColor: meta.color + "66" }}>
      <div className="coach-head">
        <Badge cls={move.cls} size={30} />
        <div className="coach-title">
          {clsSentence(move.cls, <b>{fig(move.san)}</b>)}
        </div>
        <span className="coach-eval">{fmtScore(after.cp, after.mate)}</span>
      </div>
      {coachText(move).map((t, i) => (
        <p key={i} className="coach-line">{t}</p>
      ))}
      {(differs || bad) && (
        <div className="coach-actions">
          {differs && <button className="btn small" onClick={onShowBest}>{t("coach.show_best")}</button>}
          {bad && <button className="btn small primary" onClick={onRetry}>{t("coach.retry")}</button>}
        </div>
      )}
    </div>
  );
}
