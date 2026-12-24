#!/usr/bin/env python3
"""
Build Gen Interface JP font families.

Static builds use font.noto_master for outlines and advances. The direct
build prepares the 2048-UPM layout sources and uses the original transform.

Direct master preparation per weight:
  1. Bake Noto Sans JP variable → static TTF  (font-baker, base-only,
                                                metadataMode=inheritBase,
                                                output.upm=2048; shared by
                                                both families)
  Then per family:
  2. Convert to proportional metrics           (palt-based, proportional.py)
  3. Apply tracking                            (horizontal hmtx + vertical vmtx)
  4. Merge Inter/InterDisplay + proportional Noto  (font-baker, with
     subFont.excludeCodepoints to keep CJK-conventional symbols on Noto)
  5. Patch the merged font in memory and save once (vmtx body scale,
     ss09/halt/vhal, zero-width VS1-16 + ZWNJ/ZWJ)
  6. Validate final cmap / glyph order / layout-table integrity

Families:
  - Gen Interface JP         : Inter       + proportional Noto, tracking +30 (kana/punct +45, vertical JP +9) at 1000 UPM
  - Gen Interface JP Display : InterDisplay + proportional Noto, tracking +0

Outputs TTF into dist/ttf/. Web delivery (subset WOFF2 chunks served via
unicode-range) is generated separately by the webfont module from these
TTF outputs — see src/webfont/.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import copy
from contextlib import contextmanager
import logging
import os
import sys

from fontTools.ttLib import TTFont
from fontTools.ttLib.reorderGlyphs import reorderGlyphs
from fontTools.varLib import instancer
from merge_fonts import merge_fonts, parse_codepoint_list
from parallel import run_parallel
from project_metadata import project_version as read_project_version
from .proportional import (
    _install_halt_feature,
    _install_ss09_punctuation_feature,
    _install_vhal_feature,
    _read_palt,
    _read_single_pos_feature,
    _remove_prop_features,
    _scale_position_adjustment,
    make_proportional,
)


# ---------------------------------------------------------------------------
# UPM policy
# ---------------------------------------------------------------------------

# Noto Sans JP's source data is 1000 UPM, but Inter / Inter Display are 2048
# UPM. Bake Noto intermediates and final merged fonts at Inter's native UPM so
# Latin outlines and metrics do not get rounded down to the Noto grid.
SOURCE_UPM = 1000
TARGET_UPM = 2048


def _scale_design_unit(value: int, target_upm: int = TARGET_UPM) -> int:
    """Scale a project design-unit value from Noto's 1000 UPM grid."""
    return round(value * target_upm / SOURCE_UPM)


def _scale_design_adjustment(
    adjustment: tuple[int, int],
    target_upm: int = TARGET_UPM,
) -> tuple[int, int]:
    """Scale a two-value OpenType adjustment from the 1000 UPM design grid."""
    first, second = adjustment
    return (_scale_design_unit(first, target_upm), _scale_design_unit(second, target_upm))


def _scale_design_adjustments(
    adjustments: dict[str, tuple[int, int]],
    target_upm: int = TARGET_UPM,
) -> dict[str, tuple[int, int]]:
    """Scale glyph-keyed OpenType adjustment records from 1000 UPM."""
    return {
        glyph_name: _scale_design_adjustment(adjustment, target_upm)
        for glyph_name, adjustment in adjustments.items()
    }


def _scale_glyph_spacing(
    spacing: dict | None,
    target_upm: int = TARGET_UPM,
) -> dict | None:
    """Scale codepoint-keyed sidebearing adjustments from 1000 UPM."""
    if not spacing:
        return spacing
    return {
        key: _scale_design_adjustment(deltas, target_upm)
        for key, deltas in spacing.items()
    }


def _assert_target_upm(font: TTFont, path: str) -> None:
    """Fail clearly if a build stage did not produce Inter-native UPM."""
    upm = font["head"].unitsPerEm
    if upm != TARGET_UPM:
        raise RuntimeError(
            f"Expected {path} to be {TARGET_UPM} UPM, got {upm}. "
            "Check that the installed ofl-font-baker supports output.upm."
        )


# ---------------------------------------------------------------------------
# Family / weight matrix
# ---------------------------------------------------------------------------

# (output_weight, weight_name, noto_wght_axis_value)
#
# The third column is the wght-axis location used to instantiate Noto Sans JP.
# Most Latin sources use Inter's discrete static masters. Thin and ExtraBold
# are special-cased below to use InterVariable instances at wght=125/775 while
# keeping public metadata at 100/800. Noto's variable axis is non-linear:
# pulling the axis at 400 yields a CJK weight that visually reads lighter than
# Inter Regular. The values below were tuned by eye-matching CJK stem density
# to each Latin master, hence the off-grid numbers (e.g. 465 for Regular,
# 800 for Bold).
WEIGHTS = [
    (100, "Thin",        100),
    (200, "ExtraLight",  270),
    (300, "Light",       355),
    (400, "Regular",     465),
    (500, "Medium",      575),
    (600, "SemiBold",    690),
    (700, "Bold",        800),
    (800, "ExtraBold",   900),
]

# Noto-sourced glyphs that should keep their original advance during the
# tracking pass. These characters are normally repeated or tiled, so adding
# artificial sidebearings breaks the intended no-gap rhythm.
TRACKING_IGNORE_CODEPOINTS = (
    "U+2500-U+257F",   # Box Drawing
    "U+2580-U+259F",   # Block Elements
    "U+2025",          # ‥ TWO DOT LEADER
    "U+22EF",          # ⋯ MIDLINE HORIZONTAL ELLIPSIS
    "U+3030",          # 〰 WAVY DASH
    "U+FE19",          # ︙ PRESENTATION FORM FOR VERTICAL HORIZONTAL ELLIPSIS
    "U+FE30-U+FE34",   # ︰ ︱ ︲ ︳ ︴
    "U+FE49-U+FE4F",   # ﹉ ﹊ ﹋ ﹌ ﹍ ﹎ ﹏
    "U+FF65",          # ･ HALFWIDTH KATAKANA MIDDLE DOT
    "U+2E3A",          # ⸺ TWO-EM DASH
    "U+2E3B",          # ⸻ THREE-EM DASH
    "U+FF3F",          # ＿ FULLWIDTH LOW LINE
    "U+FFE3",          # ￣ FULLWIDTH MACRON
)

# These yakumono punctuation/symbol glyphs keep a reduced baked base metric
# and expose the former palt residual through the ss09 "約物半角" stylistic set
# instead of receiving hand-tuned hmtx spacing. They still receive tracking.
PALT_FEATURE_CHARS = (
    "、", "。", "，", "．",
    "〈", "〉", "《", "》",
    "「", "」", "『", "』",
    "【", "】", "〔", "〕",
    "〖", "〗", "〘", "〙",
    "〚", "〛", "（", "）",
    "｛", "｝", "｟", "｠",
    "〝", "〞", "〟", "［", "］",
    "！", "？", "・", "：", "；",
    "〒", "＂", "＃", "＄", "＆",
    "＇", "＊", "＾", "｀", "￥",
)

# Optional ss09 yakumono still need a reasonably tight default when callers do
# not enable the feature. Bake this fraction into hmtx, then expose only the
# remaining palt delta through ss09 alternates.
RUNTIME_PALT_BASE_SCALE = 0.34

# Noto's weight-dependent palt FeatureVariation changes Bold/ExtraBold spacing
# abruptly. Use the baseline vendor palt as the source of truth for every
# weight, matching the historical Gen Interface JP spacing policy.
_baseline_palt_cache: dict[str, tuple[int, int]] | None = None
_baseline_vhal_cache: dict[str, tuple[int, int]] | None = None

# Glyphs listed here get full Noto palt baked like every other non-optional
# palt glyph, then receive explicit hmtx spacing after tracking. Keep this
# list limited to small kana that need breathing room after palt; yakumono
# belongs in PALT_FEATURE_CHARS so optional tightening stays in ss09.
PALT_SPACE_ADJUSTMENTS = {
    "ぁ": (15, 15),
    "ぃ": (15, 15),
    "ぅ": (15, 15),
    "ぇ": (15, 15),
    "ぉ": (15, 15),
    "っ": (15, 15),
    "ゃ": (15, 15),
    "ゅ": (15, 15),
    "ょ": (30, 35),
    "ゎ": (15, 15),
    "ゕ": (15, 15),
    "ゖ": (15, 15),
    "ァ": (15, 15),
    "ィ": (10, 10),
    "ゥ": (15, 15),
    "ェ": (15, 15),
    "ォ": (15, 15),
    "ッ": (15, 15),
    "ャ": (10, 15),
    "ュ": (15, 15),
    "ョ": (15, 15),
    "ヮ": (15, 15),
    "ヵ": (15, 15),
    "ヶ": (15, 15),
}


