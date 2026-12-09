import { fmtScore } from "../classes";
import { fig } from "../notation";
import { t } from "../i18n";
import type { Line } from "../types";

interface Props {
  lines: Line[];
  depth?: number;
  loading?: boolean;
  onPlay?: (line: Line) => void;
}

export function EngineLines({ lines, depth, loading, onPlay }: Props) {
  return (
    <div className="engine-lines">
      <div className="el-head">
        <span>Stockfish</span>
        <span className="muted small">{loading ? t("lines.computing") : depth ? t("common.depth", { n: depth }) : ""}</span>
      </div>
      {lines.length === 0 && !loading && <div className="muted small el-empty">{t("lines.none")}</div>}
      {lines.map((l, i) => (
        <button key={i} className="el-line" onClick={() => onPlay?.(l)} title={t("lines.play")}>
          <span className={`el-score ${l.cp >= 0 ? "pos" : "neg"}`}>{fmtScore(l.cp, l.mate)}</span>
          <span className="el-pv">{l.pv_san.slice(0, 8).map(fig).join(" ")}</span>
        </button>
      ))}
    </div>
  );
}
