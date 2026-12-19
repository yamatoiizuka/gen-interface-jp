"""Exercise Noto's editable quadratic sources on a small real VF subset."""
from pathlib import Path

import pytest
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

from font import noto_ufo


def test_noto_sources(tmp_path, monkeypatch):
    if not Path(noto_ufo.NOTO_VARIABLE).is_file():
        pytest.skip("Noto Sans JP not installed")
    source = tmp_path / "source.ttf"
    output = tmp_path / "output.ttf"
    font = TTFont(noto_ufo.NOTO_VARIABLE)
    options = subset.Options()
    options.glyph_names = True
    selected = subset.Subsetter(options)
    selected.populate(text="あ÷")
    selected.subset(font)
    font.save(source)
    monkeypatch.setattr(noto_ufo, "ROOT", tmp_path)
    monkeypatch.setattr(noto_ufo, "NOTO_VARIABLE", source)
    monkeypatch.setattr(noto_ufo, "OUTPUT", output)
    noto_ufo.export()
    with pytest.raises(FileExistsError):
        noto_ufo.export()
    noto_ufo.rebuild()
    assert output.read_bytes() == source.read_bytes()

    name = font.getBestCmap()[ord("あ")]
    glif = tmp_path / "NotoSansJP-Thin.ufo" / "glyphs" / f"{name}.glif"
    initial = noto_ufo.endpoint(100)["glyf"][name].coordinates[0][0]
    token = f'x="{int(initial)}"'
    glif.write_text(glif.read_text().replace(token, f'x="{int(initial)+5}"', 1))
    noto_ufo.rebuild()
    edited = instantiateVariableFont(TTFont(output), {"wght": 100}, inplace=True)
    assert edited["glyf"][name].coordinates[0][0] == initial + 5
