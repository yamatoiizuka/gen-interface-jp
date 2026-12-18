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


def test_selected_grid_keeps_the_em_relative_budget():
    from font.variable_delivery import DEFAULT, tolerances

    assert DEFAULT == "2048-A-exact"
    assert tolerances(DEFAULT) == (3.584, 5.12)
    assert tolerances("2048-B") == tolerances("1000") == (1.75, 2.5)
    assert tolerances("strict") == (0, 0)


def test_default_build_only_encodes_selected_grid(monkeypatch, tmp_path):
    from font import variable_delivery as delivery
    from concurrent.futures import ThreadPoolExecutor

    calls = []
    def profile(grid, compare_latin=False):
        calls.append((grid, compare_latin))
        return [tmp_path / grid / delivery.VF.name]

    encoded = []
    monkeypatch.setattr(delivery, "build_profile", profile)
    monkeypatch.setattr(delivery, "encode", encoded.append)
    monkeypatch.setattr(delivery, "ProcessPoolExecutor", ThreadPoolExecutor)
    delivery.build()
    assert calls == [("2048-A-exact", False)]
    assert encoded == [tmp_path / "2048-A-exact" / delivery.VF.name]
    calls.clear()
    delivery.build(compare=True)
    assert calls == [("2048-A-exact", False), ("2048-A", False), ("2048-B", False), ("1000", True)]


def test_exact_advance_keeps_one_unit_width_peaks_but_allows_translation():
    from font.variable_delivery import DEFAULT, tolerances

    assert tolerances("2048-A") == tolerances(DEFAULT)
    for cross in (False, True):
        for left, right in [(0, 1), (1, 0), (1, 1)]:
            terms = []
            for i in range(1, 8):
                axes = {"wght": (0, i / 8, 1)}
                if cross:
                    axes["opsz"] = (0, 1, 1)
                coords = [(0, 0)] * 5
                if i == 4:
                    coords[-4:-2] = [(left, 0), (right, 0)]
                terms.append(TupleVariation(axes, coords))
            original = deepcopy(terms)
            simplify(original, tolerances(DEFAULT)[0])
            assert len(original) == 1
            simplify(terms, tolerances(DEFAULT)[0], exact_advance=True)
            expected = [3, 4, 5, 7] if left != right else [7]
            assert [v.axes["wght"][1] * 8 for v in terms] == expected