NORMAL_TRACKING = 30
NORMAL_TRACKING_KANA = 45
NORMAL_VERTICAL_TRACKING = 9
DISPLAY_TRACKING = 0
DISPLAY_TRACKING_KANA = 0
DISPLAY_VERTICAL_TRACKING = 0


FAMILIES = {
    "normal": {
        "familyName": "Gen Interface JP",
        "interPrefix": "Inter",
        "interFamilyName": "Inter",
        "interOpsz": 14,
        "tracking": NORMAL_TRACKING,
        "trackingKana": NORMAL_TRACKING_KANA,
        "verticalTracking": NORMAL_VERTICAL_TRACKING,
        "trackingIgnore": TRACKING_IGNORE_CODEPOINTS,
        "runtimePalt": PALT_FEATURE_CHARS,
        "folderPrefix": "GenInterfaceJP",
        # Per-glyph sidebearing tweaks applied after tracking. Map a
        # codepoint (int) or single-char string to a (lsb_delta, rsb_delta)
        # pair in design units. Positive deltas add whitespace, negative
        # tighten. Populate when a specific glyph needs a manual margin
        # nudge that palt + tracking alone can't reach.
        "glyphSpacing": {
            **PALT_SPACE_ADJUSTMENTS,
            "く": (30, 0),
        },
    },
    "display": {
        "familyName": "Gen Interface JP Display",
        "interPrefix": "InterDisplay",
        "interFamilyName": "Inter Display",
        "interOpsz": 32,
        "tracking": DISPLAY_TRACKING,
        "trackingKana": DISPLAY_TRACKING_KANA,
        "verticalTracking": DISPLAY_VERTICAL_TRACKING,
        "trackingIgnore": TRACKING_IGNORE_CODEPOINTS,
        "runtimePalt": PALT_FEATURE_CHARS,
        "folderPrefix": "GenInterfaceJPDisplay",
        "glyphSpacing": {
            **PALT_SPACE_ADJUSTMENTS,
            "く": (30, 0),
        },
    },
}

# ---------------------------------------------------------------------------
# Filesystem layout
# ---------------------------------------------------------------------------

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VENDOR_FONTS = os.path.join(ROOT, "vendor", "fonts")
INTER_DIR = os.path.join(VENDOR_FONTS, "Inter-4.1", "extras", "ttf")
INTER_VARIABLE = os.path.join(VENDOR_FONTS, "Inter-4.1", "InterVariable.ttf")
NOTO_VARIABLE = os.path.join(VENDOR_FONTS, "Noto_Sans_JP", "NotoSansJP-VariableFont_wght.ttf")
DIST = os.path.join(ROOT, "dist")
DIST_TTF = os.path.join(DIST, "ttf")


INTER_VARIABLE_EDGE_WEIGHTS = {
    "Thin": {
        "wght": 125,
        "outputWeight": 100,
    },
    "ExtraBold": {
        "wght": 775,
        "outputWeight": 800,
    },
}

STATIC_INSTANCE_VARIATION_TABLES = (
    "fvar",
    "gvar",
    "avar",
    "HVAR",
    "MVAR",
    "VVAR",
    "STAT",
)


def _axis_value_slug(value: float) -> str:
    """Return a stable filename fragment for an axis coordinate."""
    if float(value).is_integer():
        return str(int(value))
    return str(value).replace(".", "p")


def _default_inter_static_path(family: dict, weight_name: str) -> str:
    """Return the vendor static Inter path for a family/weight."""
    return os.path.join(INTER_DIR, f"{family['interPrefix']}-{weight_name}.ttf")


def _name_record_value(record, value: str) -> None:
    """Replace a name record while preserving its platform encoding."""
    record.string = value.encode(record.getEncoding(), errors="replace")


def _set_inter_static_names(font: TTFont, family_name: str, weight_name: str) -> None:
    """Stamp static Inter instance name records to match vendor statics."""
    legacy_family = f"{family_name} {weight_name}"
    postscript_family = family_name.replace(" ", "")
    replacements = {
        1: legacy_family,
        2: "Regular",
        4: legacy_family,
        6: f"{postscript_family}-{weight_name}",
        16: family_name,
        17: weight_name,
    }
    name_table = font["name"]
    name_table.names = [
        record for record in name_table.names
        if record.nameID != 25
    ]
    for record in name_table.names:
        value = replacements.get(record.nameID)
        if value is not None:
            _name_record_value(record, value)
    for name_id, value in replacements.items():
        name_table.setName(value, name_id, 3, 1, 0x409)
        name_table.setName(value, name_id, 1, 0, 0)


def _inter_variable_instance_path(
    family: dict,
    weight_name: str,
    axes: dict[str, float],
    out_dir: str,
) -> str:
    """Return the generated static Inter instance path."""
    instance_dir = os.path.join(out_dir, "InterVariable")
    return os.path.join(
        instance_dir,
        (
            f"{family['interPrefix']}-{weight_name}"
            f"-wght{_axis_value_slug(axes['wght'])}"
            f"-opsz{_axis_value_slug(axes['opsz'])}.ttf"
        ),
    )


def _build_inter_variable_instance(
    family: dict,
    weight_num: int,
    weight_name: str,
    out_dir: str,
) -> str:
    """Instantiate InterVariable at the public weight or tuned edge weight."""
    config = INTER_VARIABLE_EDGE_WEIGHTS.get(
        weight_name, {"wght": weight_num, "outputWeight": weight_num}
    )
    expected_weight = config["outputWeight"]
    if weight_num != expected_weight:
        raise ValueError(
            f"{weight_name} variable instance must be stamped as "
            f"usWeightClass {expected_weight}, got {weight_num}."
        )
    axes = {
        "wght": config["wght"],
        "opsz": family["interOpsz"],
    }
    if not os.path.isfile(INTER_VARIABLE):
        raise FileNotFoundError(f"Inter variable font not found: {INTER_VARIABLE}")
    out_path = _inter_variable_instance_path(family, weight_name, axes, out_dir)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    variable_font = TTFont(INTER_VARIABLE)
    try:
        font = instancer.instantiateVariableFont(variable_font, axes, inplace=False)
    finally:
        variable_font.close()

    try:
        font["OS/2"].usWeightClass = weight_num
        _set_inter_static_names(font, family["interFamilyName"], weight_name)
        for table_tag in STATIC_INSTANCE_VARIATION_TABLES:
            if table_tag in font:
                del font[table_tag]
        font.save(out_path)
    finally:
        font.close()
    return out_path


def _inter_source_path(
    family: dict,
    weight_num: int,
    weight_name: str,
    out_dir: str,
) -> str:
    """Return the Inter sub-font source, generating edge instances as needed."""
    if weight_name in INTER_VARIABLE_EDGE_WEIGHTS:
        return _build_inter_variable_instance(family, weight_num, weight_name, out_dir)
    return _default_inter_static_path(family, weight_name)


def _project_version() -> str:
    """Read the project version used for final generated font metadata."""
    return read_project_version(ROOT)


def _final_output_metadata(
    family_name: str,
    weight_num: int,
    version: str,
) -> dict[str, object]:
    """Return font-baker output metadata for the final Gen Interface JP TTF."""
    return {
        "familyName": family_name,
        "weight": weight_num,
        "italic": False,
        "width": 5,
        "metricsSource": "sub",
        "upm": TARGET_UPM,
        "version": version,
        "manufacturer": "Yamato Iizuka",
        "manufacturerURL": "https://yamatoiizuka.com",
    }


# Codepoints whose glyphs should stay sourced from the base Noto font even
# when Inter/InterDisplay also encodes them. Forwarded as
# subFont.excludeCodepoints to font-baker, which strips them from the sub
# cmap before merge so the base outline survives. Edit to tune merge policy.
#
# ◎ (U+25CE) is intentionally absent: Inter does not encode U+25CE itself,
# but encodes U+0298 with glyph name ``uni25CE`` which used to silently
# overwrite Noto's bullseye. font-baker now detects that glyph-name
# collision and renames the sub glyph to ``uni25CE.sub``, so excluding the
# codepoint here is unnecessary.
SUB_EXCLUDE_CODEPOINTS = [
    "U+2460-U+2469",   # ① ② ③ ④ ⑤ ⑥ ⑦ ⑧ ⑨
    "U+24EA",          # ⓪
    "U+2780-U+2788",   # ➀-➈ (Dingbat Sans-Serif Circled aliases of ①-⑨)
    "U+24B6-U+24CF",   # Ⓐ-Ⓩ
    "U+1F130-U+1F149", # 🄰-🅉
    "U+203B",          # ※
    "U+2295",          # ⊕
    "U+2296",          # ⊖
    "U+2297",          # ⊗
    "U+2298",          # ⊘
    "U+25EF",          # ◯
]
# Note: Dingbat Sans-Serif Circled has no 0 (Unicode never assigned one).
# ➉ (U+2789) exists but Inter does not encode it, so excluding it is moot.
# Negative-circled families (❶-❿ U+2776-U+277F, ➊-➓ U+278A-U+2793) are
# absent from Inter entirely, so they fall through to Noto without help.

