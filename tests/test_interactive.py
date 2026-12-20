"""The notebook plot functions (src/oxidation_kinetics/interactive.py, D-19): each returns a matplotlib Figure, its
numbers come from the package, and a refused combination comes back as a readable figure, not a traceback."""
import csv
import importlib.util
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from oxidation_kinetics import interactive as ix
from oxidation_kinetics import paperstyle

pytest.importorskip("matplotlib")
from matplotlib.figure import Figure  # noqa: E402

from oxidation_kinetics.thin import simulate_isothermal  # noqa: E402

DEFAULTS = {name: {} for name in ix.FUNCTIONS}
DEFAULTS["cpk_vs_sigma"] = {"n": 2000}


@pytest.mark.parametrize("name", ix.FUNCTIONS)
def test_returns_figure(name):
    fig = getattr(ix, name)(**DEFAULTS[name])
    assert isinstance(fig, Figure) and fig.axes
    assert not hasattr(fig, "refusal"), getattr(fig, "refusal", "")


def test_growth_curve_numbers_are_the_package_numbers():
    fig = ix.growth_curve(temp_c=900.0, ambient="dry", minutes=100.0, thin_set="massoud_1985")
    y = fig.axes[0].lines[0].get_ydata()
    _, x = simulate_isothermal(100.0, 900.0, "dry", thin_set="massoud_1985", n_pts=200)
    assert np.allclose(y, x * 1e3, rtol=0, atol=1e-12)


def test_recipe_profile_default_is_the_example_recipe():
    fig = ix.recipe_profile()
    assert round(fig.result["final_um"], 4) == 0.7406                 # regression, spec O2


def test_cpk_figure_carries_both_scenarios():
    fig = ix.cpk_vs_sigma(n=2000)
    assert fig.capability["A"]["scenario"] == "A_whole_recipe"
    assert fig.capability["B"]["scenario"] == "B_isothermal_soak"


@pytest.mark.parametrize("call", [
    lambda: ix.growth_curve(temp_c=1100.0, ambient="dry", thin_set="massoud_1985"),   # outside 800-1000 C
    lambda: ix.thin_regime(temp_c=1100.0, thin_set="massoud_1985"),
    lambda: ix.thin_regime(thin_set="none"),
    lambda: ix.recipe_profile(soak_temp_c=1100.0, thin_set="massoud_1985"),           # dry ramp beyond 1000 C
    lambda: ix.compare_sets(ambient="steam"),
])
def test_refusals_become_figures(call):
    fig = call()
    assert isinstance(fig, Figure) and "Refused" in fig.axes[0].texts[0].get_text()
    assert fig.refusal


def test_compare_sets_lists_refused_sets():
    fig = ix.compare_sets(temp_c=1100.0, ambient="dry")
    assert any(r.startswith("thin massoud_1985") for r in fig.refused)
    assert any(paperstyle.setname("icf_massoud") in line.get_label() for line in fig.axes[0].lines)


def test_wet_extrapolation_is_flagged():
    fig = ix.recipe_profile(soak_temp_c=850.0)
    assert any("C-04" in t.get_text() for t in fig.axes[1].texts)


def test_style_is_the_shared_paper_style():
    # the notebook figures use paperstyle without LaTeX, with the same palette as scripts/make_figures.py
    import matplotlib
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "scripts"))
    import make_figures
    ix.growth_curve()
    assert not matplotlib.rcParams["text.usetex"] and matplotlib.rcParams["mathtext.fontset"] == "cm"
    assert ix.PALETTE == paperstyle.PALETTE and make_figures.SET_COLOR["icf"] == ix.SET_COLOR["icf"]
    assert not hasattr(make_figures, "STYLE")


def test_import_does_not_load_matplotlib():
    code = "import sys, oxidation_kinetics.interactive; print('matplotlib' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


# ---------------------------------------------------------------------------------------------------------------
# Every control of every panel on the live page (scripts/make_site.py): defaults, every select option, slider extremes.
# ---------------------------------------------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("make_site", ROOT / "scripts" / "make_site.py")
make_site = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(make_site)
PANELS = [p for g in make_site.GROUPS for p in g["panels"]]


