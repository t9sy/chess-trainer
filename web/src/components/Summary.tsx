import { Badge } from "./Badge";
import { CLS, CLS_ORDER, PHASES, clsLabel } from "../classes";
import { t } from "../i18n";
import type { Analysis } from "../types";

function phaseIcon(acc: number | null) {
  if (acc === null) return <span className="ph-none">–</span>;
  const cls = acc >= 90 ? "best" : acc >= 80 ? "excellent" : acc >= 70 ? "good" : acc >= 55 ? "inaccuracy" : acc >= 40 ? "mistake" : "blunder";
  return (
    <span className="ph-val">
      <Badge cls={cls} size={18} /> {acc.toFixed(0)}
    </span>
  );
}

export function Summary({ a, white, black }: { a: Analysis; white: string; black: string }) {
  const s = a.summary;
  return (
    <div className="summary">
      <table className="sum-table">
        <thead>
          <tr>
            <th />
            <th className="sum-name">{white}</th>
            <th />
            <th className="sum-name">{black}</th>
          </tr>
        </thead>
        <tbody>
          {CLS_ORDER.map((c) => {
            const w = s.white.counts[c] || 0;
            const b = s.black.counts[c] || 0;
            return (
              <tr key={c} className={w + b === 0 ? "dim" : ""}>
                <td className="sum-label" style={{ color: CLS[c].color }}>{clsLabel(c)}</td>
                <td className="sum-num">{w}</td>
                <td className="sum-badge"><Badge cls={c} size={20} /></td>
                <td className="sum-num">{b}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <div className="phases">
        {PHASES.map((k) => (
          <div className="phase-row" key={k}>
            <span className="ph-left">{phaseIcon(s.white.phases[k])}</span>
            <span className="ph-label">{t(`phase.${k}`)}</span>
            <span className="ph-right">{phaseIcon(s.black.phases[k])}</span>
          </div>
        ))}
      </div>
      <p className="muted small">{t("sum.footer", { n: a.depth })}</p>
    </div>
  );
}
