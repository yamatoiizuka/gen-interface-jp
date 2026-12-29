# Gen Interface JP — Architecture

## Static and variable builds

`make preview` builds 16 static fonts and the local demo site.
Both paths use the same Japanese geometry functions in `font.build`. Each can run independently.

```text
Noto Sans JP Variable
  ├─ font.build + Inter / Inter Display → dist/ttf/
  │    └─ webfont.build → dist/webfont/gen-interface-jp/ → release.build
  └─ font.variable_direct + InterVariable → dist/variable/direct/{work,masters} + GenInterfaceJP-VF.ttf
       └─ font.noto_master → dist/variable/master/NotoJP-adjusted.ttf
            └─ font.variable_inter → dist/variable/two-axis/
                 └─ font.variable_yaku → dist/variable/yaku/
                      └─ font.variable_micro → dist/variable/micro/
                           ├─ GenInterfaceJP-VF.ttf → release.build
                           └─ webfont.variable → micro/webfont/ → release.build
```

### 1. Build masters and combine scripts

1. `font.variable_direct` applies the spacing policy below at Noto weights
   100, 270, 355, 465, 575, 690, 800 and 900. It
   samples InterVariable at 125, 200, 300, 400, 500, 600, 700 and 775 for opsz 14 and 32.
   It saves pre-merge fonts in `work/`, 16 merged masters and a compatible two-axis VF.
2. `font.noto_master` interpolates Japanese outlines and vertical origins from the
   two direct endpoints (Thin and ExtraBold). Display translates rounded Normal by an integer.
   IUP tolerance is zero. Advances use all eight samples.
3. Standalone `font.build` transforms floating Noto coordinates directly at each
   weight and rounds once per family. Maximum static error is 0.5 units.
   Normal matches both variable endpoints. Display can differ by one unit there.
   Interpolating rounded endpoints gives a peak shape error of 0.9826 units
   against Noto. At intermediate weights, outline coordinates differ from
   the static faces by at most one unit. Vertical origins agree for Japanese
   body glyphs. Outside this set, U+FB01 and U+FB03 differ by up to two units.
