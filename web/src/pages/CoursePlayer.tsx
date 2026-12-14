import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Chess } from "chess.js";
import { api } from "../api";
import { Board, type Arrow } from "../components/Board";
import { currentLanguage, t } from "../i18n";
import { fig } from "../notation";
import type { Color, Course, CourseLesson, LocalizedText } from "../types";

interface Props {
  courseId: string;
  onBack: () => void;
  onOpenCourse: (id: string) => void;
}

const sq = (uci: string): [string, string] => [uci.slice(0, 2), uci.slice(2, 4)];

function pickText(txt: LocalizedText): string {
  const lang = currentLanguage();
  if (lang === "de" && txt.de) return txt.de;
  return txt[lang] || txt.en;
}

function applyUci(fen: string, uci: string): { fen: string; san: string; checkmate: boolean } | null {
  try {
    const c = new Chess(fen);
    const m = c.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] || undefined });
    return { fen: c.fen(), san: m.san, checkmate: c.isCheckmate() };
  } catch {
    return null;
  }
}

function sanFor(fen: string, uci: string): string {
  return applyUci(fen, uci)?.san ?? uci;
}

function playerColorOf(lesson: CourseLesson): Color {
  const c = new Chess(lesson.fen);
  if (lesson.setup_move) {
    const u = lesson.setup_move;
    try {
      c.move({ from: u.slice(0, 2), to: u.slice(2, 4), promotion: u[4] || undefined });
    } catch { /* ignore */ }
  }
  return c.turn() === "w" ? "white" : "black";
}

type LessonState = "setup" | "play" | "opponent" | "wrong" | "solved";

