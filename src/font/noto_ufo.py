"""Editable quadratic outline layers for the bundled Noto Sans JP VF."""
import argparse
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.misc.roundTools import noRound
from fontTools.pens.ttGlyphPen import TTGlyphPointPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.ttLib.tables._g_l_y_f import flagCubic
from fontTools.ufoLib import UFOReader, UFOWriter
from fontTools.varLib.instancer import instantiateVariableFont

from .build import DIST, NOTO_VARIABLE

ROOT = Path(DIST) / "variable" / "ufo" / "noto"
ENDPOINTS = [(100, "Thin"), (900, "Black")]
OUTPUT = ROOT / "NotoSansJP-VF.ttf"


def endpoint(weight):
    return instantiateVariableFont(TTFont(NOTO_VARIABLE), {"wght": weight}, inplace=True)


def export():
    ROOT.mkdir(parents=True, exist_ok=True)
    for name in ["NotoSansJP.designspace", *(f"NotoSansJP-{s}.ufo" for _, s in ENDPOINTS)]:
        if (ROOT / name).exists():
            raise FileExistsError(f"Refusing to overwrite editable source {ROOT / name}")
    doc = DesignSpaceDocument()
    source = TTFont(NOTO_VARIABLE)
    mapping = [(100 + x * 800, 100 + y * 800)
               for x, y in sorted(source["avar"].segments["wght"].items()) if x >= 0]
    doc.addAxisDescriptor(name="Weight", tag="wght", minimum=100, default=100,
                          maximum=900, map=mapping)
    for weight, style in ENDPOINTS:
        path = ROOT / f"NotoSansJP-{style}.ufo"
        font = endpoint(weight)
        doc.addSourceDescriptor(path=str(path), name=style, designLocation={"Weight": weight})
        codepoints = defaultdict(list)
        for cp, name in font.getBestCmap().items():
            codepoints[name].append(cp)
        with UFOWriter(path, formatVersion=3) as writer:
            writer.writeInfo(SimpleNamespace(familyName="Noto Sans JP", styleName=style,
                unitsPerEm=font["head"].unitsPerEm, ascender=font["hhea"].ascent,
                descender=font["hhea"].descent, openTypeOS2WeightClass=weight))
            writer.writeLib({"public.glyphOrder": font.getGlyphOrder()})
            glyphs = writer.getGlyphSet()
            for name in font.getGlyphOrder():
                g = font["glyf"][name]
                obj = SimpleNamespace(width=font["hmtx"][name][0], unicodes=codepoints[name])
                glyphs.writeGlyph(name, obj, lambda pen: g.drawPoints(pen, font["glyf"]))
            glyphs.writeContents()
            writer.writeLayerContents()
        print(path, flush=True)
    doc.write(ROOT / "NotoSansJP.designspace")


def points(g, glyf):
    coords, ends, flags = g.getCoordinates(glyf)
    return coords, tuple(ends), bytes(x & 1 for x in flags)


def rebuild():
    # Keep all layout and metric variations from the original VF. Rebuild
    # only edited quadratic outlines, preserving the four phantom deltas.
    font = TTFont(NOTO_VARIABLE, recalcTimestamp=False)
    endpoints = [endpoint(w) for w, _ in ENDPOINTS]
    readers = [UFOReader(ROOT / f"NotoSansJP-{s}.ufo") for _, s in ENDPOINTS]
    layers = [reader.getGlyphSet() for reader in readers]
    order = font.getGlyphOrder()
    if any(set(layer.keys()) != set(order) for layer in layers):
        raise ValueError("Expected the original Noto glyph set")
    edited = []
    for name in order:
        glyphs = []
        changed = False
        for layer, original in zip(layers, endpoints):
            pen = TTGlyphPointPen(None)
            info = SimpleNamespace()
            layer.readGlyph(name, info, pen)
            if pen.components or any(t == "curve" or t == flagCubic for t in pen.types):
                raise ValueError(f"{name}: expected simple quadratic outlines")
            glyph = pen.glyph(round=noRound)
            glyf = original["glyf"]
            if glyph.isComposite() or getattr(info, "width", 0) != original["hmtx"][name][0]:
                raise ValueError(f"{name}: only simple outline edits are supported")
            changed |= points(glyph, glyf) != points(glyf[name], glyf)
            glyphs.append(glyph)
        if not changed:
            continue
        a, b = glyphs
        glyf = font["glyf"]
        if points(a, glyf)[1:] != points(b, glyf)[1:]:
            raise ValueError(f"{name}: incompatible contours")
        old = font["gvar"].variations.get(name, [])
        if old and (len(old) != 1 or old[0].axes != {"wght": (0, 1, 1)}):
            raise ValueError(f"{name}: unexpected support")
        phantom = old[0].coordinates[-4:] if old else [(0, 0)] * 4
        for g in (a, b):
            if g.numberOfContours:
                g.coordinates.toInt()
        delta = list(points(b, glyf)[0] - points(a, glyf)[0])
        a.recalcBounds(glyf)
        dy = getattr(glyf[name], "yMax", 0) - a.yMax
        glyf[name] = a
        font["hmtx"][name] = font["hmtx"][name][0], a.xMin
        height, top = font["vmtx"][name]
        font["vmtx"][name] = height, top + dy
        font["gvar"].variations[name] = [
            TupleVariation({"wght": (0, 1, 1)}, delta + list(phantom))
        ]
        edited.append(name)
    for reader in readers:
        reader.close()
    print("Checked", len(order), "glyphs per endpoint. Changed", len(edited), edited[:10])
    if edited:
        font.save(OUTPUT)
    else:
        OUTPUT.write_bytes(Path(NOTO_VARIABLE).read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["export", "rebuild"])
    {"export": export, "rebuild": rebuild}[parser.parse_args().command]()
