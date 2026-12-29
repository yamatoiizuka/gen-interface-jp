"""Stage only the static fonts and the shared release license for Workers."""

import base64
import json
import shutil
import unicodedata
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

from font.build import DIST_TTF, FAMILIES, ROOT, WEIGHTS
from release.build import ofl_text, project_version
from webfont.build import jis_row_codepoints


TITLE_SETS = ["hiragana", "katakana", "latin", "digits", "symbols", "jis1"]


def subset_bytes(source: Path, text: str) -> bytes:
    """Preserve the same features and license names as the runtime subsetter."""
    selection = hb.SubsetInput()
    selection.layout_feature_tag_set.clear()
    selection.layout_feature_tag_set.invert()
    selection.name_id_set.update([13, 14, 16, 17])
    selection.unicode_set.update(map(ord, text))
    return hb.subset(hb.Face(source.read_bytes()), selection).blob.data


def character_sets(coverage: set[int]) -> dict[str, str]:
    """Build named selections once, using the same JIS mapping as the web fonts."""

    def rows(start: int, end: int) -> set[int]:
        return set().union(*(jis_row_codepoints(i) for i in range(start, end + 1)))

    first, second = rows(16, 47), rows(48, 84)
    if len(first) != 2965 or len(second) != 3390 or not (first | second) <= coverage:
        raise SystemExit("Expected full coverage of JIS X 0208 level 1 and 2 kanji")

    # Shared marks are intentional. A selection can be used on its own.
    latin = {
        c for c in coverage
        if unicodedata.name(chr(c), "").startswith(("LATIN ", "FULLWIDTH LATIN "))
    }
    punctuation = {c for c in range(32, 127) if not chr(c).isalnum()}
    sets = {
        "hiragana": set(range(0x3040, 0x30A0)) | {0x30FC},
        "katakana": (
            set(range(0x30A0, 0x3100)) | set(range(0x31F0, 0x3200))
            | set(range(0xFF61, 0xFFA0)) | set(range(0x3099, 0x309D))
        ),
        "latin": latin | set(range(0x0300, 0x0370)) | {32},
        "digits": set(range(48, 58)) | set(range(0xFF10, 0xFF1A)),
        "symbols": punctuation | rows(1, 2) | rows(8, 8) | set(range(0xFF61, 0xFF66)) | {0xA5},
        "jis1": first,
        "jis2": second,
    }
    if missing := sets["symbols"] - coverage:
        print("symbols omits unsupported characters:", *(f"U+{c:04X}" for c in sorted(missing)))

    result = {}
    for name, chars in sets.items():
        # Include NFC equivalents, e.g. ANGSTROM SIGN also needs Å.
        chars = chars & coverage
        nfc = {ord(c) for cp in chars for c in unicodedata.normalize("NFC", chr(cp))}
        result[name] = "".join(map(chr, sorted((chars | nfc) & coverage)))
    return result


def main() -> None:
    output = Path(ROOT) / "dist" / "worker"
    assets = output / "assets"
    version = project_version()
    coverage = None
    files = {}
    for key, family in FAMILIES.items():
        for weight, name, _ in WEIGHTS:
            filename = f"{family['folderPrefix']}-{name}.ttf"
            source = Path(DIST_TTF) / family["familyName"] / filename
            if not source.is_file():
                raise SystemExit(f"Missing {source}. Run make font first.")
            with TTFont(source, lazy=True) as font:
                if (
                    font["name"].getDebugName(5) != f"Version {version}"
                    or font["name"].getDebugName(6) != filename[:-4]
                    or font["OS/2"].usWeightClass != weight
                    or "fvar" in font
                ):
                    raise SystemExit(f"Unexpected metadata in {source}. Run make font.")
                chars = set(font.getBestCmap())
                if coverage is not None and chars != coverage:
                    raise SystemExit(f"Inconsistent character coverage in {source}")
                coverage = chars
            files[assets / "_fonts" / key / f"{weight}.ttf"] = source

    sets = character_sets(coverage)
    title_chars = "".join(sets[name] for name in TITLE_SETS)
    for dest, source in files.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        title = assets / "_titles" / dest.relative_to(assets / "_fonts")
        title.parent.mkdir(parents=True, exist_ok=True)
        title.write_bytes(subset_bytes(source, title_chars))
    (assets / "OFL.txt").write_text(ofl_text(), encoding="utf-8")
    manifest = {
        "version": version,
        "sets": sets,
        "titleSets": TITLE_SETS,
        "characters": "".join(map(chr, sorted(coverage))),
        # Exercise Latin kerning, marks, punctuation and both cmap formats at startup.
        "sample": base64.b64encode(
            subset_bytes(assets / "_fonts" / "normal" / "400.ttf", "日AVe\u0301、。𠮷あ")
        ).decode("ascii"),
    }
    (output / "fonts.json").write_text(
        json.dumps(manifest, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Staged {len(files)} static fonts, version {version}, in {assets}")


if __name__ == "__main__":
    main()