# Default-ignorable controls needed to avoid tofu in literal composers when
# Gen owns an emoji-capable base text symbol followed by a variation selector
# (for example U+2764 U+FE0F). U+200B and U+FEFF already come from Inter.
DEFAULT_IGNORABLE_CODEPOINTS = frozenset((
    0x200C,  # ZERO WIDTH NON-JOINER
    0x200D,  # ZERO WIDTH JOINER
    *range(0xFE00, 0xFE10),  # VARIATION SELECTOR-1..16
))

# Vertical alignment between Inter and Noto.
#
# When the merged font hands its baseline to Inter (`metricsSource: "sub"`),
# Noto sits a touch low — its CJK ideographs visually rest below the Latin
# x-height baseline. BASELINE_OFFSET nudges every Noto glyph up by 25 units
# so capitals and ideographs share an optical baseline. SCALE shrinks Noto
# to ~92.5% so a CJK character lines up in width with the cap-height of
# Inter at the same nominal point size — a typographic convention for
# Latin/CJK pairing where CJK is slightly down-scaled to feel proportionate.
BASELINE_OFFSET = 25
SCALE = 0.925


# ---------------------------------------------------------------------------
# Glyph classification (codepoint-driven)
# ---------------------------------------------------------------------------

def _glyph_codepoint(glyph_name: str) -> int | None:
    """Parse the codepoint from an Adobe-style 'uniXXXX' glyph name.

    Glyph names that don't follow the convention return None. The check is
    deliberately tolerant: any prefix matching ``uni<4 hex>`` parses, even
    if extra characters follow (Noto sometimes ships names like
    ``uni3042.alt`` which we still treat as U+3042). Names lacking the
    ``uni`` prefix or with non-hex characters return None — those glyphs
    are excluded from kana/CJK classification rather than misclassified.
    """
    if not glyph_name.startswith("uni"):
        return None
    try:
        return int(glyph_name[3:7], 16)
    except (ValueError, IndexError):
        return None


def _reverse_cmap(font: TTFont) -> dict[str, set[int]]:
    """Return glyph-name -> codepoint set from the font's best cmap."""
    cmap = font.getBestCmap() or {}
    reverse: dict[str, set[int]] = {}
    for cp, glyph_name in cmap.items():
        reverse.setdefault(glyph_name, set()).add(cp)
    return reverse


_TRACKING_IDEOGRAPH_ALIGNED_CODEPOINTS = frozenset({
    0x3000,  # IDEOGRAPHIC SPACE
    0xFF0F,  # FULLWIDTH SOLIDUS
    0xFF3C,  # FULLWIDTH REVERSE SOLIDUS
})


def _is_kana_or_punct_codepoint(cp: int) -> bool:
    """Return True for codepoints that use the kana/punctuation tracking policy."""
    if cp in _TRACKING_IDEOGRAPH_ALIGNED_CODEPOINTS:
        # These codepoints align to the ideograph grid, so they keep base
        # tracking and match kanji advances rather than kana/punctuation rhythm.
        return False
    return (
        0x3001 <= cp <= 0x303F    # CJK Symbols and Punctuation (。、・「」…)
        or 0x3040 <= cp <= 0x309F  # Hiragana
        or 0x30A0 <= cp <= 0x30FF  # Katakana
        or 0x31F0 <= cp <= 0x31FF  # Katakana Phonetic Extensions
        or 0xFF00 <= cp <= 0xFFEF  # Halfwidth and Fullwidth Forms
    )


def _is_kana_or_punct(
    glyph_name: str,
    reverse_cmap: dict[str, set[int]] | None = None,
) -> bool:
    """Return True for glyphs carrying kana / CJK punctuation codepoints.

    Used by tracking to apply a separate (usually larger) tracking value
    to kana and punctuation, since they read at a wider rhythm than Latin
    when set at the same nominal size.

    Tracking is a user-facing codepoint policy, so cmap is authoritative:
    if a shared glyph is encoded by both a kana/punctuation codepoint and a
    non-kana codepoint, the kana/punctuation policy wins. Glyphs absent from
    cmap (for example GSUB alternates such as ``uni3042.ss09``) fall back to
    tolerant ``uniXXXX`` name parsing.
    """
    if reverse_cmap is not None and glyph_name in reverse_cmap:
        return any(
            _is_kana_or_punct_codepoint(cp)
            for cp in reverse_cmap[glyph_name]
        )
    cp = _glyph_codepoint(glyph_name)
    if cp is None:
        return False
    return _is_kana_or_punct_codepoint(cp)


# ---------------------------------------------------------------------------
# GSUB feature inspection
# ---------------------------------------------------------------------------

def _get_vert_alternates(font: TTFont) -> set[str]:
    """Return glyph names that appear as targets of ``vert`` / ``vrt2`` lookups.

    These are the rotated / vertical-form variants the OpenType engine picks
    up when set with vertical writing mode. We collect them so the proportional
    pass and the bbox-strip pass can avoid touching them: vertical-only glyphs
    don't contribute to the horizontal rhythm we're tuning, and rewriting
    their metrics would mismatch what the unrotated original expects.

    Only single-substitution lookups are walked (``hasattr(st, "mapping")``).
    Vertical lookups in Noto are exclusively single-subs in practice.
    """
    gsub = font.get("GSUB")
    if gsub is None or gsub.table is None or gsub.table.FeatureList is None:
        return set()
    alts = set()
    for fr in gsub.table.FeatureList.FeatureRecord:
        if fr.FeatureTag in ("vert", "vrt2"):
            for li in fr.Feature.LookupListIndex:
                lookup = gsub.table.LookupList.Lookup[li]
                for st in lookup.SubTable:
                    if hasattr(st, "mapping"):
                        alts.update(st.mapping.values())
    return alts


# ---------------------------------------------------------------------------
# CJK / kana classification
# ---------------------------------------------------------------------------

def _is_cjk_codepoint(cp: int) -> bool:
    """Return True for CJK ideograph / radical / compatibility ranges.

    These are the glyphs we keep at full-width metrics — palt's narrowing
    is for kana/punctuation rhythm, but a Han ideograph squeezed below
    full-width loses its grid alignment with surrounding kanji. The block
    list mirrors what Adobe and Google Noto treat as "ideographic" for
    the purposes of full-width preservation.
    """
    return (
        0x2E80 <= cp <= 0x2EFF      # CJK Radicals Supplement
        or 0x2F00 <= cp <= 0x2FDF   # Kangxi Radicals
        or 0x3020 <= cp <= 0x3029   # Hangzhou-style numerals (〇〡〢…)
        or 0x3038 <= cp <= 0x303B   # CJK Symbols: 〸〹〺〻
        or 0x3100 <= cp <= 0x312F   # Bopomofo
        or 0x3130 <= cp <= 0x318F   # Hangul Compatibility Jamo
        or 0x3190 <= cp <= 0x319F   # Kanbun
        or 0x31A0 <= cp <= 0x31EF   # Bopomofo Extended + CJK Strokes
        or 0x3200 <= cp <= 0x32FF   # Enclosed CJK Letters and Months
        or 0x3300 <= cp <= 0x33FF   # CJK Compatibility
        or 0x3400 <= cp <= 0x4DBF   # CJK Unified Ideographs Extension A
        or 0x4E00 <= cp <= 0x9FFF   # CJK Unified Ideographs
        or 0xF900 <= cp <= 0xFAFF   # CJK Compatibility Ideographs
        or 0x20000 <= cp <= 0x2FA1F  # CJK Extensions B-F + Supplements
    )


def _split_cmap_codepoint_glyph(
    font: TTFont,
    codepoint: int,
    new_glyph_name: str,
) -> str | None:
    """Give one cmap codepoint its own glyph copy when it shares a glyph.

    Noto maps both U+2027 (‧) and U+30FB (・) to ``uni2027``. The spacing
    policy treats them differently, so U+30FB needs an independent hmtx/glyf
    record before palt and manual spacing are applied. The source glyph name
    is returned so callers can copy palt override data when needed.
    """
    cmap = font.getBestCmap() or {}
    source_glyph = cmap.get(codepoint)
    if source_glyph is None:
        return None
    if source_glyph == new_glyph_name:
        return source_glyph

    glyph_order = font.getGlyphOrder()
    if new_glyph_name not in glyph_order:
        font.setGlyphOrder([*glyph_order, new_glyph_name])
        font["glyf"][new_glyph_name] = copy.deepcopy(font["glyf"][source_glyph])
        font["hmtx"].metrics[new_glyph_name] = font["hmtx"].metrics[source_glyph]
        if "vmtx" in font and source_glyph in font["vmtx"].metrics:
            font["vmtx"].metrics[new_glyph_name] = font["vmtx"].metrics[source_glyph]

    for table in font["cmap"].tables:
        if table.cmap.get(codepoint) == source_glyph:
            table.cmap[codepoint] = new_glyph_name

    return source_glyph


