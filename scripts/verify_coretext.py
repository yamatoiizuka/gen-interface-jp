"""Compare unhinted CoreText and HarfBuzz quadratic paths and advances on macOS."""
import argparse
import subprocess
import tempfile
from collections import defaultdict

import uharfbuzz as hb
from fontTools.pens.recordingPen import RecordingPen

from font.variable_inter import OUTPUT
from font.variable_micro import OUTPUT as MICRO

SWIFT = """
import Foundation
import CoreText

let url = URL(fileURLWithPath: CommandLine.arguments[1])
let cg = CGFont(CGDataProvider(url: url as CFURL)!)!
let descriptors = CTFontManagerCreateFontDescriptorsFromURL(url as CFURL)! as! [CTFontDescriptor]
let styles = descriptors.map { CTFontDescriptorCopyAttribute($0, kCTFontStyleNameAttribute) as! String }
print("styles", styles.joined(separator: ", "))
guard let i = styles.firstIndex(of: "Regular") else { exit(1) }
let regular = descriptors[i]
for size: CGFloat in [14, 2048] {
    for desc in [nil, regular] {
        let f = CTFontCreateWithGraphicsFont(cg, size, nil, desc)
        let axes = CTFontCopyVariation(f) as? [Int: NSNumber] ?? [:]
        let weight = desc == nil ? 100 : 400
        let requested = CTFontDescriptorCreateWithAttributes([kCTFontVariationAttribute: [0x77676874: weight]] as CFDictionary)
        let explicit = CTFontCreateWithGraphicsFont(cg, size, nil, requested)
        for arg in CommandLine.arguments.dropFirst(3) {
            let gid = CGGlyph(arg)!
            precondition(CTFontCreatePathForGlyph(f, gid, nil) == CTFontCreatePathForGlyph(explicit, gid, nil))
        }
        print("font", size, CTFontCopyPostScriptName(f), CTFontCopyFullName(f), axes[0x77676874]?.stringValue ?? "default", axes[0x6f70737a]?.stringValue ?? "default")
    }
}
for size in CommandLine.arguments[2].split(separator: ",").map({Int($0)!}) {
    for weight in [50, 100, 200, 250, 300, 400, 500, 600, 700, 800, 900] {
        let variations = [0x77676874: weight, 0x6f70737a: size]
        let attrs = [kCTFontVariationAttribute: variations] as CFDictionary
        let desc = CTFontDescriptorCreateWithAttributes(attrs)
        let font = CTFontCreateWithGraphicsFont(cg, CGFloat(cg.unitsPerEm), nil, desc)
        for arg in CommandLine.arguments.dropFirst(3) {
            var gid = CGGlyph(arg)!
            let advance = CTFontGetAdvancesForGlyphs(font, .horizontal, &gid, nil, 1)
            let path = CTFontCreatePathForGlyph(font, gid, nil)!
            var tokens: [String] = []
            path.applyWithBlock { ptr in
                let e = ptr.pointee
                let kind = Int(e.type.rawValue)
                tokens.append(["M","L","Q","C","Z"][kind])
                for i in 0..<[1,1,2,3,0][kind] {
                    tokens.append(String(Double(e.points[i].x)))
                    tokens.append(String(Double(e.points[i].y)))
                }
            }
            print(size, weight, gid, advance, tokens.joined(separator:" "))
        }
    }
}
"""


def path_points(tokens):
    """Discard explicit closing lines when closePath already supplies them."""
    points = []
    it = iter(tokens)
    for op in it:
        if op == "Z":
            if points[-1] == ("L", *start):
                points.pop()
            continue
        coords = tuple(float(next(it)) for _ in range({"M": 2, "L": 2, "Q": 4}[op]))
        if op == "M":
            start = coords
        points.append((op, *coords))
    return points


def verify(path, sizes):
    font = hb.Font(hb.Face(path.read_bytes()))
    gids = [str(font.get_nominal_glyph(ord(c))) for c in "東国あの、鬱・AaHg&"]
    with tempfile.TemporaryDirectory() as cache:
        data = subprocess.run(["swift", "-module-cache-path", cache, "-", str(path), sizes, *gids],
                              input=SWIFT, text=True, check=True, stdout=subprocess.PIPE).stdout
    errors = defaultdict(list)
    commands = {"moveTo": "M", "lineTo": "L", "qCurveTo": "Q", "closePath": "Z"}
    for line in data.splitlines():
        if line.startswith(("styles ", "font ")):
            print(line)
            continue
        size, weight, gid, advance, *tokens = line.split()
        font.set_variations({"wght": int(weight), "opsz": int(size)})
        pen = RecordingPen()
        font.draw_glyph_with_pen(int(gid), pen)
        actual = path_points(item for op, pts in pen.value
                             for item in (commands[op], *(x for pt in pts for x in pt)))
        expected = path_points(tokens)
        assert [p[0] for p in actual] == [p[0] for p in expected], (size, weight, gid)
        diff = max(abs(x-y) for a, b in zip(actual, expected, strict=True)
                   for x, y in zip(a[1:], b[1:], strict=True))
        errors[size, weight].append((abs(font.get_glyph_h_advance(int(gid)) - float(advance)), diff))
    for loc, rows in errors.items():
        widths, paths = zip(*rows)
        print(*loc, "max advance", max(widths), "max path", max(paths))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--micro", action="store_true")
    if parser.parse_args().micro:
        verify(MICRO, "8,14,32")
    else:
        verify(OUTPUT, "14,32")