4. `font.variable_inter` replaces the Japanese outlines, metrics and gvar
   data in the direct Inter grid with the adjusted master. See [axes and
   interpolation](#axes-and-interpolation), [vertical PNWD](#vertical-pnwd)
   and [verification](#verification).

```
For each weight in WEIGHTS:
  → font-baker bake: variable Noto → static TTF
                    (dist/intermediate/NotoSansJP-<Weight>-Inst.ttf)
                    inheritBase preserves designer/OFL/version.
                    Set the family to Noto Sans JP and stamp the weight.
                    Both families reuse the same intermediate.
For each family in FAMILIES at that weight:
  → choose Inter source:
      - ExtraLight through Bold use vendor static Inter/InterDisplay TTFs
      - Thin and ExtraBold are instantiated from InterVariable.ttf:
          Gen Interface JP         : opsz=14, wght=125 / 775
          Gen Interface JP Display : opsz=32, wght=125 / 775
        The generated static instances are stamped back to usWeightClass
        100 / 800 so output metadata follows the public weight names, not
        the internal wght-axis coordinates.
  → load the shared inst, read baseline palt and vhal from Noto Variable and scale
    both to the active 2048-UPM build grid
  → bake Noto palt at full strength except ss09 yakumono,
    whose palt is split into a 34% baked base + 66% ss09 residual
    (glyphs without palt keep metrics)
  → make_proportional bakes palt → hmtx (ss09 yakumono via reduced_palt)
    and removes palt/vpal/halt/vhal/vkrn;
    horizontal palt residuals and baseline vhal records are held for final
    ss09 alternates while Noto's original vpal/vkrn behavior is not exposed
  → _apply_tracking widens advances + half-balances LSB
    using reverse-cmap kana / punctuation classification
    except repeatable no-gap symbols in family["trackingIgnore"]
  → normal-family vertical tracking adds +9 design units to Japanese
    vmtx advances before the Inter merge; Display stays at +0
  → _apply_glyph_spacing applies family["glyphSpacing"] sidebearing tweaks
  → _strip_extreme_glyphs neutralises vertical iteration marks 〱-〵
    (1000-UPM design thresholds: yMax > 1200 / yMin < -400)
  → font-baker merge: Inter source + proportional Noto
                     subFont.excludeCodepoints = SUB_EXCLUDE_CODEPOINTS
                     keeps CJK-conventional symbols on Noto;
                     font-baker also auto-renames glyph-name collisions
                     (e.g. Inter U+0298 vs Noto U+25CE both `uni25CE`)
                     family/weight stamped to "Gen Interface JP …"
                     output.upm=2048 preserves Inter's native grid
                     metricsSource=sub anchors hhea on Inter
                     project version stamped into name metadata
                     manufacturer / manufacturerURL stamped
  → load the merged TTF once and patch it in memory (saved once at the
    end): re-sort GSUB/GPOS coverage tables by the final merged glyph IDs
    (fontTools reorderGlyphs), then write Noto outlines and vertical origins
    directly from the Noto variable source
  → install yakumono-only ss09 against final glyph names: horizontal
    alternates use palt residuals, while vertical-form alternates use full
    baseline vhal deltas; without optional spacing, vertical writing stays
    on the basic full-width grid
  → re-synthesize GPOS halt and vhal from those same retargeted ss09 deltas
    so Chromium CSS text-spacing-trim works in horizontal and vertical flows
  → add post-merge default-ignorable zero-width glyphs for U+200C, U+200D,
    and U+FE00-U+FE0F to format 4 / format 12 cmap tables. These empty glyphs
    prevent literal composers from rendering tofu for emoji variation
    selectors or ZWJ after a base text symbol resolved to Gen Interface JP;
    format 14 UVS data is not modified.
  → save, then reload and validate final TTF integrity: .notdef at GID 0,
    maxp count, cmap targets, composite components, and GSUB/GPOS compilation
```

### 2. Subset for the Web (`webfont.build`)

```
Read dist/ttf/{family}/{family}-{weight}.ttf
  → planner picks strategy:
      google-japanese (default) — replays Google Fonts' Japanese
                                  unicode-range slices (~120 chunks)
      gen              — hand-tuned slice plan
  → for each (family × weight × slice):
      fontTools.subset → WOFF2 chunk
      .nam file → human-readable codepoint list
  → emit @font-face per slice with `unicode-range:` guard
  → write all.css (full family) + per-weight CSS files
    using relative ./w/... WOFF2 URLs for npm/self-hosting
  → manifest.json with sizes / brotli sizes for benchmarking
```

### 3. Package & Publish (`release.build`)

```
require dist/ttf/ + dist/variable/micro/ (TTF and webfont/) + dist/webfont/gen-interface-jp/
  → zip GenInterfaceJP-<version>.zip (one variable TTF and 16 static TTFs)
  → copy webfont package → npm/      (with package.json + README.md)
  → copy webfont package → webfonts/ (Pages-hosted mirror)
  → add cdn/*.css entrypoints with version-pinned jsDelivr WOFF2 URLs
  → manifest.json with version, tag, asset URLs
```

## Direct master preparation (`font/build.py`)

### Stage 1 — Bake variable to static

font-baker runs in base-only mode against Noto Variable. The wght axis is
pinned to the family's per-weight value (off-grid: e.g. `465` for Regular,
`690` for SemiBold — Noto's axis is non-linear and stems read lighter than
Inter at the round positions). `output.metadataMode = "inheritBase"` keeps
Noto's designer, OFL, manufacturer and version records intact. The merge
uses the source family (name ID 1) in the final description (ID 10).
Set `output.familyName` to `Noto Sans JP` at bake time so every weight
credits the family without the vendor font's default style suffix `Thin`.

`output.upm = 2048` is set at this first stage. Noto's source is 1000 UPM,
but Inter / Inter Display are native 2048 UPM; moving the Noto intermediate
onto Inter's grid before project-owned spacing work avoids rounding Inter
down to 1000 UPM in the final merge. font-baker is expected to scale the
full glyph order here, including unmapped vertical alternates that can still
carry palt records.

### Stage 2 — Proportionalise + tune metrics

Four sub-passes, all in-place on the inst:

1. **palt baking / yakumono ss09** (`proportional.make_proportional`) — palt values are
   read from Noto Variable's baseline vendor palt, then scaled from Noto's
   1000-UPM source grid to the active 2048-UPM build grid. Noto's Thin
   through SemiBold palt records are identical, but Bold / ExtraBold switch
   to a heavier FeatureVariation set; Gen Interface JP intentionally keeps
   the baseline palt coverage and values across every output weight so heavy
   weights do not abruptly tighten kana / fullwidth Latin.
   XPlacement and XAdvance are added to LSB and advance. The outline shift
   is applied after the merge.
   Most Noto palt entries are
   baked at full strength, but yakumono listed in `PALT_FEATURE_CHARS`
   is split: 34% of the palt adjustment is baked into `hmtx` so the glyph is
   still tightened by default, and the remaining 66% is held for a final
   yakumono-only `ss09` stylistic set named "約物半角". The ss09 UI label
   is written as Windows Unicode name records only (en 0x409 / ja 0x411,
   `mac=False`), matching ofl-font-baker 0.4.8+'s policy of shipping no
   Macintosh name records. For Noto's common
   `XAdvance=-500` yakumono records at the 1000-UPM source scale, the
   equivalent 2048-UPM record is `-1024`; palt-off gets `-348` baked into
   the base advance and enabling `palt` applies the remaining `-676`.
   Static faces use full vertical advances by default. Vertical `.ss09`
   alternates carry the full baseline Noto `vhal` adjustment.
   `make_proportional` strips
   `palt`, `vpal`, `halt`, `vhal`, and `vkrn`. After the final merge, fresh
   `halt` and `vhal` features are synthesized from the same horizontal and
   vertical adjustments as `ss09` so Chromium can apply CSS
   `text-spacing-trim` in both flows. Only the PNWD and Micro builds add
   `chws` and `vchw`. The build does not re-expose `palt` or `vpal`. Adobe's metrics
   kerning applies `palt` to every font that carries it, so a residual `palt`
   would pin the yakumono to half width in Illustrator and make the PNWD axis
   of the variable fonts inert. The cost is that Illustrator's built-in
   mojikumi sets, which only trim marks that are exactly 1em wide, add their
   aki on top of the 0.81em yakumono (about 1.31em); set mojikumi to なし or
   use a custom set there. Glyphs without palt entries are not
   automatically sidebearing-squeezed; they keep their original
   `hmtx` unless a later explicit spacing rule touches them.
   `U+30FB` (・) is split from Noto's shared `uni2027` glyph before palt
   baking so `U+2027` (‧) and `U+30FB` (・) can carry separate optional
   spacing records when needed. Both the source palt and baseline vhal record
   are copied to the new `uni30FB` glyph so the split preserves horizontal and
   vertical optional spacing.
2. **Tracking** (`_apply_tracking`, `_apply_vertical_tracking`) — advance grows by `tracking`;
   the intermediate LSB gains `tracking // 2`. The outline uses half the
   original design value. Kana / punctuation get a separate `trackingKana` value
   when set on the family. Classification is reverse-cmap first because this
   is a user-facing codepoint policy: if one glyph is shared by a kana /
   punctuation codepoint and a non-kana codepoint, it receives the kana
   tracking value. The exceptions are ideograph-grid-aligned codepoints
   `U+3000` Ideographic Space, `U+FF0F` Fullwidth Solidus, and `U+FF3C`
   Fullwidth Reverse Solidus; they stay on base tracking (`+30` in the normal
   family) rather than kana tracking so their advance aligns with kanji.
   Unencoded GSUB alternates fall back to tolerant `uniXXXX` glyph-name parsing.
   These constants are authored on the 1000-UPM design grid (`+30` / `+45` for
   the normal family) and scaled to the active UPM before application.
   `trackingIgnore` accepts codepoints / ranges
   and skips glyphs resolved through cmap for the same codepoint-policy reason.
   The default ignore list keeps
   the Noto tracking stage from widening Box Drawing (`U+2500-U+257F`),
   Block Elements (`U+2580-U+259F`), two-dot / midline leaders
   (`U+2025`, `U+22EF`), halfwidth middle dot (`U+FF65`), `U+3030`,
   vertical/compat leader
   forms (`U+FE19`, `U+FE30-U+FE34`, `U+FE49-U+FE4F`), two-/three-em
   dashes (`U+2E3A`, `U+2E3B`), fullwidth low line (`U+FF3F`), and
   fullwidth macron (`U+FFE3`).
   Any build policy that needs glyph names from user-facing codepoints
   resolves through cmap rather than trusting `uniXXXX` glyph-name parsing:
   Noto can ship Han glyphs as `cidNNNNN` or post-substitution names.
3. **Per-glyph spacing** (`_apply_glyph_spacing`) — manual fallback for
   the rare glyph whose sidebearings still read off after palt + uniform
   tracking. The family's `glyphSpacing` dict maps a codepoint or
   character to a `(lsb_delta, rsb_delta)` pair, authored at 1000 UPM and
   scaled before application: `lsb_delta` increases
   hmtx LSB and advance by the same amount, while `rsb_delta` only grows
   advance on the right. The outline pass uses the original left delta. Populate
   sparingly — each entry hand-tuned for one glyph against a specific
   neighbour rhythm. It resolves targets through cmap because the setting is
   also a user-facing codepoint policy. Refer to `FAMILIES` in `font/build.py` for the
   current set of adjustments. Small hiragana / katakana use this layer to
   add explicit margin on both sides after palt, because the small forms
   otherwise read too tight in UI text; most small kana use 15 units per
   side, with a few optical exceptions such as small katakana i (`ィ`),
   small katakana ya (`ャ`), and small hiragana yo (`ょ`). Punctuation,
   including `U+30FB` (・), is intentionally not handled here: it passes
   through tracking, already keeps the 34% palt base baked in by default,
   and `palt` applies the remaining tightening.
   The normal family also applies `verticalTracking = 9` design units to
   Japanese vertical-body glyphs on the pre-merge Noto intermediate. This
   updates only `vmtx.advanceHeight`; top sidebearing / vertical origin stay
   unchanged so the vertical display box is preserved while vertical text gets
   a slightly looser rhythm. The Display family keeps `verticalTracking = 0`.
4. **Bbox strip** (`_strip_extreme_glyphs`) — see [Vertical metrics]
   below.

### Stage 3 — Merge with Inter

font-baker merge mode: Inter is sub, the proportional Noto is base.
`subFont.excludeCodepoints = SUB_EXCLUDE_CODEPOINTS` lists the CJK-conventional
symbols that must keep the Noto outline (`①` `Ⓐ` `※` `◯` …); font-baker
strips those entries from Inter's cmap before the merge so the base glyph
survives. font-baker additionally auto-detects cross-codepoint glyph-name
collisions — Inter's U+0298 (`ʘ`) and Noto's U+25CE (`◎`) both ship under
the glyph name `uni25CE`; rather than letting Inter's outline overwrite
`◎`, font-baker renames the sub glyph to `uni25CE.sub`. Together the two
mechanisms cover both direct overlaps and the trickier name-collision case
without any manual cmap surgery in this project.

`output.upm = 2048` preserves Inter's native coordinate grid in the final TTF,
and `output.metricsSource = "sub"` anchors the merged hhea / OS/2 envelope on
Inter so Latin metrics drive line height. `BASELINE_OFFSET = 25` is a 1000-UPM
design value (built as `51` at 2048 UPM) that nudges Noto up so CJK ideographs
share an optical baseline with Latin caps; `SCALE = 0.925` is still the optical
CJK design scale, not the UPM conversion. It shrinks Noto so a CJK character
lines up in width with Inter's cap-height — a
typographic convention for Latin/CJK pairing where CJK is slightly down-scaled
to feel proportionate.

#### Single rounding of Noto outlines

Inter glyphs stay unchanged. All glyphs sourced from Noto use the same
formula below. This includes the five Latin ligatures U+FB00–U+FB04
(ﬀ ﬁ ﬂ ﬃ ﬄ), which are absent from Inter’s cmap. Their outlines can
move by 2–3 units relative to 0.8.1.

The baked instances supply layout, advances and the decisions about which
glyphs to empty. Once per weight, fontTools `instantiateVariableFont`
evaluates the tuned Noto `wght` at 1000 UPM and sets `OVERLAP_SIMPLE`.
Both families read this instance in memory so fractional coordinates
survive until `_write_noto_geometry` rounds them after the merge.
The shift `s` sums baseline palt XPlacement (34% for reduced punctuation),
half the applicable tracking and left `glyphSpacing` in 1000-UPM source units.
All three retain fractional precision. Advances keep the existing integer
metric calculations at 2048 UPM.

```text
x' = round(0.925 × (2.048 × (x + s)))
y' = round(0.925 × 2.048 × y + 51)
```

The final LSB equals xMin (zero for empty slots). The merge preserves base
glyph IDs, including slots that lose their cmap names. The U+30FB split and
`.orig` copies use the original Noto points. The existing `ss09` pass copies
these finished glyphs and applies integer adjustments in final units.

Noto's vertical origin `O` is constant across weights. Japanese body glyphs
use `round(0.925 × 2.048 × O + 51)`. Vertical tracking only changes the
advance, which retains its existing scaling. Elsewhere the unscaled top
bearing is preserved by adding `2.048 × (O − yMax)` to the transformed ink
top before rounding, using the interpolated source yMax and a zero ink top
for empty slots. Subtract the final yMax to obtain the stored TSB. Inter
outlines and metrics retain their merge policy, including the Noto body
metrics on U+2025.

`output.version` is read from `pyproject.toml` via the shared
`project_metadata.project_version()` helper, so final TTF nameID 5 and
nameID 3 carry the same project/release version as the release zip / npm
package / site metadata. OpenType version comparison only uses the leading
`major.minor` numeric prefix, so a project version like `1.2.3` appears in
name strings while `head.fontRevision` resolves to the numeric `1.2`
prefix. `output.manufacturer = "Yamato Iizuka"`, `output.manufacturerURL =
"https://yamatoiizuka.com"` stamp nameID 8 / 11 on every released TTF.
After the merge, the TTF is reloaded and saved once with fontTools so
GSUB/GPOS coverage tables are sorted against the final merged glyph order.
Then the minimal runtime `ss09` behavior is rebuilt from codepoint-keyed
horizontal records and baseline-vhal vertical records captured before the
merge. Encoded vertical forms are retargeted through the final cmap, while
unmapped vertical alternates use the surviving glyph-name fallback. This matters
for shared Noto glyphs such as `U+FF40` (｀), which uses Noto's `uni2035`
before merge but may be renamed to `uni2035.orig` when Inter also provides
`U+2035`. Because this final install happens after the merge, the saved
residual records are also scaled by `SCALE` so live `ss09` alternates match
the optically scaled Noto base. The retargeted horizontal and vertical values
are also installed as GPOS SinglePos `halt` and `vhal` features so Chromium's
CSS `text-spacing-trim` activates in either writing mode.

Chromium classifies punctuation by glyph bounds and advance. Its decision
can change partway along PNWD, causing a sudden jump in spacing. Only the
PNWD and Micro builds add `chws` and `vchw` when installing that axis.
Their ChainContextPos rules select a mark from its context and reuse
`halt` or `vhal` as its advance varies. This also trims pairs involving
U+2329, U+232A and vertical compatibility forms only in these builds.
Static and two-axis fonts rely on Chromium's automatic trimming. In split
static web fonts a contextual lookup would miss pairs across files.

Micro maps the input and context coverages back to Unicode, including
bases of vertical forms. The last Japanese slice includes the entire
group. Later script ranges still take precedence for shared characters
such as Latin quotes to preserve kerning with Latin letters.

## Proportional Metrics (`font/proportional.py`)

CJK fonts ship full-width: every glyph occupies the same em-square
regardless of outline width, with `palt` GPOS narrowing kana / Latin
optically at runtime. Apps that don't enable `palt` (Adobe's Japanese
composer, browser fallbacks, anything treating CJK as monospaced for
layout) miss those live adjustments. Gen Interface JP avoids a fully
monospaced fallback by baking most palt values directly into `hmtx`, and by
baking a reduced palt fraction for optional yakumono.

