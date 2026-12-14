import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { LanguagePicker } from "../components/LanguagePicker";
import { t } from "../i18n";
import type { Course, CourseCategory } from "../types";

interface Props {
  onOpenCourse: (id: string) => void;
  onGoLibrary: () => void;
}

type Filter = "all" | CourseCategory;
const FILTERS: Filter[] = ["all", "basics", "tactics", "patterns", "mates"];

export function Courses({ onOpenCourse, onGoLibrary }: Props) {
  const [courses, setCourses] = useState<Course[] | null>(null);
  const [completed, setCompleted] = useState<Set<string>>(new Set());
  const [filter, setFilter] = useState<Filter>("all");
  const [langSetting, setLangSetting] = useState<string | null>(null);
  const [confirmReset, setConfirmReset] = useState(false);

  useEffect(() => {
    api.courses()
      .then((r) => {
        setCourses(r.courses);
        setCompleted(new Set(r.completed));
      })
      .catch(() => setCourses([]));
    api.config()
      .then((c) => setLangSetting(c.language_setting))
      .catch(() => setLangSetting("auto"));
  }, []);

  const stats = useMemo(() => {
    const list = courses || [];
    let totalLessons = 0;
    let doneLessons = 0;
    let doneCourses = 0;
    let nextCourse: Course | null = null;
    for (const c of list) {
      totalLessons += c.lessons.length;
      const done = c.lessons.filter((l) => completed.has(l.id)).length;
      doneLessons += done;
      if (c.lessons.length > 0 && done === c.lessons.length) doneCourses++;
      else if (!nextCourse) nextCourse = c;
    }
    return { totalLessons, doneLessons, totalCourses: list.length, doneCourses, nextCourse };
  }, [courses, completed]);

  const visible = useMemo(
    () => (courses || []).filter((c) => filter === "all" || c.category === filter),
    [courses, filter],
  );

  const resetAll = async () => {
    const r = await api.resetCourseProgress().catch(() => null);
    if (r) setCompleted(new Set(r.completed));
    setConfirmReset(false);
  };

  return (
    <div className="library">
      <header className="topbar">
        <div className="brand-nav">
          <div className="brand">♞ Chess Trainer</div>
          <nav className="topnav">
            <button className="nav-tab" onClick={onGoLibrary}>{t("nav.games")}</button>
            <button className="nav-tab active">{t("nav.courses")}</button>
          </nav>
        </div>
        <div className="topbar-right">
          {langSetting !== null && <LanguagePicker setting={langSetting} />}
        </div>
      </header>

      <section className="courses-hero">
        <div className="ch-main">
          <h2>🎓 {t("courses.title")}</h2>
          <p className="muted small">{t("courses.subtitle")}</p>
        </div>
        <div className="ch-actions">
          {stats.nextCourse && (
            <button className="btn primary" onClick={() => onOpenCourse(stats.nextCourse!.id)}>
              {stats.doneLessons > 0 ? t("courses.continue") : t("courses.start")}
            </button>
          )}
          {stats.doneLessons > 0 && (
            confirmReset ? (
              <>
                <button className="btn small danger" onClick={resetAll}>{t("courses.reset_confirm")}</button>
                <button className="btn small ghost" onClick={() => setConfirmReset(false)}>{t("common.cancel")}</button>
              </>
            ) : (
              <button className="btn ghost small" onClick={() => setConfirmReset(true)}>{t("courses.reset_all")}</button>
            )
          )}
        </div>
      </section>

      <section className="stats">
        <div className="stat">
          <div className="stat-val">{stats.doneLessons} / {stats.totalLessons}</div>
          <div className="stat-label muted small">{t("courses.stat_lessons")}</div>
        </div>
        <div className="stat">
          <div className="stat-val">{stats.doneCourses} / {stats.totalCourses}</div>
          <div className="stat-label muted small">{t("courses.stat_courses")}</div>
        </div>
        <div className="stat">
          <div className="stat-val">
            {stats.totalLessons ? `${Math.round((stats.doneLessons / stats.totalLessons) * 100)} %` : "0 %"}
          </div>
          <div className="stat-label muted small">{t("courses.stat_progress")}</div>
        </div>
      </section>

      <div className="filters">
        {FILTERS.map((f) => (
          <button key={f} className={`chip ${filter === f ? "active" : ""}`} onClick={() => setFilter(f)}>
            {t(`courses.cat_${f}`)}
          </button>
        ))}
      </div>

      {courses === null ? (
        <p className="muted pad">{t("common.loading")}</p>
      ) : (
        <div className="course-grid">
          {visible.map((c) => {
            const done = c.lessons.filter((l) => completed.has(l.id)).length;
            const total = c.lessons.length;
            const pct = total ? Math.round((done / total) * 100) : 0;
            const finished = total > 0 && done === total;
            return (
              <button key={c.id} className={`course-card ${finished ? "done" : ""}`} onClick={() => onOpenCourse(c.id)}>
                <div className="cc-top">
                  <span className="cc-icon">{c.icon}</span>
                  <span className={`diff-pill ${c.difficulty}`}>{t(`courses.diff_${c.difficulty}`)}</span>
                  {finished && <span className="pill green small">✓ {t("courses.completed")}</span>}
                </div>
                <div className="cc-title">{t(c.title_key)}</div>
                <p className="cc-desc muted small">{t(c.desc_key)}</p>
                <div className="cc-foot">
                  <div className="cc-bar">
                    <div className="cc-bar-fill" style={{ width: `${pct}%` }} />
                  </div>
                  <span className="muted small">{t("courses.lessons_done", { a: done, b: total })}</span>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
