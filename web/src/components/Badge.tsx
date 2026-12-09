import { CLS, clsLabel } from "../classes";
import type { Cls } from "../types";

function Icon({ name }: { name: string }) {
  if (name === "star")
    return (
      <svg viewBox="0 0 24 24" width="62%" height="62%">
        <path fill="#fff" d="M12 2.5l2.9 6.1 6.6.8-4.9 4.6 1.3 6.6L12 17.3l-5.9 3.3 1.3-6.6-4.9-4.6 6.6-.8z" />
      </svg>
    );
  if (name === "check" || name === "check2")
    return (
      <svg viewBox="0 0 24 24" width="62%" height="62%">
        <path fill="none" stroke="#fff" strokeWidth={name === "check2" ? 3.6 : 3} strokeLinecap="round"
          strokeLinejoin="round" d="M5 12.5l4.5 4.5L19 7.5" />
      </svg>
    );
  if (name === "book")
    return (
      <svg viewBox="0 0 24 24" width="60%" height="60%">
        <path fill="#fff" d="M4 5.5C6.5 4.3 9.3 4.3 11.2 5.8v13.3c-1.9-1.4-4.7-1.4-7.2-.2zM20 5.5c-2.5-1.2-5.3-1.2-7.2.3v13.3c1.9-1.4 4.7-1.4 7.2-.2z" />
      </svg>
    );
  return null;
}

export function Badge({ cls, size = 20 }: { cls: Cls; size?: number }) {
  const m = CLS[cls];
  const isIcon = ["star", "check", "check2", "book"].includes(m.symbol);
  return (
    <span
      className="badge"
      title={clsLabel(cls)}
      style={{ width: size, height: size, background: m.color, fontSize: size * (m.symbol.length > 1 ? 0.48 : 0.6) }}
    >
      {isIcon ? <Icon name={m.symbol} /> : m.symbol}
    </span>
  );
}
