import { t } from "./i18n";

export interface AppConfig { engine_ok: boolean; language: string; language_setting: string }

import type { AccountsConfig, CoursesResponse, GameDetail, GameListItem, HotkeyMap, JobStatus, LiveEval, LiveStatus, SyncStatus } from "./types";

async function req<T>(method: string, url: string, body?: unknown): Promise<T> {
  const res = await fetch(url, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || t("common.http_error", { status: res.status }));
  return data as T;
}

export const api = {
  games: () => req<GameListItem[]>("GET", "/api/games"),
  game: (id: string) => req<GameDetail>("GET", `/api/games/${encodeURIComponent(id)}`),
  importPgn: (pgn: string) => req<{ id: string }>("POST", "/api/games/import", { pgn }),
  remove: (id: string) => req<{ ok: boolean }>("DELETE", `/api/games/${encodeURIComponent(id)}`),
  analyze: (id: string, preset: string) =>
    req<JobStatus>("POST", `/api/games/${encodeURIComponent(id)}/analyze`, { preset }),
  status: (id: string) => req<JobStatus>("GET", `/api/games/${encodeURIComponent(id)}/status`),
  evaluate: (fen: string, multipv = 3) => req<LiveEval>("POST", "/api/eval", { fen, multipv }),
  config: () => req<AppConfig>("GET", "/api/config"),
  setLanguage: (language: string) => req<AppConfig>("POST", "/api/config", { language }),
  live: () => req<LiveStatus>("GET", "/api/live"),
  calibrate: () => req<{ ok: boolean; auto?: boolean; error?: string }>("POST", "/api/live/calibrate"),
  startOverlay: () => req<{ ok: boolean; blocked?: boolean; site?: string; ts?: number; error?: string }>("POST", "/api/live/start"),
  stopOverlay: () => req<{ ok: boolean }>("POST", "/api/live/stop"),
  openGamesFolder: () => req<{ ok: boolean }>("POST", "/api/open-games-folder"),
  courses: () => req<CoursesResponse>("GET", "/api/courses"),
  markLesson: (lesson_id: string, completed = true) =>
    req<{ completed: string[] }>("POST", "/api/courses/progress", { lesson_id, completed }),
  resetCourseProgress: (course_id?: string) =>
    req<{ completed: string[] }>("POST", "/api/courses/progress", { reset: true, course_id }),
  saveHotkeys: (hotkeys: Partial<HotkeyMap>) =>
    req<{ hotkeys: HotkeyMap }>("POST", "/api/hotkeys", { hotkeys }),
  resetHotkeys: () =>
    req<{ hotkeys: HotkeyMap }>("POST", "/api/hotkeys", { reset: true }),
  accounts: () => req<AccountsConfig>("GET", "/api/accounts"),
  saveAccounts: (payload: { lichess_user: string; chesscom_user: string; sync_limit: number; auto_analyze: boolean; sync?: boolean }) =>
    req<AccountsConfig>("POST", "/api/accounts", payload),
  syncAccounts: () => req<SyncStatus>("POST", "/api/accounts/sync", {}),
};
