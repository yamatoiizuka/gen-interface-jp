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


def character_presets(coverage: set[int], *, require_jis: bool = False) -> dict[str, str]:
    """Build the two cumulative JIS presets shared by the subsetter and the checker."""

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

    # Shared UI characters include digits, ASCII punctuation, spaces and yen.
    shared = {c for c in range(32, 127) if not chr(c).isalpha()}
    shared |= set(range(0xFF10, 0xFF1A)) | {0xA0, 0xA5}
    # The kanji 仝 from JIS row 1 is already included in symbols.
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
        "jis1": characters(common | first),
        "jis2": characters(common | first | second),
    }


def subset_bytes(source: Path, text: str) -> bytes:
    """Preserve the same features and license names as the runtime subsetter."""
    selection = hb.SubsetInput()
    selection.layout_feature_tag_set.clear()
    selection.layout_feature_tag_set.invert()
    selection.name_id_set.update([13, 14, 16, 17])
    selection.unicode_set.update(map(ord, text))
    return hb.subset(hb.Face(source.read_bytes()), selection).blob.data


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

    presets = character_presets(coverage, require_jis=True)
    for dest, source in files.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        title = assets / "_titles" / dest.relative_to(assets / "_fonts")
        title.parent.mkdir(parents=True, exist_ok=True)
        title.write_bytes(subset_bytes(source, presets["jis1"]))
    (assets / "OFL.txt").write_text(ofl_text(), encoding="utf-8")
    manifest = {
        "version": version,
        "presets": presets,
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
