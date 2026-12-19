"""Bake and verify the 16 named locations of the local VF."""
import json
from functools import partial
from concurrent.futures import ProcessPoolExecutor

import uharfbuzz as hb
from fontTools.ttLib import TTFont
from merge_fonts import _instantiate_if_variable, _apply_inherited_metadata

from .variable import GRID, OUT, VF, location


def bake(row, *, out=OUT):
    family, weight, _, path = row
    target = out / "static" / path.parent.name / path.name
    target.parent.mkdir(parents=True, exist_ok=True)
    axes = [{"tag": k, "currentValue": v} for k, v in location(family, weight).items()]
    # Use baker's instance step directly. Its merge pipeline would load
    # and instantiate the same large base twice for a base-only export.
    with TTFont(out / VF.name) as source:
        font = _instantiate_if_variable(source, {"axes": axes}, "Base")
        if "STAT" in font:
            del font["STAT"]
        _apply_inherited_metadata(None, source, font, {"output": {
            "familyName": family["familyName"], "weight": weight}}, "inheritBase")
        font.save(target)
    print("Baked", path.name, flush=True)
    return target


def shape(font, sample, features):
    buf = hb.Buffer()
    buf.add_str(sample)
    buf.guess_segment_properties()
    hb.shape(font, buf, features)
    return [(g.codepoint, p.x_advance, p.y_advance, p.x_offset, p.y_offset)
            for g, p in zip(buf.glyph_infos, buf.glyph_positions)]


def outline(font, name):
    coords, ends, flags = font["glyf"][name].getCoordinates(font["glyf"])
    if not coords:
        return ()
    x = font["hmtx"][name][1] - font["glyf"][name].xMin
    return ([(a+x,b) for a,b in coords], list(ends), bytes(i & 1 for i in flags))


def compare(row, *, out=OUT, against=None):
    path = row[-1]
    target = out / "static" / path.parent.name / path.name
    if against is not None:
        target = out / against / path.parent.name / path.name
    a, b = TTFont(path), TTFont(target)
    order = a.getGlyphOrder()
    if order != b.getGlyphOrder() or "fvar" in b:
        raise ValueError(target)
    jp = {n for c,n in a.getBestCmap().items()
          if 0x3000 <= c <= 0x30ff or 0x3400 <= c <= 0x9fff or 0x20000 <= c <= 0x323af}
    diff = [n for n in order if outline(a,n) != outline(b,n)]
    result = dict(file=path.name, glyphs=len(order), japanese=len(jp),
                  japanese_outline_diff=len(jp.intersection(diff)),
                  outline_diff=len(diff), examples=diff[:12],
                  byte_equal=path.read_bytes()==target.read_bytes(),
                  tables_changed=sorted(t for t in set(a.reader.keys())|set(b.reader.keys())
                                        if t not in a or t not in b or a.reader[t]!=b.reader[t]))
    for tag in ("hmtx","vmtx"):
        for i,key in enumerate(("advance","bearing")):
            delta = {n: abs(a[tag][n][i]-b[tag][n][i]) for n in order}
            result[tag+"_"+key] = dict(count=sum(bool(v) for v in delta.values()),
                max=max(delta.values()), japanese=sum(bool(delta[n]) for n in jp))
    samples = [("AVATAR To Wa fi ffi 1234 Àé A\u0301", {}),
               ("「あいうえお」っゃィ、。漢字かな交じり文", {}),
               ("かな、カナ。「約物」", {"palt": True}),
               ("「こんにちは。」", {"ss09": True})]
    original, baked, variable = [hb.Font(hb.Face(p.read_bytes()))
                                 for p in (path, target, out / VF.name)]
    variable.set_variations(location(row[0], row[1]))
    result["vf_advance_diff"] = sum(
        variable.get_glyph_h_advance(i) != a["hmtx"][n][0]
        for i, n in enumerate(order)
    )
    for key, candidate in (("shape_failed", baked), ("vf_shape_failed", variable)):
        result[key] = [s for s, features in samples
                       if shape(original, s, features) != shape(candidate, s, features)]
    print(path.name, result["outline_diff"], result["hmtx_bearing"], flush=True)
    return result


def verify(direct=False):
    from .variable_direct import DIRECT, direct_grid
    out = DIRECT if direct else OUT
    with ProcessPoolExecutor(max_workers=4) as pool:
        list(pool.map(partial(bake, out=out), GRID))
        pairs = [("comparison", GRID, None)]
        if direct:
            pairs.extend([
                ("masters-vs-export", direct_grid(), None),
                ("current-vs-masters", GRID, "masters"),
            ])
        for label, rows, against in pairs:
            compare_one = partial(compare, out=out, against=against)
            results = list(pool.map(compare_one, rows))
            (out / (label + ".json")).write_text(
                json.dumps(results, ensure_ascii=False, indent=2)
            )


def delivery_metrics(row, out):
    """Compare by glyph ID at 2048 units/em, including post format 3 exports."""
    family, w, _, path = row
    target = out / "static" / path.parent.name / path.name
    paths = (path, out / VF.name, target)
    fonts = [hb.Font(hb.Face(p.read_bytes())) for p in paths]
    fonts[1].set_variations(location(family, w))
    count = fonts[0].face.glyph_count
    for font in fonts:
        if font.face.glyph_count != count:
            raise ValueError(f"Glyph count mismatch for {path.name}")
        font.scale = (2048, 2048)

    def cmap_ids(font):
        return {cp: font.getGlyphID(n) for cp, n in font.getBestCmap().items()}

    with TTFont(path) as ref, TTFont(target) as baked, TTFont(out / VF.name) as vf:
        if "fvar" in baked or "gvar" in baked or baked["OS/2"].usWeightClass != w:
            raise ValueError(f"Invalid static export {target}")
        cmap = cmap_ids(ref)
        if cmap != cmap_ids(baked) or cmap != cmap_ids(vf):
            raise ValueError(f"Character mapping mismatch for {path.name}")
    advances = [[font.get_glyph_h_advance(i) for i in range(count)] for font in fonts]

    def measure(i, j):
        delta = [abs(a - b) for a, b in zip(advances[i], advances[j], strict=True)]
        return {"count": sum(bool(x) for x in delta), "max": max(delta)}

    return dict(file=path.name, glyphs=count, bytes=target.stat().st_size,
                current_vs_variable=measure(0, 1), current_vs_static=measure(0, 2),
                variable_vs_static=measure(1, 2))


def export_delivery(grid):
    from .variable_delivery import DEFAULT, ROOT
    out = ROOT / grid
    with ProcessPoolExecutor(max_workers=4) as pool:
        list(pool.map(partial(bake, out=out), GRID))
    results = [delivery_metrics(row, out) for row in GRID]
    (out / "advances.json").write_text(json.dumps(results, indent=2))
    if grid == DEFAULT and any(row["variable_vs_static"]["count"] for row in results):
        raise ValueError(f"Horizontal advances changed during export. See {out / 'advances.json'}")
    with TTFont(out / VF.name) as font:
        (out / "codepoints.json").write_text(json.dumps(sorted(font.getBestCmap())))


if __name__ == "__main__":
    import argparse
    from .variable_delivery import DEFAULT, GRID_RATIOS
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--direct", action="store_true")
    mode.add_argument("--delivery", choices=GRID_RATIOS, nargs="?", const=DEFAULT,
                      help="Bake a delivery build and compare horizontal advances")
    args = parser.parse_args()
    if args.delivery:
        export_delivery(args.delivery)
    else:
        verify(args.direct)
