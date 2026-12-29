export interface CoverageResult {
  supported: boolean;
  /** Distinct missing characters in order of first appearance. */
  missing: string[];
  /** Fraction of supported code points (0–1), including repetitions. */
  coverage: number;
}

/** Check text locally against the complete release. CR, LF and tabs are ignored. */
export function check(text: string): CoverageResult;

export type Preset = "jis1" | "jis2";

export interface SubsetOptions {
  /** Origin of the API server. Defaults to SUBSET_ORIGIN in Node.js. */
  origin?: string | URL;
  family?: "normal" | "display";
  weight?: 100 | 200 | 300 | 400 | 500 | 600 | 700 | 800;
  /** Supply text, a preset, or both. Long input is sent as a UTF-8 POST body. */
  text?: string;
  /** Both include kana, Latin, digits and symbols. jis2 also includes all of jis1. */
  preset?: Preset;
  signal?: AbortSignal;
}

/** Returns the TTF and warns once if the server reports missing text characters. */
export function subset(options: SubsetOptions): Promise<Uint8Array>;
