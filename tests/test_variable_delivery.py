from copy import deepcopy

from fontTools.ttLib.tables.TupleVariation import TupleVariation

from font.variable_delivery import optimize, shift_origin, simplify, tiny_cross_term


def test_strict_keeps_peaks_and_both_axes():
    terms = [TupleVariation({"wght": (0, i / 7, 1)}, [(i, 0)] + [(0, 0)] * 4)
             for i in range(1, 8)]
    terms += [TupleVariation({**t.axes, "opsz": (0, 1, 1)}, t.coordinates[:])
              for t in terms]
    source = deepcopy(terms)
    optimize(terms, [(0, 0)] * 5, [0], "strict")
    for v in terms:
        v.calcInferredDeltas([(0, 0)] * 5, [0])
    assert terms == source
    simplify(terms, 1.75)
    assert len(terms) == 2
    assert [v.axes["wght"] for v in terms] == [(0, 1, 1)] * 2
    assert "opsz" in terms[1].axes


def test_peak_selection_respects_phantom_points():
    terms = [TupleVariation({"wght": (0, i / 7, 1)}, [(i, 0)] + [(0, 0)] * 4)
             for i in range(1, 8)]
    terms[3].coordinates[-3] = (20, 0)
    simplify(terms, 1.75)
    assert any(t.axes["wght"][1] == 4 / 7 for t in terms)
    assert terms[-1].axes["wght"] == (5 / 7, 1, 1)


def test_optical_translation_preserves_advance_and_component_positions():
    v = TupleVariation({"opsz": (0, 1, 1)}, [(-28, 0)] * 2 +
                       [(0, 0), (-57, 0), (0, 0), (0, 17)])
    before = deepcopy(v)
    shift_origin(v, component=True)
    assert v == before
    shift_origin(v, component=False)
    assert v.coordinates == [(0, 0), (0, 0), (28, 0), (-29, 0), (0, 0), (0, 17)]


def test_tiny_cross_terms_must_leave_metrics_alone():
    v = TupleVariation({"opsz": (0, 1, 1), "wght": (0, .5, 1)},
                       [(1, 0), None] + [(0, 0)] * 4)
    assert tiny_cross_term(v)
    v.coordinates[-3] = (1, 0)
    assert not tiny_cross_term(v)
