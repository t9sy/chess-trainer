export type Cls =
  | "brilliant" | "great" | "best" | "excellent" | "good" | "book"
  | "inaccuracy" | "mistake" | "miss" | "blunder";

export type Color = "white" | "black";

export interface Line {
  uci: string;
  san: string;
  cp: number;
  mate: number | null;
  pv_san: string[];
  pv_uci: string[];
}

export interface Position {
  fen: string;
  cp: number;
  mate: number | null;
  win: number; // Gewinnchance Weiß 0-100
  lines: Line[];
  depth: number;
}

export interface Opening { eco: string; name: string }

export interface MoveInfo {
  ply: number;
  san: string;
  uci: string;
  color: Color;
  cls: Cls;
  loss: number;
  acc: number;
  win_before: number;
  win_after: number;
  best_san: string | null;
  best_uci: string | null;
  phase: "opening" | "middlegame" | "endgame";
  opening: Opening | null;
  sacrifice: boolean;
  allows_mate: number | null;
  missed_mate: number | null;
}

export interface SideSummary {
  accuracy: number | null;
  counts: Partial<Record<Cls, number>>;
  phases: { opening: number | null; middlegame: number | null; endgame: number | null };
}

export interface Analysis {
  version: number;
  preset: string;
  depth: number;
  headers: Record<string, string>;
  start_fen: string;
  opening: Opening | null;
  positions: Position[];
  moves: MoveInfo[];
  summary: { white: SideSummary; black: SideSummary };
}

export interface JobStatus {
  state: "idle" | "queued" | "running" | "done" | "error";
  progress: number;
  preset?: string;
  error?: string;
}

export interface GameListItem {
  id: string;
  white: string;
  black: string;
  result: string;
  date: string;
  time: string;
  event: string;
  site: string;
  me: Color | null;
  plies: number;
  analyzed: boolean;
  accuracy?: { white: number | null; black: number | null };
  opening?: Opening | null;
  status?: JobStatus;
}

export interface GameDetail {
  id: string;
  pgn: string;
  headers: Record<string, string>;
  analysis: Analysis | null;
  status: JobStatus;
}

export interface LiveEval extends Position {
  opening: Opening | null;
  book: boolean;
}

export type HotkeyAction =
  | "settings"
  | "reveal"
  | "toggle"
  | "flip_turn"
  | "flip_board"
  | "reset"
  | "quit";

export type HotkeyMap = Record<HotkeyAction, string>;

export interface LiveStatus {
  engine_ok: boolean;
  calibrated: boolean;
  board: { left: number; top: number; width: number; height: number } | null;
  overlay_running: boolean;
  calibrating: boolean;
  games_dir: string;
  frozen: boolean;
  hotkeys?: HotkeyMap;
  blocked?: { site: string; ts: number } | null;
  online_match?: string | null;
}

export type LocalizedText = { en: string; de?: string; [k: string]: string | undefined };
export type CourseCategory = "basics" | "tactics" | "patterns" | "mates";
export type CourseDifficulty = "beginner" | "intermediate" | "advanced" | "master";

export interface CourseLesson {
  id: string;
  title: LocalizedText;
  intro: LocalizedText;
  hint: LocalizedText;
  explanation: LocalizedText;
  fen: string;
  setup_move?: string;
  moves: string[];
  mate_in?: number | null;
}

export interface Course {
  id: string;
  category: CourseCategory;
  difficulty: CourseDifficulty;
  icon: string;
  title_key: string;
  desc_key: string;
  lessons: CourseLesson[];
}

export interface CoursesResponse {
  courses: Course[];
  completed: string[];
}

export interface SyncStatus {
  state: "idle" | "syncing" | "done" | "error";
  imported: number;
  checked: number;
  errors: Record<string, string>;
  last_sync: string | null;
}

export interface AccountsConfig {
  lichess_user: string;
  chesscom_user: string;
  sync_limit: number;
  auto_analyze: boolean;
  sync: SyncStatus;
}