`make_proportional` uses `RUNTIME_PALT_BASE_SCALE = 0.34` for the 48 characters
in `PALT_FEATURE_CHARS`. Only the residual is available through `palt` after
the merge, so baked kana and Latin spacing cannot be applied twice.
The final outline pass requires TrueType `glyf`.
Because the Inter merge can rename colliding base glyphs, the build captures
horizontal residuals and encoded vhal records by codepoint before the merge,
then retargets them against the final cmap / glyph order afterward. This codepoint retargeting
only applies to glyphs encoded in the final cmap; named fallback records use
`_retarget_named_adjustments` when an unencoded alternate needs to survive a
merge rename. Those final records are scaled by the final Noto optical scale
(`SCALE = 0.925`) at install time only; the pre-merge
`palt_data` remains on the active UPM grid so baked base metrics
are scaled exactly once by the merge.

Vertical `vhal` and `ss09` remove 947 units, half the 1894-unit body, preserving tracking.
Advances of 1911, 1894 and 2048 leave 964, 947 and 1101 respectively.

`_remove_prop_features` walks GPOS in two coordinated passes:
FeatureRecord deletions and the corresponding LangSys index remap.
Removing a record changes the indices of every later record, so each
LangSys's `FeatureIndex` array is re-keyed against the surviving records.
After feature removal, lookup indices are pruned only when no surviving
feature references them; shared lookups stay intact. Horizontal `kern`
remains in GPOS, while `vkrn` is removed so static vertical writing stays on
the basic body grid. For GSUB compatibility,
`_install_ss09_punctuation_feature` creates horizontal `.ss09` metric
alternates from the former palt residual and vertical-form alternates whose
`vmtx` deltas come from baseline `vhal`, then installs an `ss09` stylistic set
with the UI name "約物半角". Existing horizontal PairPos kerning is extended
to those alternates so `kern` continues to apply after substitution.
After both sets of adjustments, the build checks `USE_MY_METRICS` only on
each `ss09` source and its alternate, independently. It clears the flag
when the component and composite differ in advance width, horizontal
origin (xMin − left side bearing), advance height or vertical origin
(yMax + top side bearing). This lets the source and its copy
use their own metrics without moving outlines or rewriting the source tables.
Horizontal alternates copy the source `vmtx` record, while
vertical-form alternates apply the full vhal advance/placement delta. After `ss09` is
appended, the GSUB `FeatureList` is sorted back into `FeatureTag` order and
all LangSys feature indices are remapped; lookup order is left untouched.