# ---------------------------------------------------------------------------
# Bbox / head-table cleanup
# ---------------------------------------------------------------------------

# Threshold for "extreme" glyphs whose bbox dominates head.yMax/yMin. Values
# are kept in the project design grid (1000 UPM) and scaled to the font's
# active UPM before comparison. The legitimate Latin/CJK content of Noto stays
# well within these bounds, so anything past them is the vertical-only
# iteration-mark glyphs we want to neutralise.
_EXTREME_YMAX = 1200
_EXTREME_YMIN = -400
_VERTICAL_REPEAT_MARK_CODEPOINTS = tuple(range(0x3031, 0x3036))


def _strip_extreme_glyphs(font: TTFont) -> None:
    """Neutralise vertical-only repeat marks and bbox outliers.

    Targets vertical-text-only glyphs (kana iteration marks 〱〲〳〴〵 and
    their vert/vrt2 alternates). The extreme full-form glyphs inflate
    head.yMax/yMin, and the upper/lower-half remnants can confuse Adobe's
    Japanese composer when pasted into horizontal text. Acceptable trade-off
    for a horizontal-only UI font: vertical typesetting is out of scope
    (see docs/ARCHITECTURE.md).

    Removing the glyph slots outright would shift every later index in
    GSUB / GPOS lookups. Instead we keep the slot in place and only
    replace the outline with an empty Glyph — the bbox no longer
    contributes to head, and dropping the cmap entry makes the
    codepoint fall through to .notdef when typed.
    """
    from fontTools.ttLib.tables._g_l_y_f import Glyph

    glyf = font["glyf"]
    hmtx = font["hmtx"]
    to_remove = set()
    cmap = font.getBestCmap() or {}
    upm = font["head"].unitsPerEm
    extreme_ymax = _scale_design_unit(_EXTREME_YMAX, upm)
    extreme_ymin = _scale_design_unit(_EXTREME_YMIN, upm)
    to_remove.update(
        glyph_name
        for cp, glyph_name in cmap.items()
        if cp in _VERTICAL_REPEAT_MARK_CODEPOINTS
    )
    for gname in font.getGlyphOrder():
        g = glyf[gname]
        if g.numberOfContours == 0:
            continue
        if not hasattr(g, "yMax") or g.yMax is None:
            continue
        if g.yMax > extreme_ymax or g.yMin < extreme_ymin:
            to_remove.add(gname)

    if not to_remove:
        return

    # Replace each target glyph with an empty outline.
    for gname in to_remove:
        empty = Glyph()
        empty.numberOfContours = 0
        empty.xMin = empty.yMin = empty.xMax = empty.yMax = 0
        glyf[gname] = empty
        if gname in hmtx.metrics:
            hmtx.metrics[gname] = (0, 0)

    # Drop cmap entries so typing these codepoints falls through to .notdef.
    for table in font["cmap"].tables:
        table.cmap = {cp: g for cp, g in table.cmap.items() if g not in to_remove}

    # Tidy GSUB: remove single-substitution mappings touching these glyphs.
    gsub = font.get("GSUB")
    if gsub is not None and gsub.table and gsub.table.LookupList:
        for lookup in gsub.table.LookupList.Lookup:
            for st in lookup.SubTable:
                if hasattr(st, "mapping"):
                    st.mapping = {
                        k: v for k, v in st.mapping.items()
                        if k not in to_remove and v not in to_remove
                    }


# ---------------------------------------------------------------------------
# Default-ignorable cmap fillers
# ---------------------------------------------------------------------------

def _adobe_bmp_glyph_name(codepoint: int) -> str:
    """Return the Adobe-style glyph name used for a BMP codepoint."""
    return f"uni{codepoint:04X}"


def _available_default_ignorable_glyph_name(codepoint: int, glyphs: set[str]) -> str:
    """Return an unused glyph name for a default-ignorable codepoint."""
    base_name = _adobe_bmp_glyph_name(codepoint)
    if base_name not in glyphs:
        return base_name

    # Inter currently maps U+FEFF to a glyph named ``uni200D``. Keep that
    # existing glyph untouched and append a codepoint-specific suffixed glyph
    # so U+200D still has its own reverse-cmap target.
    suffix = "defaultIgnorable"
    candidate = f"{base_name}.{suffix}"
    if candidate not in glyphs:
        return candidate
    index = 1
    while True:
        candidate = f"{base_name}.{suffix}{index}"
        if candidate not in glyphs:
            return candidate
        index += 1


def _encoded_cmap_codepoints(font: TTFont) -> set[int]:
    """Return codepoints already encoded in non-UVS cmap subtables."""
    encoded: set[int] = set()
    for table in font["cmap"].tables:
        if table.format == 14:
            continue
        encoded.update(table.cmap)
    return encoded


def _add_default_ignorable_glyphs(font: TTFont) -> int:
    """Add empty zero-width glyphs for selected default-ignorable controls.

    The glyphs are appended after the post-merge font-baker output so they do
    not pass through proportionalisation or tracking. Existing cmap entries
    are left untouched, making the step future-proof if a vendor source later
    encodes any of these controls itself.
    """
    from fontTools.ttLib.tables._g_l_y_f import Glyph

    existing_codepoints = _encoded_cmap_codepoints(font)
    to_add = [
        cp for cp in sorted(DEFAULT_IGNORABLE_CODEPOINTS)
        if cp not in existing_codepoints
    ]
    if not to_add:
        return 0

    glyph_order = font.getGlyphOrder()
    glyphs = set(glyph_order)
    additions = {}
    for cp in to_add:
        glyph_name = _available_default_ignorable_glyph_name(cp, glyphs)
        additions[cp] = glyph_name
        glyphs.add(glyph_name)

    new_glyphs = list(additions.values())
    font.setGlyphOrder([*glyph_order, *new_glyphs])

    for glyph_name in new_glyphs:
        empty = Glyph()
        empty.numberOfContours = 0
        empty.xMin = empty.yMin = empty.xMax = empty.yMax = 0
        font["glyf"][glyph_name] = empty
        font["hmtx"].metrics[glyph_name] = (0, 0)
        if "vmtx" in font:
            font["vmtx"].metrics[glyph_name] = (0, 0)

    if "maxp" in font:
        font["maxp"].numGlyphs = len(font.getGlyphOrder())

    for table in font["cmap"].tables:
        if table.format not in (4, 12):
            continue
        if table.platformID not in (0, 3):
            continue
        table.cmap.update(additions)

    return len(to_add)


# ---------------------------------------------------------------------------
# Tracking
# ---------------------------------------------------------------------------

def _glyphs_for_codepoints(
    font: TTFont,
    codepoint_entries: list | tuple | set | None,
) -> set[str]:
    """Resolve codepoint / single-character entries to glyph names via cmap.

    Used for user-facing codepoint policies such as runtime palt targets and
    tracking-ignore ranges. cmap resolution is the correct source of truth
    for those policies rather than glyph-name parsing.
    """
    codepoints = _codepoints_for_entries(codepoint_entries)
    cmap = font.getBestCmap() or {}
    return {glyph_name for cp, glyph_name in cmap.items() if cp in codepoints}


def _codepoints_for_entries(codepoint_entries: list | tuple | set | None) -> set[int]:
    """Resolve mixed codepoint entries into integer codepoints."""
    if not codepoint_entries:
        return set()
    entries = (
        tuple(codepoint_entries)
        if isinstance(codepoint_entries, set)
        else codepoint_entries
    )
    codepoints = set()
    parse_entries = []
    for entry in entries:
        if isinstance(entry, str) and len(entry) == 1:
            codepoints.add(ord(entry))
        else:
            parse_entries.append(entry)
    if parse_entries:
        codepoints.update(parse_codepoint_list(parse_entries))
    return codepoints


def _is_japanese_vertical_body_codepoint(cp: int) -> bool:
    """Return True for glyphs whose vertical body should follow Noto scale."""
    return (
        _is_cjk_codepoint(cp)
        or 0x3000 <= cp <= 0x303F    # CJK Symbols and Punctuation
        or 0x3040 <= cp <= 0x309F    # Hiragana
        or 0x30A0 <= cp <= 0x30FF    # Katakana
        or 0x31F0 <= cp <= 0x31FF    # Katakana Phonetic Extensions
        or 0xFE10 <= cp <= 0xFE4F    # Vertical forms / CJK compatibility forms
        or 0xFF00 <= cp <= 0xFFEF    # Halfwidth and Fullwidth Forms
    )


def _vertical_body_extra_codepoints() -> set[int]:
    """Return configured Japanese punctuation/symbol codepoints outside blocks."""
    return _codepoints_for_entries(
        (
            *TRACKING_IGNORE_CODEPOINTS,
            *PALT_FEATURE_CHARS,
            *PALT_SPACE_ADJUSTMENTS.keys(),
        )
    )


