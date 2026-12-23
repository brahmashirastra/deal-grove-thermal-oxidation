"""The reference data shipped in the package (data/reference/) are byte-identical copies of the test data, and the
SUPREM-IV file holds every case the comparison figures and the live page read."""
from importlib import resources
from pathlib import Path

import pytest

from oxidation_kinetics import reference

TESTS = Path(__file__).parent / "data"


@pytest.mark.parametrize("name", ["dg1965_figs.csv", "massoud1987_fig5_eyeread.yaml"])
def test_copies_identical(name):
    shipped = resources.files("oxidation_kinetics").joinpath("data/reference", name).read_bytes()
    assert shipped == (TESTS / name).read_bytes()


def test_points_load():
    dg = reference.dg1965_points()
    assert sum(len(v) for d in dg.values() for v in d.values()) == 103
    m = reference.massoud1987_points()
    assert sorted(m["points"]) == [800, 900, 1000] and m["uncertainty_A"] == 5


@pytest.mark.parametrize("case", reference.SUPREM_CASES)
def test_suprem_cases(case):
    curves = reference.suprem4gs_curves(case)
    assert curves
    for t, x in curves.values():
        assert t == sorted(t) and all(b >= a for a, b in zip(x, x[1:]))   # oxide never shrinks with time


def test_suprem_reproduces_v001_runs():
    """The (100) grid holds the 2026-12-18 SUPREM-IV values (validation/suprem4gs/oxidation_comparison.csv)."""
    import csv
    import re

    root = Path(__file__).resolve().parents[1]
    rows = list(csv.DictReader((root / "validation" / "suprem4gs" / "oxidation_comparison.csv").open()))
    n = 0
    for r in rows:
        m = re.match(r"(dry|wet) (\d+) C (\d+) min", r["case"])
        if not m:
            continue
        t, x = reference.suprem4gs_curves(f"grid100_{m[1]}")[int(m[2])]
        printed = r["suprem"]                       # compared to its last printed decimal
        decimals = len(printed.split(".")[1]) if "." in printed else 0
        assert abs(x[t.index(float(m[3]))] - float(printed)) <= 0.5 * 10 ** -decimals
        n += 1
    assert n == 60      # every SUPREM-IV value of the 2026-12-18 table


def test_unknown_case_refused():
    with pytest.raises(ValueError):
        reference.suprem4gs_curves("grid111_dry")
