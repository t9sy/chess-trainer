import { StrictMode, useEffect, useState } from "react";
import { api } from "./api";
import { setLanguage } from "./i18n";
import { createRoot } from "react-dom/client";
import { Courses } from "./pages/Courses";
import { CoursePlayer } from "./pages/CoursePlayer";
import { Library } from "./pages/Library";
import { Review } from "./pages/Review";
import "./styles.css";

type Route =
  | { page: "library" }
  | { page: "review"; id: string; practice?: boolean }
  | { page: "courses" }
  | { page: "course"; id: string };

function parseHash(): Route {
  const g = location.hash.match(/^#\/game\/([^/?]+)(\?practice)?/);
  if (g) return { page: "review", id: decodeURIComponent(g[1]), practice: !!g[2] };
  const c = location.hash.match(/^#\/courses\/([^/?]+)/);
  if (c) return { page: "course", id: decodeURIComponent(c[1]) };
  if (location.hash === "#/courses") return { page: "courses" };
  return { page: "library" };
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
  if (route.page === "course")
    return <CoursePlayer key={route.id + lang} courseId={route.id}
      onBack={() => { location.hash = "#/courses"; }}
      onOpenCourse={(id) => { location.hash = `#/courses/${encodeURIComponent(id)}`; }} />;
  if (route.page === "courses")
    return <Courses key={lang}
      onOpenCourse={(id) => { location.hash = `#/courses/${encodeURIComponent(id)}`; }}
      onGoLibrary={() => { location.hash = "#/"; }} />;
  return <Library key={lang}
    onOpen={(id, practice) => { location.hash = `#/game/${encodeURIComponent(id)}${practice ? "?practice" : ""}`; }}
    onOpenCourses={() => { location.hash = "#/courses"; }} />;
}

const start = () => createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
api.config()
  .then((c) => setLanguage(c.language))
  .catch(() => setLanguage(navigator.language.startsWith("de") ? "de" : "en-US"))
  .finally(start);
