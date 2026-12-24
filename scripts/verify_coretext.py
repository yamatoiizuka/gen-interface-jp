"""Compare unhinted CoreText and HarfBuzz path bounds and advances on macOS."""
import subprocess
import tempfile

import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen

from font.variable_inter import OUTPUT

SWIFT = """
import Foundation
import CoreText

let url = URL(fileURLWithPath: CommandLine.arguments[1])
let cg = CGFont(CGDataProvider(url: url as CFURL)!)!
for size in [14, 32] {
    for weight in [50, 100, 250, 400, 600, 800, 900] {
        let variations = [0x77676874: weight, 0x6f70737a: size]
        let attrs = [kCTFontVariationAttribute: variations] as CFDictionary
        let desc = CTFontDescriptorCreateWithAttributes(attrs)
        let font = CTFontCreateWithGraphicsFont(cg, CGFloat(cg.unitsPerEm), nil, desc)
        for arg in CommandLine.arguments.dropFirst(2) {
            var gid = CGGlyph(arg)!
            let advance = CTFontGetAdvancesForGlyphs(font, .horizontal, &gid, nil, 1)
            let box = CTFontCreatePathForGlyph(font, gid, nil)!.boundingBoxOfPath
            print(size, weight, gid, advance, box.minX, box.minY, box.maxX, box.maxY)
        }
    }
}
"""


def main():
    font = hb.Font(hb.Face(OUTPUT.read_bytes()))
    gids = [str(font.get_nominal_glyph(ord(c))) for c in "東国あの、鬱・AaHg&"]
    with tempfile.TemporaryDirectory() as cache:
        data = subprocess.run(["swift", "-module-cache-path", cache, "-", str(OUTPUT), *gids],
                              input=SWIFT, text=True, check=True, capture_output=False,
                              stdout=subprocess.PIPE).stdout
    errors = {}
    for line in data.splitlines():
        size, weight, gid, advance, *box = map(float, line.split())
        font.set_variations({"wght": weight, "opsz": size})
        pen = BoundsPen(None)
        font.draw_glyph_with_pen(int(gid), pen)
        widths, bounds = errors.setdefault((int(size), int(weight)), ([], []))
        widths.append(abs(font.get_glyph_h_advance(int(gid)) - advance))
        bounds.append(max(abs(x - y) for x, y in zip(pen.bounds, box, strict=True)))
    for loc, (widths, bounds) in errors.items():
        print(*loc, "max advance", max(widths), "max path bounds", max(bounds))


if __name__ == "__main__":
    main()