def panel_cases(panel):
    """(label, kwargs): the starting values, then each control moved alone to every option or both slider ends.
    A select whose options depend on another control is run for every (master value, option) pair."""
    base = {c["name"]: c["value"] for c in panel["controls"]}
    yield "defaults", dict(base)
    for c in panel["controls"]:
        if "options_by" in c:
            master = c["options_by"]["control"]
            for mv, options in c["options_by"]["map"].items():
                for o in options:
                    if (mv, o) != (base[master], base[c["name"]]):
                        yield f"{master}={mv}, {c['name']}={o}", {**base, master: mv, c["name"]: o}
        elif c["kind"] == "select":
            for o in c["options"]:
                if o != c["value"]:
                    yield f"{c['name']}={o}", {**base, c["name"]: o}
        else:
            for v in (c["min"], c["max"]):
                if v != c["value"]:
                    yield f"{c['name']}={v:g}", {**base, c["name"]: v}


def check_readout(fig):
    assert isinstance(fig.readout, list) and len(fig.readout) <= 4
    assert all(isinstance(r, tuple) and len(r) == 2 and all(isinstance(x, str) and x for x in r) for r in fig.readout)


def test_every_page_function_is_listed_and_every_listed_function_has_a_panel():
    assert {p["fn"] for p in PANELS} == set(ix.FUNCTIONS)


@pytest.mark.parametrize("panel", PANELS, ids=[p["id"] for p in PANELS])
def test_panel_controls_at_defaults_options_and_extremes(panel):
    for label, kwargs in panel_cases(panel):
        fig = getattr(ix, panel["fn"])(**kwargs)
        assert isinstance(fig, Figure) and fig.axes, label
        check_readout(fig)
        if hasattr(fig, "refusal"):
            assert fig.readout == [] and "Refused" in fig.axes[0].texts[0].get_text(), label


@pytest.mark.parametrize("name", ix.FUNCTIONS)
def test_defaults_carry_readout_chips(name):
    fig = getattr(ix, name)(**DEFAULTS[name])
    check_readout(fig)
    assert fig.readout, "every function has a key number at its defaults"


# ---------------------------------------------------------------------------------------------------------------
# measured_comparison and oed_enhancement
# ---------------------------------------------------------------------------------------------------------------
def test_measured_datasets_match_the_shipped_data():
    ds = ix.measured_datasets()
    assert list(ds) == list(ix.MEASURED)
    assert ds[ix.MEASURED[0]] == [700, 800, 920, 1000, 1100, 1200] and ds[ix.MEASURED[1]] == [920, 1000, 1100, 1200]
    assert ds[ix.MEASURED[2]] == [800, 900, 1000]
    assert ds[ix.MEASURED[3]] == ds[ix.MEASURED[4]] == [800, 900, 1000, 1100, 1200]


def test_dg1965_largest_deviation_is_the_pinned_one():
    # tests/data/dg1965_expected.csv (pinned by test_validation_dg1965.py): largest deviation of set icf, dry, 1000 C
    rows = {(r["env"], r["set"], int(r["T_C"])): r for r in
            csv.DictReader((Path(__file__).parent / "data" / "dg1965_expected.csv").open())}
    for env, label in (("dry", ix.MEASURED[0]), ("wet", ix.MEASURED[1])):
        for temp in (1000, 1100):
            fig = ix.measured_comparison(dataset=label, temp_c=temp)
            pinned = abs(float(rows[env, "icf", temp]["largest_dev_pct"]))
            shown = float(dict(fig.readout)["This package, largest |dev|"].split()[0])
            assert shown == pytest.approx(pinned, abs=0.06)


def test_dg1965_plots_the_printed_points_and_the_suprem_curve():
    from oxidation_kinetics import reference as ref
    fig = ix.measured_comparison(dataset=ix.MEASURED[0], temp_c=920)
    pts = np.array(ref.dg1965_points()["dry"][920])
    ts, xs = ref.suprem4gs_curves("dg1965_dry")[920]
    by_label = {line.get_label(): line for line in fig.axes[0].lines}
    assert np.allclose(by_label["Deal and Grove 1965"].get_ydata(), pts[:, 1] * 1e3)
    assert np.allclose(by_label[ref.SUPREM_LABEL].get_ydata(), np.array(xs) * 1e3)
    assert fig.axes[0].get_xscale() == fig.axes[0].get_yscale() == "log"


