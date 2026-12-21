// Injected by vite.config.ts from pyproject.toml and the local VF build.
export const APP_VERSION = import.meta.env.GEN_APP_VERSION
export const MIN_OPSZ = import.meta.env.GEN_MIN_OPSZ
export const HAS_YAKU = import.meta.env.GEN_HAS_YAKU
export const HAS_VARIABLE = import.meta.env.GEN_HAS_VARIABLE

// The GitHub Release asset filename embeds the version, and the URL is
// tag-pinned (no `releases/latest/download/...`). Older deploys of this
// site therefore keep pointing at the exact archive they were built
// against, even after newer releases ship.
export const DOWNLOAD_URL =
  import.meta.env.VITE_DOWNLOAD_URL ||
  `https://github.com/yamatoiizuka/gen-interface-jp/releases/download/v${APP_VERSION}/GenInterfaceJP-${APP_VERSION}.zip`

export const DOWNLOAD_LABEL =
  import.meta.env.VITE_DOWNLOAD_LABEL || `Download v${APP_VERSION}`