def _vertical_body_glyphs(font: TTFont) -> set[str]:
    """Resolve final glyphs whose vertical advance should match Noto scale."""
    cmap = font.getBestCmap() or {}
    extra_codepoints = _vertical_body_extra_codepoints()
    glyphs = {
        glyph_name
        for cp, glyph_name in cmap.items()
        if _is_japanese_vertical_body_codepoint(cp) or cp in extra_codepoints
    }
    glyphs.update(_get_vert_alternates(font))
    return glyphs


def _glyph_y_max(font: TTFont, glyph_name: str) -> int:
    """Return a glyph's yMax, treating empty glyphs as origin-height."""
    glyph = font["glyf"][glyph_name]
    if glyph.isComposite():
        glyph.recalcBounds(font["glyf"])
    if getattr(glyph, "numberOfContours", 0) == 0:
        return 0
    return getattr(glyph, "yMax", 0) or 0


def _source_glyphs_by_final_glyph(
    final_font: TTFont,
    source_font: TTFont,
) -> dict[str, str]:
    """Map final cmap glyphs back to source cmap glyphs by codepoint."""
    final_cmap = final_font.getBestCmap() or {}
    source_cmap = source_font.getBestCmap() or {}
    source_order = set(source_font.getGlyphOrder())
    mapping = {}
    for cp, final_glyph in final_cmap.items():
        source_glyph = source_cmap.get(cp)
        if source_glyph in source_order:
            mapping[final_glyph] = source_glyph
    return mapping


def _scale_vertical_body_metrics(
    font: TTFont,
    source_font: TTFont,
    scale: float,
    baseline_offset: int,
    glyph_names: set[str] | None = None,
) -> int:
    """Scale Japanese vertical body metrics after Noto outline scaling.

    font-baker scales Noto outlines and applies the baseline offset during the
    final merge, but leaves vmtx advances/top sidebearings on the original
    2048-UPM body. Recompute vmtx from the pre-merge Noto source origin so the
    vertical advance box follows the same baseline-based transform as outlines.
    """
    if "vmtx" not in font or "vmtx" not in source_font:
        return 0
    if "glyf" not in font or "glyf" not in source_font:
        return 0

    final_order = set(font.getGlyphOrder())
    source_order = set(source_font.getGlyphOrder())
    final_to_source = _source_glyphs_by_final_glyph(font, source_font)
    targets = glyph_names if glyph_names is not None else _vertical_body_glyphs(font)
    adjusted = 0

    for glyph_name in sorted(targets):
        if glyph_name not in final_order:
            continue
        if glyph_name not in font["vmtx"].metrics:
            continue

        source_glyph_name = glyph_name
        if source_glyph_name not in source_order:
            source_glyph_name = final_to_source.get(glyph_name)
        if source_glyph_name is None or source_glyph_name not in source_order:
            continue
        if source_glyph_name not in source_font["vmtx"].metrics:
            continue

        source_advance, source_tsb = source_font["vmtx"][source_glyph_name]
        source_origin_y = _glyph_y_max(source_font, source_glyph_name) + source_tsb
        final_origin_y = round(source_origin_y * scale + baseline_offset)
        final_advance = round(source_advance * scale)
        final_tsb = final_origin_y - _glyph_y_max(font, glyph_name)
        next_metric = (final_advance, final_tsb)

        if font["vmtx"][glyph_name] != next_metric:
            font["vmtx"][glyph_name] = next_metric
            adjusted += 1

    return adjusted


def _apply_vertical_tracking(
    font: TTFont,
    tracking: int,
    glyph_names: set[str] | None = None,
) -> int:
    """Add vertical advance to Japanese body glyphs without moving origins."""
    if tracking == 0:
        return 0
    if "vmtx" not in font:
        return 0

    glyph_order = set(font.getGlyphOrder())
    targets = glyph_names if glyph_names is not None else _vertical_body_glyphs(font)
    adjusted = 0
    for glyph_name in sorted(targets):
        if glyph_name not in glyph_order:
            continue
        if glyph_name not in font["vmtx"].metrics:
            continue
        advance_height, top_side_bearing = font["vmtx"][glyph_name]
        if advance_height == 0:
            continue
        font["vmtx"][glyph_name] = (
            advance_height + tracking,
            top_side_bearing,
        )
        adjusted += 1
    return adjusted


def _feature_adjustments_for_codepoints(
    font: TTFont,
    codepoint_entries: list | tuple | set | None,
    source_adjustments: dict[str, tuple[int, int]],
) -> dict[int, tuple[int, int]]:
    """Capture feature records by codepoint before merge-time glyph renames.

    font-baker can rename base glyphs when Inter and Noto both contain the
    same glyph name. Optional ss09 targets must therefore survive by Unicode
    scalar, then be retargeted to the final cmap glyph after merge.
    """
    if not source_adjustments:
        return {}
    codepoints = _codepoints_for_entries(codepoint_entries)
    if not codepoints:
        return {}
    cmap = font.getBestCmap() or {}
    return {
        cp: source_adjustments[glyph_name]
        for cp, glyph_name in cmap.items()
        if cp in codepoints and glyph_name in source_adjustments
    }


def _get_baseline_palt() -> dict[str, tuple[int, int]]:
    """Read Noto's baseline palt feature once and reuse it for every weight."""
    global _baseline_palt_cache
    if _baseline_palt_cache is None:
        source = TTFont(NOTO_VARIABLE)
        try:
            _baseline_palt_cache = dict(_read_palt(source))
        finally:
            source.close()
    return _baseline_palt_cache


def _get_baseline_vhal() -> dict[str, tuple[int, int]]:
    """Read Noto's baseline vhal feature once and reuse it for every weight."""
    global _baseline_vhal_cache
    if _baseline_vhal_cache is None:
        source = TTFont(NOTO_VARIABLE)
        try:
            _baseline_vhal_cache = dict(
                _read_single_pos_feature(
                    source,
                    "vhal",
                    "YPlacement",
                    "YAdvance",
                )
            )
        finally:
            source.close()
    return _baseline_vhal_cache


def _runtime_palt_residual_adjustment(
    adjustment: tuple[int, int],
) -> tuple[int, int]:
    """Return the residual palt delta after the default base fraction is baked."""
    base_placement, base_advance = _scale_position_adjustment(
        adjustment,
        RUNTIME_PALT_BASE_SCALE,
    )
    placement, advance = adjustment
    return (placement - base_placement, advance - base_advance)


def _runtime_palt_residuals_by_codepoint(
    adjustments: dict[int, tuple[int, int]],
) -> dict[int, tuple[int, int]]:
    """Convert full palt records to residual records for final ss09 install."""
    return {
        cp: _runtime_palt_residual_adjustment(adjustment)
        for cp, adjustment in adjustments.items()
    }


def _scale_feature_adjustments(
    adjustments: dict[int | str, tuple[int, int]],
    scale: float,
) -> dict[int | str, tuple[int, int]]:
    """Scale codepoint- or glyph-keyed OpenType placement/advance records."""
    return {
        key: _scale_position_adjustment(value, scale)
        for key, value in adjustments.items()
    }


def _retarget_feature_adjustments(
    font: TTFont,
    adjustments_by_codepoint: dict[int, tuple[int, int]],
) -> dict[str, tuple[int, int]]:
    """Map codepoint-keyed feature records onto the final font's glyph names.

    This intentionally only retargets glyphs still encoded in the final cmap:
    the ss09 yakumono policy is keyed by user-facing codepoints. Unencoded
    alternates that need to survive merge-time renames are handled by
    ``_retarget_named_adjustments`` as a separate named fallback.
    """
    if not adjustments_by_codepoint:
        return {}
    cmap = font.getBestCmap() or {}
    glyph_order = set(font.getGlyphOrder())
    return {
        glyph_name: value
        for cp, value in adjustments_by_codepoint.items()
        if (glyph_name := cmap.get(cp)) in glyph_order
    }


def _retarget_named_adjustments(
    font: TTFont,
    adjustments_by_glyph: dict[str, tuple[int, int]],
) -> dict[str, tuple[int, int]]:
    """Map glyph-name fallback records onto the final font when possible."""
    if not adjustments_by_glyph:
        return {}
    cmap = font.getBestCmap() or {}
    glyph_order = set(font.getGlyphOrder())
    retargeted = {}
    for glyph_name, value in adjustments_by_glyph.items():
        if glyph_name in glyph_order:
            retargeted[glyph_name] = value
            continue
        cp = _glyph_codepoint(glyph_name)
        if cp is not None and (target_glyph := cmap.get(cp)) in glyph_order:
            retargeted[target_glyph] = value
    return retargeted