def test_massoud_comparison_uses_the_thin_sets_from_12p5_angstrom():
    from oxidation_kinetics import reference as ref
    fig = ix.measured_comparison(dataset=ix.MEASURED[2], temp_c=900)
    pts = np.array(ref.massoud1987_points()["points"][900], dtype=float)
    lines = {line.get_label(): line for line in fig.axes[0].lines}
    t, x = simulate_isothermal(pts[-1, 0] * 1.04, 900.0, "dry", x_init_um=12.5e-4, thin_set="massoud_1985", n_pts=1000)
    assert np.allclose(lines[paperstyle.setname("massoud_1985")].get_ydata(), x * 1e4)
    assert lines[paperstyle.setname("massoud_1985")].get_ydata()[0] == pytest.approx(12.5)
    assert fig.readout[-1] == ("Points", "5")
    worst = {k: float(v.split()[0]) for k, v in fig.readout[:3]}
    # the thin term matters
    assert abs(worst["Deal-Grove only, worst dev"]) > 5 * abs(worst["massoud_1985, worst dev"])


def test_grid_comparison_follows_the_chosen_sets_and_refuses_what_the_package_refuses():
    ok = ix.measured_comparison(dataset=ix.MEASURED[3], temp_c=900, thin_set="icf_massoud")
    assert not hasattr(ok, "refusal") and "icf_massoud" in ok.axes[0].lines[0].get_label().replace("\\", "")
    wet = ix.measured_comparison(dataset=ix.MEASURED[4], temp_c=1000, dg_set="pdg2000_h2o")
    assert not hasattr(wet, "refusal")
    fig = ix.measured_comparison(dataset=ix.MEASURED[3], temp_c=1100, thin_set="massoud_1985")   # above 1000 C
    assert fig.refusal and fig.readout == []


@pytest.mark.parametrize("call", [
    lambda: ix.measured_comparison(dataset="nope"),
    lambda: ix.measured_comparison(dataset=ix.MEASURED[2], temp_c=1100),          # Massoud 1987 has 800-1000 C only
    lambda: ix.measured_comparison(dataset=ix.MEASURED[1], temp_c=700),           # no wet 700 C points
    lambda: ix.oed_enhancement(species="carbon"),
    lambda: ix.oed_enhancement(species="arsenic", thin_set="massoud_1985"),        # massoud_1985* refuses 1090 C
    lambda: ix.oed_enhancement(minutes=0.0),
])
def test_new_functions_refuse_out_of_range_inputs_as_figures(call):
    fig = call()
    assert isinstance(fig, Figure) and "Refused" in fig.axes[0].texts[0].get_text() and fig.refusal


def test_oed_enhancement_is_near_am82_table_i_and_keeps_its_temperatures():
    # AM82 Table I prints <C_I>/C_I* = 10.06 for P at 1000 C, 60 min; the model is -8 % from it (test_oed.py bounds it)
    fig = ix.oed_enhancement(species="phosphorus", minutes=60.0, thin_set="icf_massoud")
    t, s, d = fig.curve
    assert t[-1] == 60.0 and abs(s[-1] / 10.06 - 1.0) < 0.10
    assert "1000 " in fig.axes[0].get_title()
    for sp, temp in (("arsenic", 1090), ("antimony", 1100)):
        assert f"{temp} " in ix.oed_enhancement(species=sp).axes[0].get_title()
    assert dict(ix.oed_enhancement(species="antimony").readout)["Diffusivity ratio, 60 min"] < "1"   # retarded: below 1


def test_oed_points_are_the_printed_table():
    from oxidation_kinetics import oed
    fig = ix.oed_enhancement(species="boron", minutes=30.0)
    pts = [ln for ln in fig.axes[0].lines if ln.get_label() == "AM82 Table I"][0]
    assert list(pts.get_xdata()) == [5, 10, 15, 30] and list(pts.get_ydata()) == [15.23, 14.22, 13.44, 11.77]
    assert oed.TABLE_I[("boron", 1000.0)][2][0] == 15
