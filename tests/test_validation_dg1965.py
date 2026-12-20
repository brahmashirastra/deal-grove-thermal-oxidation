"""OX-V1: shipped sets against the measured points of Deal-Grove 1965 Figs. 1 (wet) and 2 (dry), (111).

CONSISTENCY ONLY, not validation: the sets are of unknown or probable Deal-Grove origin.
Points: tests/data/dg1965_figs.csv (103 markers; two readers agree to 0.54 % rms in x, 0.52 % in t).
Band and exclusions were fixed before any residual was computed (tcad-plan research/1210/oxv1-protocol.md):
per point sqrt(reading^2 + (25 A or 40 A)^2); points under 300 A excluded; "inside" = at least 90 % of points.

Result: NO case is inside the band, including Deal-Grove's own table constants. Repeat points in the figures differ
by 7-8 % (median), several times the band, which was left as fixed. So these tests are NOT a pass criterion: they pin
the measured deviations so that a change to a set or the solver shows up.
"""
import csv
from pathlib import Path

import numpy as np
import pytest

from oxidation_kinetics.kinetics import dg_thickness_analytic, rate_constants

READING = np.hypot(0.0054, 0.0052)          # x rms, plus t rms at the worst case n = 1
X_INIT = {"dry": 0.023, "wet": 0.0}          # um; dealgrove1965 p.6
FIG = {"wet": 1, "dry": 2}
# dealgrove1965 Tables I and II: A um, B um^2/h, tau h
TABLE = {"wet": {920: (0.50, 0.203, 0), 1000: (0.226, 0.287, 0), 1100: (0.11, 0.510, 0), 1200: (0.05, 0.720, 0)},
         "dry": {800: (0.370, 0.0011, 9.0), 920: (0.235, 0.0049, 1.40), 1000: (0.165, 0.0117, 0.37),
                 1100: (0.090, 0.027, 0.076), 1200: (0.040, 0.045, 0.027)}}
SETS = [("dry", "dg_table"), ("dry", "icf"), ("dry", "pdg2000"),
        ("wet", "dg_table"), ("wet", "icf"), ("wet", "pdg2000_h2o"), ("wet", "pdg2000_wet_o2")]

POINTS = list(csv.DictReader((Path(__file__).parent / "data" / "dg1965_figs.csv").open()))


def temperatures(env, name):
    if name == "dg_table":
        return sorted(TABLE[env])                       # no A, B printed at 700 C
    return sorted({int(float(p["T_C"])) for p in POINTS if int(p["fig"]) == FIG[env]})


def deviations(env, name, temp):
    """(model/measured - 1, band) for every point of one set at one temperature."""
    pts = np.array([(float(p["t_h"]), float(p["x_um"])) for p in POINTS
                    if int(p["fig"]) == FIG[env] and int(float(p["T_C"])) == temp])
    t_h, x = pts[pts[:, 1] >= 0.030].T
    if name == "dg_table":
        a, b, tau = TABLE[env][temp]
        model = 0.5 * a * (np.sqrt(1 + 4 * b * (t_h + tau) / a**2) - 1)
    else:
        # the bubbler gas is 640 Torr H2O; the steam sets are scaled to it (DG's own linear scaling)
        p_atm = 640 / 760 if env == "wet" and name != "pdg2000_wet_o2" else 1.0
        B, _, A = rate_constants(temp, env, "111", p_atm, name)
        model = dg_thickness_analytic(60 * t_h, B, A, X_INIT[env])
    band = np.hypot(READING, np.where(x > 0.20, 0.0040, 0.0025) / x)
    return model / x - 1, band


CASES = [(e, n, T) for e, n in SETS for T in temperatures(e, n) if len(deviations(e, n, T)[0])]
EXPECTED = {(r["env"], r["set"], int(r["T_C"])): r
            for r in csv.DictReader((Path(__file__).parent / "data" / "dg1965_expected.csv").open())}


def test_every_case_is_recorded():
    assert set(CASES) == set(EXPECTED) and len(POINTS) == 103


@pytest.mark.parametrize("env,name,temp", CASES)
def test_deviation_unchanged(env, name, temp):
    dev, band = deviations(env, name, temp)
    ref = EXPECTED[env, name, temp]
    assert (len(dev), int((np.abs(dev) <= band).sum())) == (int(ref["points"]), int(ref["inside"]))
    assert 100 * np.median(dev) == pytest.approx(float(ref["median_dev_pct"]), abs=0.02)
    assert 100 * dev[np.argmax(np.abs(dev))] == pytest.approx(float(ref["largest_dev_pct"]), abs=0.02)
