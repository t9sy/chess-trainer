import { useState } from "react";
import { api } from "../api";
import { LANGUAGES, currentLanguage, setLanguage, t } from "../i18n";

/** Sprachauswahl; speichert in config.json, damit Overlay und Einstellungen dieselbe Sprache nutzen. */
export function LanguagePicker({ setting }: { setting: string }) {
  const [value, setValue] = useState(setting || "auto");
  const change = async (v: string) => {
    setValue(v);
    try {
      const c = await api.setLanguage(v);
      setLanguage(c.language);
    } catch {
      if (v !== "auto") setLanguage(v);
    }
    window.dispatchEvent(new Event("ct-language"));
  };
  return (
    <label className="lang-picker" title={t("lang.label")}>
      <span aria-hidden>🌐</span>
      <select value={value} onChange={(e) => change(e.target.value)} aria-label={t("lang.label")}>
        <option value="auto">{t("lang.auto")}</option>
        {LANGUAGES.map((l) => (
          <option key={l.code} value={l.code} lang={l.code}>{l.name}</option>
        ))}
      </select>
      <span className="sr-only">{currentLanguage()}</span>
    </label>
  );
}
