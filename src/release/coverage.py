"""Build the local translation checker for a release or one device TTF."""

import argparse
import json
import shutil
import unicodedata
from collections.abc import Iterable
from pathlib import Path

from fontTools.ttLib import TTFont

from webfont.build import jis_row_codepoints


ROOT = Path(__file__).resolve().parents[2]
CHECK_SCRIPTS = ("check.mjs", "cli.mjs", "coverage.mjs", "characters.mjs", "presets.mjs", "ttf.mjs")
CHECK_FILES = (*CHECK_SCRIPTS, "coverage.json")


def character_presets(coverage: set[int], *, require_jis: bool = False) -> dict[str, str]:
    """Build script-specific UI presets and cumulative JIS presets for both clients."""

    def rows(start: int, end: int) -> set[int]:
        return set().union(*(jis_row_codepoints(i) for i in range(start, end + 1)))

    first, second = rows(16, 47), rows(48, 84)
    if require_jis and (len(first) != 2965 or len(second) != 3390 or not (first | second) <= coverage):
        raise SystemExit("Expected full coverage of JIS X 0208 level 1 and 2 kanji")

    latin = {
        c for c in coverage
        if unicodedata.name(chr(c), "").startswith(("LATIN ", "FULLWIDTH LATIN "))
    }
    kana = set(range(0x3040, 0x3100)) | set(range(0x31F0, 0x3200)) | set(range(0xFF61, 0xFFA0))
    punctuation = rows(1, 1)
    symbols = punctuation | rows(2, 2) | rows(8, 8)
    if require_jis and (missing := symbols - coverage):
        print("Presets omit unsupported symbols:", *(f"U+{c:04X}" for c in sorted(missing)))

    # Both small presets can display numbers, ASCII punctuation, spaces and yen.
    shared = {c for c in range(32, 127) if not chr(c).isalpha()}
    shared |= set(range(0xFF10, 0xFF1A)) | {0xA0, 0xA5}
    # JIS row 1 also contains the kanji 仝. Keep it in the JIS presets only.
    kana_ui = kana | shared | (punctuation - {ord("仝")}) | {ord("～"), ord("〒")}

    latin_ui = latin | shared | set(range(0x0300, 0x0370))
    latin_ui |= {0x2122} | set(range(0xA0, 0x100)) | set(range(0x20A0, 0x20D0))
    latin_ui |= {
        cp for cp in range(0x2000, 0x2070)
        if unicodedata.category(chr(cp))[0] in "PSZ"
    }
    common = kana_ui | latin_ui | symbols

    def characters(chars: set[int]) -> str:
        # Keep NFC equivalents, e.g. ANGSTROM SIGN also needs Å.
        chars = chars & coverage
        nfc = {ord(c) for cp in chars for c in unicodedata.normalize("NFC", chr(cp))}
        return "".join(map(chr, sorted(chars | (nfc & coverage))))

    return {
        "kana": characters(kana_ui),
        "latin": characters(latin_ui),
        "jis1": characters(common | first),
        "jis2": characters(common | first | second),
    }


def shared_characters(fonts: Iterable[Path]) -> str:
    """A single lookup table is valid only when all shipped faces agree."""
    shared = None
    for path in fonts:
        with TTFont(path, lazy=True) as font:
            chars = set(font.getBestCmap() or {})
        if not chars:
            raise ValueError(f"No Unicode character map in {path}")
        if shared is not None and chars != shared:
            raise ValueError(f"Inconsistent character coverage in {path}")
        shared = chars
    if not shared:
        raise ValueError("Supply at least one font")
    return "".join(map(chr, sorted(shared)))


def write_checker(output: Path, characters: str) -> None:
    output.mkdir(parents=True, exist_ok=True)
    for name in CHECK_SCRIPTS:
        shutil.copyfile(ROOT / "worker" / "src" / "check" / name, output / name)
    data = {"characters": characters, "presets": character_presets(set(map(ord, characters)))}
    (output / "coverage.json").write_text(
        json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path, help="Exact TTF to ship, e.g. a device subset")
    parser.add_argument("-o", "--output", type=Path, default=ROOT / "dist" / "check")
    args = parser.parse_args()
    characters = shared_characters([args.font])
    write_checker(args.output, characters)
    shutil.copyfile(ROOT / "LICENSE", args.output / "LICENSE")
    print(f"Wrote {args.output} for {args.font} ({len(characters)} code points)")


if __name__ == "__main__":
    main()