def _install_final_ss09_features(
    font: TTFont,
    ss09_punctuation_by_codepoint: dict[int, tuple[int, int]],
    ss09_vertical_by_codepoint: dict[int, tuple[int, int]],
    ss09_vertical_by_glyph: dict[str, tuple[int, int]],
) -> None:
    """Install yakumono-only ss09 on the merged final font.

    font-baker may rename colliding base glyphs in the final font. Rebuild the
    codepoint-keyed optional punctuation behavior against the final cmap so
    characters such as U+FF40 (｀), which shares Noto's ``uni2035`` glyph before
    merge, keep their ss09 adjustment on the renamed final glyph. Horizontal
    palt is intentionally not reinstalled here. Production vertical
    adjustments come from Noto's baseline ``vhal`` and are retargeted by
    codepoint or surviving glyph name before building vertical ss09 alternates.

    The same retargeted horizontal and vertical adjustments are also installed
    as GPOS ``halt`` and ``vhal`` so Chromium's ``text-spacing-trim`` works in
    horizontal and vertical flows.
    """
    ss09_adjustments = _retarget_feature_adjustments(
        font,
        ss09_punctuation_by_codepoint,
    )
    ss09_vertical_adjustments = _retarget_feature_adjustments(
        font,
        ss09_vertical_by_codepoint,
    )
    ss09_vertical_adjustments.update(
        _retarget_named_adjustments(font, ss09_vertical_by_glyph)
    )

    _remove_prop_features(font)
    _install_ss09_punctuation_feature(
        font,
        ss09_adjustments,
        ss09_vertical_adjustments,
    )
    _install_halt_feature(font, ss09_adjustments)
    if ss09_vertical_adjustments:
        _install_vhal_feature(font, ss09_vertical_adjustments)


def _apply_tracking(
    font: TTFont,
    tracking: int,
    tracking_kana: int | None = None,
    tracking_ignore: list | tuple | set | None = None,
) -> None:
    """Widen every glyph's advance width and split the gap evenly L/R.

    Adding tracking to a glyph means growing its advance by ``t`` and
    nudging the LSB by ``t // 2`` so that the same outline sits centred
    in the new wider slot — half the new whitespace ends up on the left
    sidebearing, the other half on the right. This matches how design
    apps interpret tracking in Latin typography, applied per-glyph
    rather than as a global text-engine setting.

    Zero-width glyphs (combining marks, mark-positioning anchors) are
    skipped so they keep their placement-only role intact.

    When *tracking_kana* is set, hiragana / katakana / punctuation glyphs
    receive that value instead of *tracking*. The Gen Interface JP
    families use this to give kana and punctuation a slightly looser
    rhythm than Latin — kana need more breathing room at small sizes
    to remain legible against the denser Han ideographs.

    *tracking_ignore* accepts the same codepoint entry forms as font-baker's
    excludeCodepoints config (e.g. ``"U+2500-U+257F"`` or ``0x3030``).
    Matching cmap glyphs are skipped entirely, preserving no-gap rhythm for
    box drawing, block elements, leaders, and similar repeatable symbols.

    Kana / punctuation classification is also cmap-first and falls back to
    tolerant glyph-name parsing only for unencoded alternates. This catches
    Noto glyphs shared by kana/fullwidth codepoints and non-kana codepoints
    (for example U+3001 sharing a glyph with a non-kana codepoint) without walking cmap per
    glyph.
    """
    hmtx = font["hmtx"]
    ignore_glyphs = _glyphs_for_codepoints(font, tracking_ignore)
    reverse_cmap = _reverse_cmap(font)
    for glyph_name in font.getGlyphOrder():
        aw, lsb = hmtx[glyph_name]
        if aw == 0:
            continue
        if glyph_name in ignore_glyphs:
            continue
        t = tracking
        if tracking_kana is not None and _is_kana_or_punct(glyph_name, reverse_cmap):
            t = tracking_kana
        half = t // 2
        hmtx[glyph_name] = (aw + t, lsb + half)


# ---------------------------------------------------------------------------
# Per-glyph sidebearing tweaks
# ---------------------------------------------------------------------------

def _apply_glyph_spacing(font: TTFont, spacing: dict | None) -> int:
    """Adjust per-glyph left / right sidebearings.

    *spacing* maps a codepoint (``int``) or single-character string to a
    ``(lsb_delta, rsb_delta)`` pair in design units. Positive deltas add
    whitespace, negative deltas tighten. The two deltas are independent:

    - ``lsb_delta`` shifts the outline ``lsb_delta`` units to the right
      *inside* the slot and grows advance by the same amount, so the
      whitespace between the slot's left edge and the outline grows by
      ``lsb_delta`` while the right side stays untouched.
    - ``rsb_delta`` extends the slot on the right by ``rsb_delta`` units
      without moving the outline, so the whitespace between the outline
      and the slot's right edge grows by ``rsb_delta``.

    Combined effect: ``advance += lsb_delta + rsb_delta``,
    ``lsb += lsb_delta``. Outline coordinates are never touched, only
    the hmtx record is rewritten.

    Designed as a manual fallback for glyphs whose proportional palt
    plus uniform tracking still leave the sidebearings off — e.g. a
    bracket whose right side reads too tight against following kana.
    Apply sparingly and after ``_apply_tracking``, so the deltas layer
    on top of the canonical proportional metrics.

    Glyphs whose codepoint is absent from cmap and zero-advance glyphs
    (combining marks, mark anchors) are skipped silently. Returns the
    number of glyphs actually adjusted. This is intentionally cmap-based:
    ``glyphSpacing`` expresses user-facing character policy, so shared or
    renamed glyphs must be resolved from codepoints rather than inferred from
    glyph names.
    """
    if not spacing:
        return 0
    cmap = font.getBestCmap() or {}
    hmtx = font["hmtx"]
    adjusted = 0
    for key, deltas in spacing.items():
        if isinstance(key, str):
            if len(key) != 1:
                raise ValueError(
                    f"glyphSpacing key {key!r}: expected a single character "
                    f"or an integer codepoint"
                )
            cp = ord(key)
        else:
            cp = int(key)
        try:
            lsb_delta, rsb_delta = deltas
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"glyphSpacing for U+{cp:04X}: expected (lsb_delta, rsb_delta), "
                f"got {deltas!r}"
            ) from exc
        if lsb_delta == 0 and rsb_delta == 0:
            continue
        glyph_name = cmap.get(cp)
        if glyph_name is None:
            continue
        aw, lsb = hmtx[glyph_name]
        if aw == 0:
            continue
        hmtx[glyph_name] = (aw + lsb_delta + rsb_delta, lsb + lsb_delta)
        adjusted += 1
    return adjusted


@contextmanager
def _suppress_fonttools_coverage_warnings():
    """Suppress known coverage-order warnings around font-baker merge output.

    font-baker can reorder glyphs while carrying layout lookups through the
    merge. fontTools warns while writing that intermediate final font, then a
    normal TTFont load/save sorts the coverage tables by the final glyph IDs.
    """
    logger = logging.getLogger("fontTools.ttLib.tables.otTables")
    old_level = logger.level
    logger.setLevel(logging.ERROR)
    try:
        yield
    finally:
        logger.setLevel(old_level)


def _validate_font_integrity(font: TTFont, label: str = "<font>") -> None:
    """Raise if a final TTF has dangling glyph references or stale counts."""
    glyph_order = font.getGlyphOrder()
    glyphs = set(glyph_order)
    problems: list[str] = []

    if not glyph_order:
        problems.append("glyph order is empty")
    elif glyph_order[0] != ".notdef":
        problems.append(f".notdef must be GID 0, got {glyph_order[0]!r}")

    if "maxp" not in font:
        problems.append("missing maxp table")
    elif font["maxp"].numGlyphs != len(glyph_order):
        problems.append(
            f"maxp.numGlyphs={font['maxp'].numGlyphs} but glyph order has "
            f"{len(glyph_order)} glyphs"
        )

    if "cmap" in font:
        for table in font["cmap"].tables:
            for cp, glyph_name in table.cmap.items():
                if glyph_name not in glyphs:
                    problems.append(
                        f"cmap format {table.format} U+{cp:04X} -> "
                        f"{glyph_name!r} is not in glyph order"
                    )
    else:
        problems.append("missing cmap table")

    if "glyf" in font:
        glyf = font["glyf"]
        for glyph_name in glyph_order:
            if glyph_name not in glyf:
                problems.append(f"glyph order entry {glyph_name!r} is missing from glyf")
                continue
            glyph = glyf[glyph_name]
            if not glyph.isComposite():
                continue
            for component in glyph.components:
                if component.glyphName not in glyphs:
                    problems.append(
                        f"composite {glyph_name!r} references missing component "
                        f"{component.glyphName!r}"
                    )

    for table_tag in ("GSUB", "GPOS"):
        if table_tag not in font:
            continue
        try:
            font[table_tag].compile(font)
        except Exception as exc:  # pragma: no cover - message varies by fontTools
            problems.append(f"{table_tag} failed to compile: {exc}")

    if problems:
        details = "\n  - ".join(problems)
        raise ValueError(f"Font integrity validation failed for {label}:\n  - {details}")