## Vertical Metrics & the Illustrator Box Problem

### Background

In Illustrator, any font with CJK glyphs is forced through the **Japanese
composer**, which fixes leading at `pt × ≈170%`. The Latin-only behaviour
of Inter — line height adjusted per-line based on glyph extents — is not
controllable from the font side.

But Illustrator's **text frame auto-sizing** reads `head.yMax` /
`head.yMin`, so shrinking the head bbox does shrink the vertical padding
of new text frames.

### Stripped glyphs

`_strip_extreme_glyphs` neutralises vertical-text iteration marks
`U+3031-U+3035` explicitly, plus any glyph with `yMax > 1200` or
`yMin < -400` on the 1000-UPM design grid. The thresholds are scaled to the
active font UPM before comparison (about `yMax > 2458` / `yMin < -819` in the
2048-UPM build). In Noto Sans JP the bbox outliers are
the full vertical iteration marks and their `vert` / `vrt2` alternates;
the upper/lower-half remnants (`〳〴〵`) are removed by codepoint because
they are vertical-only and can confuse Adobe's Japanese composer in
horizontal text.

| Glyph | Codepoint | Reason |
|---|---|---|
| `uni3031` 〱 | U+3031 | Vertical kana repeat mark |
| `uni3032` 〲 | U+3032 | Vertical voiced repeat mark |
| `uni3033` 〳 | U+3033 | Vertical kana repeat mark upper half |
| `uni3034` 〴 | U+3034 | Vertical voiced repeat mark upper half |
| `uni3035` 〵 | U+3035 | Vertical kana repeat mark lower half |
| (vert alternate) | (unmapped) | `uni3031` rotated form |
| (vert alternate) | (unmapped) | `uni3032` rotated form |

Outlines are emptied rather than the slots removed, so GSUB / GPOS
indices stay valid; cmap entries are dropped so typing the codepoints
falls through to .notdef.

| | yMin / yMax | span |
|---|---|---|
| Before (vanilla Noto) | -1047 / +1807 | 2.85×em |
| After (final 2048 UPM) | ~-660 / +2269 | ~1.43×em (Inter-equivalent) |

### Design choice — UI font, horizontal only

This font is a **horizontal-only UI / body face**.

- **Vertical typesetting / classical Japanese composition: not supported.**
- Strict em-square compliance (Hiragino-style hhea = 880 / -120) is not
  pursued — `metricsSource: "sub"` inherits Inter's ratio (~1.21×em) so
  Vietnamese / accented Latin (~1.11×em) doesn't clip.
- The trade-off is accepted: head bbox is trimmed for Illustrator
  ergonomics; iteration marks 〱〲 won't render in this font and that's
  fine for UI text.

## Webfont Subsetting (`webfont/build.py`)

The TTF/WOFF2 outputs from `font.build` are too large to load whole on
the web (~5 MB WOFF2 per weight). `webfont.build` slices each weight
along Unicode ranges and emits one `@font-face` rule per slice with a
`unicode-range:` guard. Browsers download only the chunks the page text
references.

After partitioning the cmap, the planner groups kana bases with U+3099 or
U+309A. It combines GSUB `ccmp` ligature inputs (24 pairs) with two-character
NFD decompositions of cmap entries (58 pairs). The planner adds the mark and any
precomposed character to both the base slice's CSS `unicode-range` and its
WOFF2. Both characters also remain in their original slices.
Pairs without a combined glyph, such as む゙, モ゙ or ㇰ–ㇿ with dakuten, are outside this rule.

HarfBuzz can compose the pair before GSUB. In Chromium, storing the
composition in the WOFF2 alone left five pairs uncomposed. Including
U+3094 and U+30F7–U+30FA in the base CSS ranges fixed all five. For
direct input, both copies yield the same glyph, advances and offsets
in horizontal and vertical text.

The full font inherits Inter’s GDEF classes but leaves both kana marks
unclassified. Without a classified glyph in slices 053, 061 and 119,
fontTools drops GDEF `GlyphClassDef`. HarfBuzz then infers mark status
and zeros the vertical advance of an isolated kana mark, losing tracking.
Keeping U+0301 (class 3) in the WOFF2 preserves the table without
extending the CSS range.

