"""Build the local translation checker for a release or one device TTF."""

import argparse
import json
import shutil
from collections.abc import Iterable
from pathlib import Path

from fontTools.ttLib import TTFont


ROOT = Path(__file__).resolve().parents[2]
CHECK_SCRIPTS = ("check.mjs", "cli.mjs", "coverage.mjs", "characters.mjs")
CHECK_FILES = (*CHECK_SCRIPTS, "coverage.json")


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
    (output / "coverage.json").write_text(
        json.dumps({"characters": characters}, ensure_ascii=False) + "\n", encoding="utf-8"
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