export function CoursePlayer({ courseId, onBack, onOpenCourse }: Props) {
  const [courses, setCourses] = useState<Course[] | null>(null);
  const [completed, setCompleted] = useState<Set<string>>(new Set());
  const [lessonIdx, setLessonIdx] = useState(0);
  const [initialized, setInitialized] = useState(false);

  const [fen, setFen] = useState("");
  const [lastMove, setLastMove] = useState<[string, string] | null>(null);
  const [step, setStep] = useState(0);
  const [state, setState] = useState<LessonState>("play");
  const [wrongUci, setWrongUci] = useState<string | null>(null);
  const [hintLevel, setHintLevel] = useState<0 | 1 | 2>(0);
  const [playedSans, setPlayedSans] = useState<string[]>([]);
  const [orientation, setOrientation] = useState<Color>("white");
  const [snapTick, setSnapTick] = useState(0);
  const [goodFlash, setGoodFlash] = useState(false);

  const timerRef = useRef<number | null>(null);
  const clearTimer = () => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  };

  useEffect(() => {
    api.courses()
      .then((r) => {
        setCourses(r.courses);
        const done = new Set(r.completed);
        setCompleted(done);
        const c = r.courses.find((x) => x.id === courseId);
        if (c) {
          const firstTodo = c.lessons.findIndex((l) => !done.has(l.id));
          setLessonIdx(firstTodo >= 0 ? firstTodo : 0);
        }
        setInitialized(true);
      })
      .catch(() => {
        setCourses([]);
        setInitialized(true);
      });
  }, [courseId]);

  const course = useMemo(() => courses?.find((c) => c.id === courseId) ?? null, [courses, courseId]);
  const nextCourse = useMemo(() => {
    if (!courses || !course) return null;
    const i = courses.findIndex((c) => c.id === course.id);
    return i >= 0 && i + 1 < courses.length ? courses[i + 1] : null;
  }, [courses, course]);
  const lesson = course?.lessons[lessonIdx] ?? null;

  const startLesson = useCallback((les: CourseLesson) => {
    clearTimer();
    setStep(0);
    setWrongUci(null);
    setHintLevel(0);
    setPlayedSans([]);
    setGoodFlash(false);
    setOrientation(playerColorOf(les));

    if (les.setup_move) {
      setFen(les.fen);
      setLastMove(null);
      setState("setup");
      const u = les.setup_move;
      timerRef.current = window.setTimeout(() => {
        const res = applyUci(les.fen, u);
        if (res) {
          setFen(res.fen);
          setLastMove(sq(u));
        }
        setState("play");
      }, 420);
    } else {
      setFen(les.fen);
      setLastMove(null);
      setState("play");
    }
  }, []);

  useEffect(() => {
    if (initialized && lesson) startLesson(lesson);
    return clearTimer;
  }, [initialized, lesson, startLesson]);

  const onBoardMove = (uci: string) => {
    if (!lesson || (state !== "play" && state !== "wrong")) return;
    const expected = lesson.moves[step];
    const res = applyUci(fen, uci);
    if (!res) {
      setSnapTick((n) => n + 1);
      return;
    }

    const isLast = step >= lesson.moves.length - 1;
    // Letzter Zug einer Matt-Aufgabe: jedes echte Schachmatt akzeptieren (z. B. Kd2# und O-O-O# bei Lasker-Thomas)
    const isCorrect = uci === expected || (isLast && !!lesson.mate_in && res.checkmate);

    if (!isCorrect) {
      setWrongUci(uci);
      setState("wrong");
      setGoodFlash(false);
      setSnapTick((n) => n + 1);
      return;
    }

    setWrongUci(null);
    setHintLevel(0);
    setFen(res.fen);
    setLastMove(sq(uci));
    setPlayedSans((prev) => [...prev, res.san]);

    if (isLast) {
      setState("solved");
      setGoodFlash(false);
      setCompleted((prev) => {
        const next = new Set(prev);
        next.add(lesson.id);
        return next;
      });
      api.markLesson(lesson.id, true)
        .then((r) => setCompleted(new Set(r.completed)))
        .catch(() => {});
      return;
    }

    // Mehrzügige Aufgabe: Gegnerantwort automatisch nach kurzer Pause spielen
    setState("opponent");
    setGoodFlash(true);
    const oppUci = lesson.moves[step + 1];
    const nextFen = res.fen;
    timerRef.current = window.setTimeout(() => {
      const opp = applyUci(nextFen, oppUci);
      if (opp) {
        setFen(opp.fen);
        setLastMove(sq(oppUci));
        setPlayedSans((prev) => [...prev, opp.san]);
      }
      setStep((s) => s + 2);
      setState("play");
    }, 450);
  };

  const goLesson = useCallback((idx: number) => {
    if (!course) return;
    setLessonIdx(Math.max(0, Math.min(course.lessons.length - 1, idx)));
  }, [course]);

  // Tastenkürzel
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.tagName === "TEXTAREA") return;
      if (e.key === "f") setOrientation((o) => (o === "white" ? "black" : "white"));
      else if (e.key === "r" && lesson) startLesson(lesson);
      else if (e.key === "h" && (state === "play" || state === "wrong")) {
        setHintLevel((h) => (h < 2 ? ((h + 1) as 1 | 2) : 2));
      } else if ((e.key === "Enter" || e.key === "ArrowRight") && state === "solved" && course && lessonIdx + 1 < course.lessons.length) {
        goLesson(lessonIdx + 1);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [lesson, startLesson, state, course, lessonIdx, goLesson]);

  if (courses === null) return <div className="page-msg">{t("common.loading")}</div>;
  if (!course || !lesson) {
    return (
      <div className="page-msg">
        {t("err.not_found")} <button className="btn" onClick={onBack}>{t("courses.back")}</button>
      </div>
    );
  }

  const expectedUci = lesson.moves[step] ?? "";
  const expectedSan = fen && expectedUci ? sanFor(fen, expectedUci) : "";
  const arrows: Arrow[] = [];
  if (state === "wrong" && wrongUci) {
    arrows.push({ from: wrongUci.slice(0, 2), to: wrongUci.slice(2, 4), brush: "red" });
  }
  if ((state === "play" || state === "wrong") && expectedUci) {
    if (hintLevel === 1) {
      arrows.push({ from: expectedUci.slice(0, 2), brush: "yellow" });
    } else if (hintLevel === 2) {
      arrows.push({ from: expectedUci.slice(0, 2), to: expectedUci.slice(2, 4), brush: "green" });
    }
  }

  const badge = state === "solved" && lastMove ? { square: lastMove[1], cls: "best" as const } : null;
  const playerColor = playerColorOf(lesson);
  const doneInCourse = course.lessons.filter((l) => completed.has(l.id)).length;
  const allDone = doneInCourse === course.lessons.length;
  const hasNext = lessonIdx + 1 < course.lessons.length;
  const movesTotal = Math.ceil(lesson.moves.length / 2);
  const movesDone = Math.min(movesTotal, Math.floor(step / 2) + (state === "solved" || state === "opponent" ? 1 : 0));

  return (
    <div className="review">
      <header className="topbar">
        <button className="btn ghost" onClick={onBack}>{t("courses.back")}</button>
        <div className="tb-title">
          {course.icon} {t(course.title_key)}
        </div>
        <div className="tb-right muted small">
          {t("courses.lesson_of", { a: lessonIdx + 1, b: course.lessons.length })}
        </div>
      </header>

      <div className="review-main">
        <div className="board-col">
          <div className="playerbar course-bar">
            <span className={`pcolor ${orientation === "white" ? "black" : "white"}`} />
            <span className="pname">{t("common.opponent")}</span>
            {lesson.mate_in && (
              <span className="pill blue small">{t("common.mate_in", { n: lesson.mate_in })}</span>
            )}
          </div>
          <div className="board-row">
            {fen && (
              <Board
                fen={fen}
                orientation={orientation}
                lastMove={lastMove}
                arrows={arrows}
                badge={badge}
                movable={state === "play" || state === "wrong"}
                askPromotion={true}
                snapTick={snapTick}
                onMove={onBoardMove}
              />
            )}
          </div>
          <div className="playerbar course-bar">
            <span className={`pcolor ${orientation}`} />
            <span className="pname">
              {t(playerColor === "white" ? "ov.to_move.white" : "ov.to_move.black")}
            </span>
            {movesTotal > 1 && (
              <span className="pacc">{t("courses.step_progress", { a: movesDone, b: movesTotal })}</span>
            )}
          </div>
        </div>

        <aside className="panel">
          <div className={`coach course-coach ${state === "solved" ? "solved" : state === "wrong" ? "wrong" : ""}`}>
            <div className="coach-head">
              <div className="coach-title">
                <b>{pickText(lesson.title)}</b>
              </div>
              {completed.has(lesson.id) && <span className="pill green small">✓</span>}
            </div>

            <p className="coach-line">
              {state === "solved" ? pickText(lesson.explanation) : pickText(lesson.intro)}
            </p>

            {state === "wrong" && (
              <p className="pr-note bad course-feedback">✗ {t("courses.wrong")}</p>
            )}
            {goodFlash && state !== "solved" && (
              <p className="pr-note ok course-feedback">✓ {t("courses.good_continue")}</p>
            )}
            {state === "solved" && (
              <p className="pr-note ok course-feedback">✓ {t("courses.solved_banner")}</p>
            )}

            {hintLevel >= 1 && (state === "play" || state === "wrong") && (
              <div className="course-hint">
                <div>💡 {pickText(lesson.hint)}</div>
                {hintLevel === 2 && expectedSan && (
                  <div className="course-sol">{t("pr.solution", { move: fig(expectedSan) })}</div>
                )}
              </div>
            )}

            <div className="coach-actions">
              {(state === "play" || state === "wrong") && (
                <>
                  {hintLevel < 1 && (
                    <button className="btn small" onClick={() => setHintLevel(1)}>💡 {t("courses.hint")}</button>
                  )}
                  {hintLevel === 1 && (
                    <button className="btn small" onClick={() => setHintLevel(2)}>👁 {t("courses.show_move")}</button>
                  )}
                  <button className="btn small ghost" onClick={() => startLesson(lesson)}>↺ {t("courses.reset")}</button>
                </>
              )}
              {state === "solved" && (
                <>
                  {hasNext ? (
                    <button className="btn primary small" onClick={() => goLesson(lessonIdx + 1)}>
                      {t("courses.next_lesson")}
                    </button>
                  ) : nextCourse ? (
                    <button className="btn primary small" onClick={() => onOpenCourse(nextCourse.id)}>
                      {t("courses.next_course")}
                    </button>
                  ) : (
                    <button className="btn primary small" onClick={onBack}>
                      {t("courses.back")}
                    </button>
                  )}
                  <button className="btn small" onClick={() => startLesson(lesson)}>↺ {t("courses.replay")}</button>
                </>
              )}
            </div>
          </div>

          {allDone && state === "solved" && !hasNext && (
            <div className="course-complete">
              🎉 <b>{t("courses.course_complete")}</b>
            </div>
          )}

          {playedSans.length > 0 && (
            <div className="course-moves">
              <div className="muted small">{t("courses.moves_played")}</div>
              <div className="var-moves">
                {playedSans.map((s, i) => (
                  <span key={i} className={`chip ${i % 2 === 0 ? "active" : ""}`}>
                    {i % 2 === 0 ? `${Math.floor(i / 2) + 1}. ` : ""}{fig(s)}
                  </span>
                ))}
              </div>
            </div>
          )}

          <div className="lesson-list">
            <div className="ll-head muted small">
              <span>{t("courses.lessons_label")}</span>
              <span>{doneInCourse} / {course.lessons.length}</span>
            </div>
            {course.lessons.map((les, idx) => {
              const done = completed.has(les.id);
              const active = idx === lessonIdx;
              return (
                <button
                  key={les.id}
                  className={`ll-item ${active ? "active" : ""} ${done ? "done" : ""}`}
                  onClick={() => goLesson(idx)}
                >
                  <span className="ll-check">{done ? "✓" : idx + 1}</span>
                  <span className="ll-name">{pickText(les.title)}</span>
                  {les.mate_in && <span className="ll-tag">M{les.mate_in}</span>}
                </button>
              );
            })}
          </div>

          <nav className="navbar">
            <button className="btn icon" onClick={() => goLesson(lessonIdx - 1)} disabled={lessonIdx === 0} title={t("courses.prev_lesson")}>◀</button>
            <button className="btn icon" onClick={() => startLesson(lesson)} title={t("courses.reset")}>↺</button>
            <button className="btn icon" onClick={() => setOrientation((o) => (o === "white" ? "black" : "white"))} title={t("nav.flip")}>⇅</button>
            <button className="btn icon" onClick={() => goLesson(lessonIdx + 1)} disabled={!hasNext} title={t("courses.next_lesson")}>▶</button>
          </nav>
        </aside>
      </div>
    </div>
  );
}