`fontTools.subset` performs layout closure inside each WOFF2.
That layout closure preserves the final font's GSUB `ss09` and GPOS
`halt`/`vhal` records in the relevant subsets, enabling Chromium
`text-spacing-trim` in both writing modes in the shipped webfonts. Static
webfonts omit `chws` and `vchw` and rely on Chromium for automatic trimming.
Subset WOFF2 generation honors `--jobs` (default: CPU count; the Makefile
passes `WEBFONT_JOBS`, default 6). fontTools subsetting is pure
Python, so threads serialize on the GIL; for `jobs > 1` the tasks are sharded
round-robin into plain child interpreters (`python -m webfont.build
--subset-worker <tasks.json>`, run through `src/parallel.py`). This avoids the
`ProcessPoolExecutor` spawn path that deadlocked on macOS/pyenv under the full
webfont task fan-out (issue #33).

### Strategies

- **`google-japanese`** *(default)* — replays Google Fonts' Japanese
  slicing strategy (`vendor/nam-files/slices/japanese_default.txt`).
  The initial partition follows Google's hosted Noto boundaries.
- **`gen`** — hand-tuned plan: Latin / kana / punct / JIS row 16-92 /
  remaining Han split into `extra_han_slices` even chunks.

### Outputs

```
dist/webfont/gen-interface-jp/
  all.css                # all weights × both families
  400.css                # normal Regular (one per weight)
  display-400.css        # display Regular (one per weight)
  ...
  w/{family}/{weight}/{slice}.woff2
  nam/{slice}.nam        # human-readable codepoint list
  manifest.json          # sizes / brotli sizes per slice
```

These source webfont CSS files intentionally use relative `./w/...`
WOFF2 URLs. `release.build` keeps them for npm installs and self-hosting,
then writes `cdn/*.css` files whose WOFF2 URLs are absolute,
version-pinned jsDelivr URLs:

```
dist/release/npm/
  all.css
  cdn/all.css
  variable.css
  cdn/variable.css
  w/variable/000.woff2 ... 131.woff2
  400.css
  cdn/400.css
  display-400.css
  cdn/display-400.css
  README.md              # documents CDN vs self-host entrypoints
```

`benchmark.mjs` (Node) replays a throttled fetch against the local
subsets to validate the slicing pays off vs. a full single-file WOFF2.
The benchmark generates the full WOFF2 from the Regular TTF on demand
(via `webfont.build` without `--all`); it is not part of the release
artifact set.

## Release Packaging (`release/build.py`)

Three downstream consumers, three outputs:

- **GitHub Releases** (`dist/release/github/`) —
  `GenInterfaceJP-<version>.zip` with three family folders and `OFL.txt`
  at the top of the extracted folder. `Gen Interface JP/` and
  `Gen Interface JP Display/` each retain their eight static TTFs.
  `Gen Interface JP Variable/` contains the three-axis `GenInterfaceJP-Variable.ttf`.
  The separate `GenInterfaceJP-<version>-check.zip` holds an offline Node.js
  checker with the Unicode cmap shared by all 17 TTFs. The release build
  fails if any face has a different character set.
  The asset filename embeds the version so each release is
  linkable unambiguously even after a newer "latest" lands. Full
  single-file WOFF2 is intentionally not redistributed — web delivery
  flows through the npm subset package below; self-hosters can convert
  TTF→WOFF2 trivially with fontTools.
- **npm package** (`dist/release/npm/`) — webfont subsets + a generated
  `package.json` (name, version, files, OFL-1.1 AND MIT) and `README.md`.
  Plain `all.css` / per-weight CSS use relative WOFF2 URLs for npm
  installs and self-hosting. The `cdn/*.css` files use absolute,
  version-pinned jsDelivr WOFF2 URLs for direct CDN linking.
  The package root exports `check` and `subset` with TypeScript declarations.
  The CLI and JS API check the full cmap or a preset offline. The CLI can also
  read a device TTF's Unicode cmap (format 4 or 12). Only the experimental
  HTTP client `subset` needs an API origin.
  TTF sources, Wasm and server dependencies stay on the API host.
- **Webfont mirror** (`dist/release/webfonts/gen-interface-jp/`) —
  a local copy of the CSS and WOFF2 layout for self-hosting. The Pages
  workflow uploads only `site/dist/`.

Version is read from `pyproject.toml` (or `GITHUB_REF_NAME` in CI). The
font build also reads `pyproject.toml` through the same shared metadata helper
when stamping final TTF version records, so font bodies and release artifacts
do not diverge. The `manifest.json` next to the github / npm / webfonts dirs
records release URLs for downstream tooling.

## Variable fonts

### Build and use

Run `uv sync --frozen --extra dev` at the repository root. `make variable`
builds all three profiles as `GenInterfaceJP-VF.ttf` and `.woff2` under
`dist/variable/`. `make variable-webfont` writes the preview stylesheet
`vf.css`, 132 Micro slices and their ordered ranges in `subsets.json` to
`micro/webfont/`. To regenerate just the slices and CSS from Micro, run
`PYTHONPATH=src .venv/bin/python -m webfont.variable --jobs 6`.

Local sizes in bytes for v0.9.0. The last row totals all 132 slices, excluding
the public `variable.css` (105,823 bytes, 30,873 with gzip level 9).
Compressed sizes can vary between builds.

| Directory | TTF | WOFF2 |
| --- | ---: | ---: |
| two-axis | 13,401,492 | 5,648,140 |
| yaku (PNWD) | 13,572,652 | 5,654,720 |
| micro | 13,756,840 | 5,682,756 |
| micro/webfont | — | 8,893,524 |

`make release` preserves the slice order in `variable.css` and
`cdn/variable.css`. Both reference the same files under `w/variable/`.
The browser requests only the slices it needs. The preview stylesheet
`vf.css` retains the local alias `Gen Interface JP VF`. The public CSS
uses the TTF family name `Gen Interface JP Variable`. The package
manifest records the variable files under `variable` and keeps
`all.css` and its existing totals scoped to the static families.

```css
@import "./variable.css";

body {
  font-family: "Gen Interface JP Variable", sans-serif;
  font-weight: 400;
  font-optical-sizing: none;
  font-variation-settings: "opsz" 14, "PNWD" 83;
}
```

### Axes and interpolation

| Axis | Range | Default |
| --- | --- | ---: |
| `wght` | 100–800 | 100 (Thin) |
| `opsz` | 14–32 in two-axis and PNWD, 8–32 in Micro | 14 |
| `PNWD` | 50–100 in PNWD and Micro | 83 |

OpenType uses “width” for a glyph’s advance, as in `halt` (Alternate Half Widths).
The tag `PNWD` stands for Punctuation Width and avoids the initial Y common
in custom axes for vertical dimensions, such as `YOPQ` and `YTLC`.
Every axis carries an English and a Japanese display name: Weight / 太さ,
Optical size / オプティカルサイズ and Punctuation Width / 約物幅. Applications
that show localized axis names (Illustrator does) pick the one for their UI language.

At 2048 UPM the file opens at Thin. STAT marks Regular (400) as standard.
In `fvar`, Thin uses name ID 17. Regular has a dedicated instance name ID
above 255, leaving ID 2 for the legacy subfamily and STAT fallback.
The eight named weights use HarfBuzz’s normalized `fvar` coordinates as
`avar` inputs and Noto’s normalized weights as outputs. The direct Inter
grid uses these same peaks in gvar, HVAR, VVAR, GDEF (GPOS) and BASE.
Both scripts clamp at the weight limits. Japanese outlines and vertical
phantom points use one Thin-to-Black weight delta. The top point is
`yMax + tsb`, the bottom point one vertical advance below it.

Horizontal PNWD varies 42 characters via HVAR and the horizontal gvar
phantoms. At 83 it preserves optical tracking. At 50 and 100 the widths
stay at 0.5em and 1em across optical sizes. 〒＃＄＆＊￥ keep Gen spacing.
Below 14, Micro adds only Japanese horizontal tracking, reaching 27 or 40
units at 8 depending on the spacing class. Latin stays at 14.

For axis control leave optional spacing features off. `palt` and `vpal` are
intentionally absent: Adobe's metrics kerning applies `palt` whenever a font
has it, which would force the half-width form and override PNWD. Use `ss09`
for an explicit half-width form. Between knots,
coordinate quantization or separate rounding of advances and GPOS adjustments
can produce a one-unit difference.

### Vertical PNWD

Static faces use full vertical advances. For the 44 glyphs covered by
`vhal` and their `vert` mappings, PNWD and Micro scale the 1894-unit body
and retain optical tracking. The advance is `1894 × PNWD / 100 + T`.
At 50 / 83 / 100 this gives 964 / 1589 / 1911 at opsz 8 and 14 (T = 17)
and 947 / 1572 / 1894 at 32 (T = 0). The five 2048-unit marks including
U+2027 also lose up to 947 units, giving 1101 / 1726 / 2048.

Multiply both static `vhal` adjustments by `(100 − PNWD) / 50`. At the
default 83, the horizontal rounding helper and scale of 0.34 give a
322-unit cut. Opening marks move up 322 units, closing marks and stops
stay put, and centered marks move up 161. The default is baked into
`vmtx`. GPOS `vert` interpolates differences on either side of PNWD 83.
Optical tracking stays in `vmtx` and VVAR. Neither VVAR nor vertical gvar
phantoms depend on PNWD. The `vhal` lookup supplies the remaining cut,
including when Chromium selects a glyph for `text-spacing-trim`. The
`ss09` copies already carry the static adjustments.

Vertical coverage follows static `vhal`. Only horizontal PNWD affects
！？；＂＇＾｀. Only vertical PNWD affects U+2027, U+2329/U+232A, U+FF5C
and the covered vertical forms in U+FE10–FE48. With `vert` off, the
unsubstituted ・ keeps an advance of 1589 at opsz 14 across PNWD.

In the PNWD and Micro builds, `vhal` assumes GPOS `vert` has already adjusted the default.
Without it, the residual alone misses half height away from 83.
The two lookups round separately. At 66.5 HarfBuzz can differ from
static `vhal` by one unit in both advance and vertical position
(965 instead of 964 for （ at 400/14). The two lookups share the same
negative and positive PNWD regions in GDEF.

For eight horizontal PNWD characters without vertical alternates, `vert`
and `vrt2` select fixed-width copies with averaged horizontal phantom
deltas to keep the glyphs centered.

### Browser limits

In macOS Playwright WebKit 27.2, Micro painted fixed 83% vertical spacing
and ignored explicit `vhal`. Assume the same in Safari, without line-start
trimming (Safari itself was not tested). Let the browser enable `chws` and
`vchw` automatically in CSS. Forcing `halt` with `chws` or `vhal` with `vchw`
can trim punctuation twice. Use explicit `vhal` to trim every
covered glyph in vertical text. Horizontal `vhal` is unsupported.

Chromium on macOS uses the default vertical advance and top bearing.
The origin shifts with the outline’s yMax away from Thin, and Display
can retain the default tracking. Upright Latin can also shift sideways
because Chromium centers it using the default horizontal advance.
Use static fonts for precise vertical placement.

### Micro subsets

`webfont.variable` preserves the order and overlaps of 120 Japanese and four
additional Google Fonts ranges, then splits remaining coverage into eight files.
The last matching rule wins. The last Japanese slice groups the input and
context characters referenced by the `chws` and `vchw` rules so contextual
spacing can operate within one font run. Chromium filters cmap during shaping, so for
82 kana sequences (24 ccmp, 58 canonical) the base slice includes the mark
and any encoded composition in both WOFF2 and `unicode-range`. This adds
seven entries across 053, 061 and 119. Slices with combining marks retain
a GDEF mark class. Composition and kerning can fail across slices.

### Verification

Build both sets locally before comparing them. The last two commands
require macOS and Swift.

```sh
make font
make variable-webfont
export PYTHONPATH=src
.venv/bin/python scripts/verify_vertical.py
.venv/bin/python scripts/verify_subsets.py
.venv/bin/python scripts/verify_inter_masters.py
.venv/bin/python scripts/verify_coretext.py
.venv/bin/python scripts/verify_coretext.py --micro
```

## Dynamic TTF subsets

`make worker-assets` uses `worker/prepare.py` to check the version, weight and
common cmap of the static fonts in `dist/ttf/`. It stages the fonts, the release
OFL and a character manifest in `dist/worker/`. It also stages a smaller source
per face in `_titles/` using the `jis1` coverage. This is independent of npm,
the web font slices and Pages.

`worker/src/service.js` checks literal text against the staged cmap using the
offline checker's logic. It retains supported input characters and their
supported NFC forms. It can add the input to one preset. `src/release/coverage.py` builds
four presets for the checker and server. `kana` and `latin` each cover one
script plus digits, spaces and punctuation. `jis1` combines both with more
symbols and level 1 kanji. `jis2` adds level 2 kanji. The JIS presets use
the web font builder’s JIS X 0208 mapping. The Node adapter reads
staged files. The Worker reads them through ASSETS. Only GET results are cached,
keyed by version, family, weight, preset name and sorted supported characters
outside the selected preset.
Missing character headers are attached per request after cache reads or writes.
Long POST bodies bypass this cache. Optional prebuilt selections stream from
ASSETS whenever the request adds no supported characters to the preset.
Selections of up to 256 distinct characters covered by the title source use
that file. Other selections use `_fonts/`. The source path keys the in-memory
cache so the two sources for the same face cannot collide.
Both adapters initialize the HarfBuzz Wasm subsetter
with a small font sample at startup. It retains four source faces per isolate and frees the oldest on eviction. Run
`npm test` in `worker/` after staging to check both hosts and shaping.
See [the API guide](../worker/README.md) for setup and measurement.

## Demo site

Vite reads the version in `pyproject.toml` for both `make serve` and `make site`.
`site/index.html` loads the published static faces (`cdn/all.css`) and
Gen Interface JP Variable (`cdn/variable.css`) from that version on jsDelivr.
Neither command requires a local font build.

Web Fonts and Reading have independent Normal, Display and Variable controls.
Normal and Display snap to eight weights with optical sizes 14 and 32 respectively
and PNWD fixed at 83. Variable exposes wght 100–800, opsz 8–32 and PNWD 50–100.
Web Fonts shows the corresponding CDN link and CSS. Opening `/#variable` starts
Reading in Variable mode.

`site/index.html` includes the Google Search Console ownership verification
meta tag for `https://gen.typesetting.jp/`. Keep it in the deployed HTML
after verification so URL inspection and reindexing requests remain available.

## Tests

`tests/test_variable.py` checks named instances after F2DOT14 rounding and bilinear interpolation between masters.

```bash
PYTHONPATH=src python3 -m pytest        # full suite
```

Tests live under `tests/`, split by surface:

- **`tests/conftest.py`** — shared fixtures: a session-cached subset of
  Noto Variable for tests that need real palt / vpal / vhal / vert / cmap data, and a
  hand-built minimal TrueType (`FontBuilder`) for whole-font mutation
  tests where 17 000 Noto glyphs would be wasteful.
- **`tests/test_font_build.py`** — CLI build selection / shared-bake and
  Japanese vertical body scaling, UPM design-unit scaling,
  project-version
  metadata forwarding
  (`SOURCE_UPM = 1000`, `TARGET_UPM = 2048`), `_glyph_codepoint`, `_reverse_cmap`,
  `_is_kana_or_punct`, `_is_kana_or_punct_codepoint`,
  `_is_cjk_codepoint`, `_get_vert_alternates`, `_strip_extreme_glyphs`,
  `_add_default_ignorable_glyphs`,
  `_apply_tracking`, `_apply_vertical_tracking`, `_apply_glyph_spacing`, `_glyphs_for_codepoints`,
  `_split_cmap_codepoint_glyph`, explicit palt/ss09 spacing policy, vertical
  baseline-vhal and ss09/vhal retarget checks, final TTF integrity validation, and
  InterVariable edge-instance source selection for Thin / ExtraBold (each
  edge instance is built once per module and shared across assertions).
- **`scripts/verify_static_rounding.py`** compares the full static matrix with
  a saved main build at dd28a38 (#44, baker 0.4.12), including point errors with fractional shifts, vertical origins, table
  changes and HarfBuzz positions. See [the font README](../src/font/README.md).
- **`src/font/verify_edge_instances.py`** — post-build verification for
  Thin / ExtraBold edge outputs. Confirms the generated InterVariable static
  instances keep the vendor static cmap / GSUB / GPOS surface, contain no
  variation tables, use the requested `wght` / `opsz` coordinates, and that
  final TTF metadata stays at public weights 100 / 800 without leaking
  InterVariable axis names. Legacy name IDs 1/2 are expected as
  `<Family> <Weight>` / `Regular`; IDs 16/17 carry the family / weight.
- **`tests/test_proportional.py`** — `_read_palt`,
  `_shift_glyph_x`, `_remove_prop_features`, `make_proportional` (palt
  baking, reduced-palt base fraction for ss09 yakumono, non-palt metric
  preservation, palt_override precedence, CFF rejection, LangSys index
  validity post-removal), plus `ss09` construction and HarfBuzz shaping.
- **`tests/test_release.py`** — public distribution contracts: GitHub
  asset URL shape (referenced by the site download button), npm package
  layout including `files` glob, generated README, `cdn/*.css` entrypoints,
  and license metadata that jsDelivr / `npm publish` consume.
- **`tests/test_webfont_build.py`** — codepoint range merging, unicode-range
  formatting, JIS row → codepoint mapping, base partition and kana mark overlap,
  WOFF2 layout retention, Google-Japanese strategy parsing including the
  closing-brace-inside-comment edge case.

Variable tests check all direct knots, clamping, halt, vertical shaping, CSS ranges
and subset kerning. Static regression comparisons require `dist-baseline/ttf-0.8.1/`.

| File | Tests | Verifies |
|---|---|---|
| `test_font_build.py` | 119 | CLI build selection, shared-bake / family-scoped intermediate paths, Japanese vertical body scaling/tracking, UPM scaling policy, project-version metadata forwarding, glyph-name parsing, reverse-cmap kana / punctuation classification, CJK classification, GSUB/GPOS walk, baseline palt/vhal policy, bbox strip, default-ignorable zero-width glyph insertion, tracking, final TTF integrity validation, ss09/halt/vhal feature retargeting, final runtime feature scaling, InterVariable edge-instance compatibility |
| `test_proportional.py` | 33 | palt extraction, cumulative SinglePos lookup reading, glyph translation, GPOS feature removal including vkrn, reduced-palt base fraction, ss09 construction + shaping including vertical no-op coverage |
| `test_parallel.py` | 12 | Child-interpreter runner: SIGTERM to the parent, a signal mid-spawn, or a signal mid-cleanup still stops and reaps every child (incl. a SIGTERM-ignoring one); a failing child raises and stops its siblings; deferred SIGINT/SIGTERM re-raise on exit (winning over a block exception), restore handlers even when a signal lands mid-restore (directly or through another thread), roll back an interrupted setup, and are not shared with other threads |
| `test_release.py` | 9 | Offline coverage and CLI, GitHub asset URL and ZIP layout, npm package contents, variable slice order, missing files, CDN and self-hosted URLs |
| `test_webfont_build.py` | 43 | Range merge / dedup, unicode-range formatting incl. 5-digit, JIS row mapping, base partition / coverage, kana mark overlap and WOFF2 layout, strategy parser edge cases |

## Commands

| Command | Purpose |
|---|---|
| `make masters` | Build direct and adjusted Japanese masters |
| `make variable` | Build through Micro from the direct masters |
| `make variable-webfont` | Generate Micro subsets and CSS |
| `make preview` | Build the 16 static fonts and the demo site |
| `make font` | Build TTF for both families × all weights with `FONT_JOBS ?= 4` (one job per weight) |
| `make verify-edge-instances` | Build Thin / ExtraBold and verify InterVariable edge instance + final TTF metadata |
| `make webfont` | Build unicode-range subsets (depends on `font`) |
| `make release` | Build GitHub ZIP + npm + Pages package (depends on `webfont` and `variable-webfont`) |
| `make webfont-benchmark` | Throttled fetch benchmark of slicing strategy (builds only normal Regular) |
| `make npm-pack` | Dry-run npm package inspection |
| `make npm-publish` | Publish to npm |
| `make site` | Build the demo site (`site/dist/` doubles as the GitHub Pages artifact) |
| `make serve` | Local Vite dev server for the site |
| `make clean` | Remove `dist/` and `site/dist/` |
| `python3 -m font.build --jobs 4 [family] [weight ...]` | Build the full matrix or a slice in parallel (e.g. `normal Regular`) |
| `python3 -m font.verify_edge_instances` | Verify built Thin / ExtraBold edge outputs |
| `python3 -m pytest` | Run the test suite |

On every pull request and push to `main`, `.github/workflows/pages.yml`
runs pytest, installs site dependencies with `npm ci`, runs `npm run lint`
and builds the demo with `make site`. Only pushes to `main` and manual
runs upload the artifact and deploy it to GitHub Pages. Release packaging is run locally — see
`src/release/README.md` for the `make release` + `gh release upload`
flow.

## Dependencies

### Python

- `ofl-font-baker` (>= 0.4.12) — Composite font merge engine. Inherits
  base/sub identity records via `metadataMode`. Drives Stage 1 (bake)
  and Stage 3 (merge) of the build pipeline. 0.4.0 added
  `subFont.excludeCodepoints` and glyph-name collision rename, used by
  the merge step to keep CJK-conventional symbols on Noto. 0.4.1
  preserves vertical metrics (`vmtx` / `VORG`) and `vert` / `vrt2`
  GSUB mappings when glyphs are renamed or duplicated during the merge,
  so vertical typesetting of overridden glyphs continues to land at the
  base font's intended position. 0.4.5 adds `output.upm`, used by both
  the Noto bake and final merge stages to keep the pipeline on the 2048 UPM
  Inter grid. 0.4.6 scales layout tables when `output.upm` is applied, so
  the proportional and vertical positioning data consumed by this pipeline
  stays on the active build grid. 0.4.7 omits empty optional name records,
  avoiding macOS Font Book warnings for blank designer / designer URL
  metadata.
- `fonttools` (>= 4.67.0) — Font parsing, instancer, subsetter, GPOS / GSUB
  table editing.
- `brotli` (>= 1.2.1) — Explicit WOFF2 compression dependency.
- `pytest` (>= 9.1.1) — Test runner.
- `uharfbuzz` (>= 0.57.0) — Variable font generation and shaping tests.

Version 0.4.12 combines features with the same tag per language system,
so both Noto and Inter `ccmp` lookups run. It preserves Inter's GDEF
classes and mark sets for mark positioning and ligature processing,
and gives copied Inter glyphs a common vertical origin. Gen still adjusts
Japanese vertical metrics for outline scaling and the baseline shift.

Version 0.4.11 is a performance release: it saves the merged font once
(probing only GPOS for the hb.repack kern fallback), skips a redundant deep
copy of Latin lookups, and removes quadratic glyph-order loops. All 16 TTFs
and 2048 WOFF2 subsets built with it are table-identical to 0.4.10 builds,
and `make font` dropped from ~58 s to ~45 s.
Version 0.4.10 requires patched Brotli 1.2.1 or later; the font generation code is unchanged from 0.4.9.
Version 0.4.9 adds guarded package export destinations and staged replacement with rollback to preserve existing exports on failure.

### Node.js

- `worker/` uses `harfbuzzjs` for dynamic subsetting and Wrangler for local
  Workers tests and deployment.

- `vite` — Build tool / dev server.
- The site has no dependency on the webfont source — it loads the
  published npm package via jsDelivr.

### Reproducible development environment

Python 3.15.1 (`.python-version`) and Node.js 24.22.1 LTS
(`.node-version`) are the development and CI runtimes. Python requires
3.11 or newer. Use uv 0.13.5 and `uv sync --frozen --extra dev`; `uv.lock`
locks the build and test dependencies. `make` prefers `.venv/bin/python`
when available. Activate that environment for direct Python commands.
An optional local Node runtime under `.venv-node/bin` is also preferred by
`make`; the user shell and system Node installation are unchanged.
Install site dependencies with `npm ci` under `site/` using the pinned Node
runtime. TypeScript remains on 6.0.3 because typescript-eslint 8.72.0
requires TypeScript <6.1. HarfBuzz.js 1.6.4 uses the public ESM API;
its generated composition shape data remains unchanged from 0.10.3.
CI uses the same runtime files and frozen Python/npm dependency sets.

For dependency upgrades, build both environments from the same source and
compare the complete TTF and WOFF2 trees with
`python scripts/compare_fonts.py BEFORE AFTER --output report.json`.
The comparison checks every decompressed SFNT table and ignores only
`head.created`, `head.modified`, and `head.checkSumAdjustment`.
It reports raw byte equality separately. For differing tables it compares
TTX data, unwrapping equivalent GSUB/GPOS Extension lookups; physical
offset/layout differences are recorded as `encoding_only`. It fails on
missing/added fonts or any remaining semantic difference. A difference requires investigation; it
is not automatically treated as a visual regression.

### October 2026 dependency verification

The reference is the published GitHub Release **v0.8.0** asset
`GenInterfaceJP-0.8.0.zip` (SHA-256
`7619cbc173941d0620d9f8c851c268c20f49237f3411369945e0aec50f222eb2`).
All 16 rebuilt TTFs match its outlines, metrics, cmap, name and layout
rules. Apart from timestamps/checksum adjustment, only `BASE` differs.
fontTools 4.64.0 added BASE instancing (#4137): variable BASE coordinates
are now resolved at the selected Noto weight and the variation store is
removed. For Regular, horizontal `icfb` changes from -137 to -166 and
`icft` from 1694 to 1722 (UPM 2048); `ideo` and `romn` stay unchanged.
This is a real metadata change, not a byte-identical rebuild. Applications
that use BASE alignment may behave differently. HarfBuzz shaping matches
in all 512 tested cases across 16 fonts, including the complete cmap,
Japanese/Latin samples, horizontal/vertical directions and ss09/halt/vhal.
The existing edge-instance verifier has stale legacy-name expectations:
it expects IDs 1/2 to contain the typographic family/weight, while both
the published and rebuilt fonts use style-linked legacy names (e.g.
`Gen Interface JP Thin` / `Regular`); IDs 16/17 carry the family/weight.
Its eight name failures predate this environment update.

## Maintaining This Document

Update this file (and `ARCHITECTURE.ja.md`) whenever a change touches:

- the build pipeline shape (stage boundaries, file outputs, intermediate
  artefacts)
- the proportional / tracking / bbox-strip policy
- the webfont subsetting strategy or output layout
- the release packaging surface (zip names, npm package shape, manifest
  fields)
- test infrastructure (fixtures, file split)
- vendor dependencies or CI workflow steps

Keeping the doc in sync with the code is part of the change, not a
follow-up.
