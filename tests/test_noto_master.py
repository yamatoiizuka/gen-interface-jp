"""Variable Display translates the rounded Normal endpoint."""
from copy import deepcopy

import pytest
from fontTools.varLib.instancer import instantiateVariableFont

from font.build import _write_noto_geometry


@pytest.mark.parametrize("weight", [100, 900])
def test_integer_translation(noto_subset, weight):
    instance = instantiateVariableFont(noto_subset, {"wght": weight})
    final = deepcopy(instance)
    normal = dict.fromkeys(final.getGlyphOrder(), 30)
    display = dict.fromkeys(normal, 0)
    _write_noto_geometry(final, noto_subset, instance, set(), display, normal)
    name = instance.getBestCmap()[ord("漢")]
    assert list(final["glyf"][name].coordinates) == [
        (round(0.925 * (2.048 * x + 30)) - 28, round(1.8944 * y + 51))
        for x, y in instance["glyf"][name].coordinates
    ]
