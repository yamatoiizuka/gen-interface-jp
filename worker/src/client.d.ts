export interface CoverageResult {
  supported: boolean;
  /** Distinct missing characters in order of first appearance. */
  missing: string[];
  /** Fraction of supported code points (0–1), including repetitions. */
  coverage: number;
}

/**
 * jis1 includes kana, Latin, digits, spaces, symbols and JIS level 1 kanji.
 * jis2 adds all JIS level 2 kanji to jis1.
 */
export type Preset = "jis1" | "jis2";

/** Check the full release or one UI preset offline. CR, LF and tabs are ignored. */
export function check(text: string, options?: { preset?: Preset }): CoverageResult;

export interface SubsetOptions {
  /** Origin of the API server. Defaults to SUBSET_ORIGIN in Node.js. */
  origin?: string | URL;
  family?: "normal" | "display";
  weight?: 100 | 200 | 300 | 400 | 500 | 600 | 700 | 800;
  /** Supply text, a preset, or both. Long input is sent as a UTF-8 POST body. */
  text?: string;
  /** Choose one UI preset. Use text to add extra characters. */
  preset?: Preset;
  /** Replaces console.warn. HTTP reports the first 16 distinct missing characters and the full count. */
  onMissing?: (missing: string[], total: number) => void;
  signal?: AbortSignal;
}

/** @experimental Requires a configured subset server. HTTP errors include a numeric status. */
export function subset(options: SubsetOptions): Promise<Uint8Array>;
