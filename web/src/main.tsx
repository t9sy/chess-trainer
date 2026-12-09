import { StrictMode, useEffect, useState } from "react";
import { api } from "./api";
import { setLanguage } from "./i18n";
import { createRoot } from "react-dom/client";
import { Library } from "./pages/Library";
import { Review } from "./pages/Review";
import "./styles.css";

type Route = { page: "library" } | { page: "review"; id: string; practice?: boolean };

function parseHash(): Route {
  const m = location.hash.match(/^#\/game\/([^/?]+)(\?practice)?/);
  return m ? { page: "review", id: decodeURIComponent(m[1]), practice: !!m[2] } : { page: "library" };
}

function App() {
  const [route, setRoute] = useState<Route>(parseHash);
  const [lang, setLang] = useState(0); // erzwingt Neuaufbau nach Sprachwechsel
  useEffect(() => {
    const on = () => setRoute(parseHash());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);

  useEffect(() => {
    const on = () => setLang((n) => n + 1);
    window.addEventListener("ct-language", on);
    return () => window.removeEventListener("ct-language", on);
  }, []);

  if (route.page === "review")
    return <Review key={route.id + (route.practice ? "p" : "") + lang} id={route.id} startPractice={route.practice}
      onBack={() => { location.hash = "#/"; }} />;
  return <Library key={lang} onOpen={(id, practice) => { location.hash = `#/game/${encodeURIComponent(id)}${practice ? "?practice" : ""}`; }} />;
}

const start = () => createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
api.config()
  .then((c) => setLanguage(c.language))
  .catch(() => setLanguage(navigator.language.startsWith("de") ? "de" : "en-US"))
  .finally(start);