def _validate_final_ttf(font_path: str) -> None:
    """Load and validate a generated final TTF from disk."""
    font = TTFont(font_path)
    try:
        with _suppress_fonttools_coverage_warnings():
            _validate_font_integrity(font, font_path)
    finally:
        font.close()


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

def _final_ttf_path(family: dict, weight_name: str) -> str:
    family_name = family["familyName"]
    file_name = f"{family['folderPrefix']}-{weight_name}"
    return os.path.join(DIST_TTF, family_name, f"{file_name}.ttf")


def _bake_noto_instance(
    weight_num: int, weight_name: str, noto_wght: int, *, inst_path: str,
) -> str:
    """Bake Noto Sans JP variable → static TTF (font-baker, base-only).

    The bake depends only on the weight, so both families share it.
    `metadataMode: inheritBase` keeps Noto's name/OS2 records intact so
    designer/OFL/version metadata survives into the inst TTF (no manual
    save/restore needed). Only `weight` is overridden to stamp the static
    instance — family/italic/width inherit from the Noto base. `output.upm`
    moves every Noto glyph, including unmapped vertical alternates, onto
    Inter's 2048 UPM grid before the in-house spacing passes run.
    """
    os.makedirs(os.path.dirname(inst_path), exist_ok=True)
    print(f"    [1/3] Baking Noto Sans JP {weight_name} (wght={noto_wght})...")
    merge_fonts({
        "baseFont": {
            "path": NOTO_VARIABLE,
            "scale": 1.0,
            "baselineOffset": 0,
            "axes": [{"tag": "wght", "currentValue": noto_wght}],
        },
        "output": {
            "weight": weight_num,
            "metadataMode": "inheritBase",
            "upm": TARGET_UPM,
        },
        "export": {
            "path": {
                "font": inst_path,
            },
        },
    })
    return inst_path


def _apply_adjusted_master(font, weight, opsz):
    """Keep pre-merge names and layout so font-baker resolves collisions as before."""
    from merge_fonts import _scale_gpos_lookup
    from .noto_master import MASTER
    from .variable import noto_positions

    normalized = noto_positions()
    limits = instancer.NormalizedAxisLimits({"wght": normalized[weight], "opsz": (opsz - 14) / 18})
    with TTFont(MASTER) as master:
        instancer.instantiateGvar(master, limits, optimize=False)
        # Save origins by final name, including alternates created after merging.
        vertical = {n: (height, _glyph_y_max(master, n) + tsb)
                    for n, (height, tsb) in master["vmtx"].metrics.items()}
        for name in master.getGlyphOrder():
            # Step 4 creates ss09 and default ignorables after merging.
            source = name.removesuffix(".orig")
            if source not in font["glyf"]:
                continue
            glyph = master["glyf"][name]
            if glyph.numberOfContours:
                glyph.coordinates.toInt()
                glyph.recalcBounds(master["glyf"])
            font["glyf"][source] = glyph
            font["hmtx"][source] = (master["hmtx"][name][0], getattr(glyph, "xMin", 0))
    for lookup in font["GPOS"].table.LookupList.Lookup:
        _scale_gpos_lookup(lookup, SCALE, _scale_design_unit(BASELINE_OFFSET))
    return vertical


def build_family(
    family: dict, weight_num: int, weight_name: str, inst_path: str, *,
    inter_path: str | None = None, prop_path: str,
    final_path: str | None = None, adjusted: bool = False,
) -> str:
    """Build one family at one weight from a baked Noto instance.

    Pipeline (after the shared Noto bake):

    2. **Proportionalise** the inst — read baseline palt from Noto Variable,
       bake those adjustments into hmtx except selected horizontal ss09
       yakumono, apply tracking, apply per-glyph sidebearing tweaks from
       ``family["glyphSpacing"]``, strip extreme bbox glyphs, and apply
       vertical tracking.
    3. **Merge** the proportional Noto with the matching Inter master via
       font-baker. ``subFont.excludeCodepoints`` keeps CJK-conventional
       symbols (※, ◯, ①, Ⓐ, …) on the Noto outline, and font-baker's
       glyph-name collision detection rescues cases like Inter's U+0298
       sharing the ``uni25CE`` glyph name with Noto's ◎. Output identity
       is rewritten to "Gen Interface JP", Inter's vertical metrics drive
       the merged hhea (``metricsSource: "sub"``), and our manufacturer /
       URL plus the project version get stamped into the final name/head
       metadata.
    4. **Patch** the merged TTF in memory: re-sort layout coverage by the
       final glyph IDs, rescale Japanese vmtx, install ss09 / halt / vhal,
       and add zero-width default-ignorable glyphs for ZWNJ/ZWJ and VS1-16
       so literal composers do not show tofu after emoji-capable symbols.
       The font is saved once after all patches.
    5. **Validate** the saved TTF's glyph order, cmap targets, composite
       components, and layout table compilation.
    """
    inter_path = inter_path or _inter_source_path(
        family, weight_num, weight_name, os.path.dirname(prop_path)
    )
    if not os.path.isfile(inter_path):
        raise FileNotFoundError(f"Inter font not found: {inter_path}")

    # ── Step 2: Convert to proportional + apply tracking ──
    font = TTFont(inst_path)
    _assert_target_upm(font, inst_path)
    font_upm = font["head"].unitsPerEm

    tracking = _scale_design_unit(family["tracking"], font_upm)
    tracking_kana = _scale_design_unit(family["trackingKana"], font_upm)
    vertical_tracking = _scale_design_unit(family["verticalTracking"], font_upm)
    ss09_punctuation_chars = family["runtimePalt"]
    print(
        f"    [2/3] Proportional (palt) + tracking +{family['tracking']} "
        f"(kana/punct +{family['trackingKana']}, "
        f"vertical JP +{family['verticalTracking']}) at {SOURCE_UPM} UPM..."
    )

    # Split U+30FB from U+2027 before metrics work. Noto maps both to
    # ``uni2027``, but U+30FB is one of the yakumono glyphs that should
    # keep an ss09 alternate while U+2027 stays on its own palt data.
    split_source = _split_cmap_codepoint_glyph(font, 0x30FB, "uni30FB")
    ss09_punctuation_glyphs = _glyphs_for_codepoints(font, ss09_punctuation_chars)

    # Use Noto's baseline palt for every weight. Thin through SemiBold carry
    # identical vendor palt values, while Bold / ExtraBold switch to a heavier
    # FeatureVariation set that looks too tight for this UI family.
    palt_data = _scale_design_adjustments(_get_baseline_palt(), font_upm)
    if split_source in palt_data:
        palt_data["uni30FB"] = palt_data[split_source]
    ss09_punctuation_by_codepoint = _runtime_palt_residuals_by_codepoint(
        _feature_adjustments_for_codepoints(
            font,
            ss09_punctuation_chars,
            palt_data,
        )
    )
    vhal_data = _scale_design_adjustments(_get_baseline_vhal(), font_upm)
    # U+30FB was split from Noto's shared uni2027 glyph above; preserve the
    # source glyph's vertical half-width adjustment on the new uni30FB glyph.
    if split_source in vhal_data:
        vhal_data["uni30FB"] = vhal_data[split_source]
    source_cmap = font.getBestCmap() or {}
    ss09_vertical_by_codepoint = {
        cp: vhal_data[glyph_name]
        for cp, glyph_name in source_cmap.items()
        if glyph_name in vhal_data
    }
    mapped_vhal_glyphs = set(source_cmap.values())
    ss09_vertical_by_glyph = {
        glyph_name: value
        for glyph_name, value in vhal_data.items()
        if glyph_name not in mapped_vhal_glyphs
    }

    if adjusted:
        from .variable_direct import WORK
        # The direct build has already applied spacing and tracking.
        font.close()
        layout = WORK / weight_name / (family["interPrefix"] + "-Noto.ttf")
        font = TTFont(layout)
        vertical = _apply_adjusted_master(font, weight_num, family["interOpsz"])
    else:
        # Bake Noto palt entries at full strength except ss09 yakumono, which
        # receive a reduced baked base. Their residual is captured above and later
        # exposed as final ss09 alternates. Glyphs without palt keep original hmtx.
        make_proportional(
            font,
            palt_override=palt_data,
            reduced_palt=ss09_punctuation_glyphs,
            reduced_palt_scale=RUNTIME_PALT_BASE_SCALE,
        )
        _apply_tracking(font, tracking, tracking_kana, family["trackingIgnore"])
        spacing_adjusted = _apply_glyph_spacing(
            font,
            _scale_glyph_spacing(family["glyphSpacing"], font_upm),
        )
        if spacing_adjusted:
            print(f"          Per-glyph spacing: {spacing_adjusted} glyph(s) adjusted")
        _strip_extreme_glyphs(font)
        vertical_tracking_adjusted = _apply_vertical_tracking(font, vertical_tracking)
        if vertical_tracking_adjusted:
            print(f"          Vertical tracking: {vertical_tracking_adjusted} glyph(s) adjusted")
        # Saving recalculates glyph bounds in place, so the in-memory font stays
        # equivalent to the file and doubles as the vmtx source after the merge.
    font.save(prop_path)

    # ── Step 3: Merge Inter + proportional Noto ──
    final_path = final_path or _final_ttf_path(family, weight_name)
    print(f"    [3/3] Merging {family['interPrefix']} + proportional Noto...")
    baseline_offset = _scale_design_unit(BASELINE_OFFSET, TARGET_UPM)
    merge_config = {
        "subFont": {
            "path": inter_path,
            "scale": 1.0,
            "baselineOffset": 0,
            "axes": [],
            "excludeCodepoints": SUB_EXCLUDE_CODEPOINTS,
        },
        "baseFont": {
            "path": prop_path,
            "scale": 1.0 if adjusted else SCALE,
            "baselineOffset": 0 if adjusted else baseline_offset,
            "axes": [],
        },
        "output": _final_output_metadata(
            family["familyName"],
            weight_num,
            _project_version(),
        ),
        "export": {
            "path": {
                "font": final_path,
            },
        },
    }

    # ── Step 4: Patch the merged font in memory, then save once ──
    with _suppress_fonttools_coverage_warnings():
        merge_fonts(merge_config)
        final_font = TTFont(final_path)
        try:
            _assert_target_upm(final_font, final_path)
            # font-baker can carry layout coverage in pre-merge glyph order;
            # re-sort it by the final glyph IDs before editing layout tables.
            reorderGlyphs(final_font, final_font.getGlyphOrder())
            # Vertical-body coverage includes Inter glyphs outside the
            # Japanese master. Keep their pre-merge vertical metrics.
            if adjusted:
                remaining = _vertical_body_glyphs(final_font) - vertical.keys()
                with TTFont(layout) as source:
                    _scale_vertical_body_metrics(final_font, source, SCALE, baseline_offset, remaining)
            else:
                _scale_vertical_body_metrics(final_font, font, SCALE, baseline_offset)
            _install_final_ss09_features(
                final_font,
                _scale_feature_adjustments(ss09_punctuation_by_codepoint, SCALE),
                _scale_feature_adjustments(ss09_vertical_by_codepoint, SCALE),
                _scale_feature_adjustments(ss09_vertical_by_glyph, SCALE),
            )
            default_ignorables_added = _add_default_ignorable_glyphs(final_font)
            if default_ignorables_added:
                print(
                    "          Default-ignorable glyphs: "
                    f"{default_ignorables_added} glyph(s) added"
                )
            if adjusted:
                for name, (height, top) in vertical.items():
                    final_font["vmtx"][name] = (height, top - _glyph_y_max(final_font, name))
            final_font.save(final_path)
        finally:
            final_font.close()
            font.close()

    # ── Step 5: Validate what actually landed on disk ──
    _validate_final_ttf(final_path)
    return final_path


def build_weight(
    family_keys: tuple[str, ...],
    weight_num: int,
    weight_name: str,
    noto_wght: int,
) -> list[str]:
    """Export adjusted Japanese outlines and merge the official static Inter."""
    from .variable_direct import WORK
    from .noto_master import MASTER

    work = MASTER.parent / "static"
    work.mkdir(parents=True, exist_ok=True)
    return [
        build_family(FAMILIES[family_key], weight_num, weight_name,
                     str(WORK / weight_name / "Noto.ttf"), adjusted=True,
                     prop_path=str(work / f"{family_key}-{weight_name}.ttf"))
        for family_key in family_keys
    ]


# ---------------------------------------------------------------------------
# CLI entrypoint
# ---------------------------------------------------------------------------

# (family keys, usWeightClass, weight name, Noto wght axis value)
BuildTask = tuple[tuple[str, ...], int, str, int]


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m font.build",
        description="Build Gen Interface JP TTFs.",
    )
    parser.add_argument(
        "selection",
        nargs="*",
        help=(
            "Optional family key followed by weight filters. Examples: "
            "normal Regular Bold, all 400 700"
        ),
    )
    parser.add_argument(
        "-j",
        "--jobs",
        type=int,
        default=int(os.environ.get("FONT_BUILD_JOBS", "1")),
        help=(
            "Number of parallel weight jobs. Each job bakes Noto once and "
            "builds every selected family; use 8 for the full matrix."
        ),
    )
    args = parser.parse_args(argv)
    if args.jobs < 1:
        parser.error("--jobs must be 1 or greater")
    return args


def _select_build_matrix(selection: list[str]) -> tuple[list[str], list[tuple[int, str, int]]]:
    families_to_build = list(FAMILIES.keys())
    weights_to_build = WEIGHTS

    args = list(selection)
    if args:
        first = args[0].lower()
        if first in FAMILIES or first == "all":
            if first != "all":
                families_to_build = [first]
            args = args[1:]

        if args:
            requested = {s.strip() for s in args}
            weights_to_build = [
                (n, name, nw) for n, name, nw in WEIGHTS
                if name in requested or str(n) in requested
            ]
            if not weights_to_build:
                raise ValueError(
                    f"No matching weights. Available: {[n for _, n, _ in WEIGHTS]}"
                )

    return families_to_build, weights_to_build


def _task_label(task: BuildTask) -> str:
    family_keys, weight_num, weight_name, _noto_wght = task
    return f"{weight_name} ({weight_num}) [{', '.join(family_keys)}]"


def _task_outputs(task: BuildTask) -> list[str]:
    family_keys, _weight_num, weight_name, _noto_wght = task
    return [_final_ttf_path(FAMILIES[key], weight_name) for key in family_keys]


def _parallel_task_command(task: BuildTask) -> list[str]:
    family_keys, _weight_num, weight_name, _noto_wght = task
    selection = family_keys[0] if len(family_keys) == 1 else "all"
    return [
        sys.executable,
        "-m",
        "font.build",
        "--jobs",
        "1",
        selection,
        weight_name,
    ]


def _check_masters():
    from . import noto_master, variable, variable_direct

    inputs = [Path(__file__), Path(noto_master.__file__), Path(variable.__file__), Path(variable_direct.__file__),
              Path(NOTO_VARIABLE), Path(INTER_VARIABLE), *Path(INTER_DIR).glob("*.ttf")]
    newest = max(p.stat().st_mtime_ns for p in inputs)
    direct = [variable_direct.DIRECT / variable_direct.VF.name]
    for family, _, name, path in variable_direct.direct_grid():
        work = variable_direct.WORK / name
        direct.extend([path, work / "Noto.ttf", work / (family["interPrefix"] + "-Noto.ttf")])
    for path in direct:
        if not path.is_file() or path.stat().st_mtime_ns < newest:
            raise SystemExit(f"Missing or stale direct input: {path}. Run `make masters` first.")
    master = noto_master.MASTER
    if not master.is_file() or master.stat().st_mtime_ns < max(p.stat().st_mtime_ns for p in direct):
        raise SystemExit(f"Missing or stale Japanese master: {master}. Run `make masters` first.")


def main():
    """Export static faces after make masters (direct grid and adjusted Noto).

    Usage::

        python -m font.build                       # everything
        python -m font.build --jobs 4              # everything in parallel
        python -m font.build normal                # all weights of one family
        python -m font.build normal Regular Bold   # a slice
        python -m font.build all 400 700           # by weight, both families

    Argument parsing is positional and lenient: the first arg can be a
    family key (``normal`` / ``display`` / ``all``) or a weight; remaining
    args are always treated as weight filters. Weight filters match
    either by name (``Regular``) or by usWeightClass (``400``).
    """
    os.makedirs(DIST_TTF, exist_ok=True)
    cli_args = _parse_args(sys.argv[1:])
    try:
        families_to_build, weights_to_build = _select_build_matrix(cli_args.selection)
    except ValueError as exc:
        print(exc)
        sys.exit(1)

    _check_masters()
    tasks: list[BuildTask] = [
        (tuple(families_to_build), weight_num, weight_name, noto_wght)
        for weight_num, weight_name, noto_wght in weights_to_build
    ]

    if cli_args.jobs == 1 or len(tasks) == 1:
        for index, task in enumerate(tasks, 1):
            print(f"\n[{index}/{len(tasks)}] {_task_label(task)}...")
            for path in build_weight(*task):
                print(f"  -> {path}")
    else:
        jobs = min(cli_args.jobs, len(tasks))
        print(f"\nRunning {len(tasks)} weight job(s) with {jobs} worker(s).", flush=True)
        run_parallel(
            [_parallel_task_command(task) for task in tasks],
            jobs,
            [_task_label(task) for task in tasks],
        )

    outputs = [path for task in tasks for path in _task_outputs(task)]
    print(f"\nAll done. {len(outputs)} TTF(s) in {DIST_TTF}")


if __name__ == "__main__":
    main()
