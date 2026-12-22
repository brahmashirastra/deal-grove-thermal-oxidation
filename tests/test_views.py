"""The views of the live page (src/oxidation_kinetics/views.py): their numbers are those of the package, of the notebook
figures (`interactive`) and of the README."""
from __future__ import annotations

import numpy as np
import pytest

from oxidation_kinetics import interactive as ix
from oxidation_kinetics import views
from oxidation_kinetics.kinetics import dg_thickness_analytic, rate_constants

pytest.importorskip("matplotlib")


def value(view):
    return float(view["result"]["value"].replace("−", "-"))


def table(view, title):
    return next(t for t in view["tables"] if t["title"] == title)


def test_growth_is_the_closed_form_at_the_marked_point():
    v = views.growth(ambient="wet", orientation="100", temp_c=950, minutes=60, pressure_atm=1, initial_oxide_nm=10)
    B, _, A = rate_constants(950.0, "wet", "100", 1.0, "icf")
    x = float(dg_thickness_analytic(np.array([60.0]), B, A, 0.010)[0]) * 1e3
    assert v["plots"][0]["mark"]["y"] == pytest.approx(x, rel=1e-12) and value(v) == pytest.approx(x, abs=0.05)


def test_agreement_with_1965_is_the_readme_figure():
    """README, Figure 13: median deviation dry 3.3 % and 4.0 % (SUPREM-IV), wet 5.1 % and 5.4 %."""
    wet = views.growth()
    dry = views.growth(ambient="dry", pressure_atm=1, initial_oxide_nm=23)
    assert table(wet, "Agreement with 1965 data")["body"][1][1:] == ["5.1", "5.4"]
    assert table(dry, "Agreement with 1965 data")["body"][1][1:] == ["3.3", "4.0"]
    every = [t["body"][-1]["cells"] for t in views.validation()["datasets"][:2]]
    assert [c[1:4] for c in every] == [["55", "3.3", "4.0"], ["42", "5.1", "5.4"]]


@pytest.mark.parametrize("change", [{"orientation": "100"}, {"pressure_atm": 1.0}, {"initial_oxide_nm": 5}])
def test_comparison_is_hidden_away_from_the_1965_conditions(change):
    v = views.growth(**change)
    roles = {s["role"] for p in v["plots"] for s in p["series"]}
    assert not roles & {"measured", "measured_other", "suprem"} and len(v["plots"]) == 1
    assert "Comparison hidden" in v["plots"][0]["note"]


def test_views_agree_with_the_notebook_figures():
    fig = dict(ix.growth_curve(900.0, "dry", 120.0, "massoud_1985").readout)
    assert value(views.thin_oxide(900, 120, "massoud_1985", 0)) == pytest.approx(float(fig["Oxide thickness"].split()[0]), abs=0.051)
    fig = dict(ix.recipe_profile(1000.0, 150.0, "icf_massoud").readout)
    assert f"{value(views.recipe(1000, 150, 'icf_massoud')):.1f} nm" == fig["Final oxide thickness"]
    fig = dict(ix.cpk_vs_sigma(1.5, 1.0, 2000, 3).readout)
    assert table(views.process_capability(1.5, 1.0, 2000, 3), "Capability")["body"][0][1:] == [fig["Cpk, whole recipe"], fig["Cpk, soak alone"]]
    fig = dict(ix.oed_enhancement("boron", 60.0).readout)
    assert f"{value(views.oxidation_enhanced_diffusion('boron', 60)):.2f}" == fig["Diffusivity ratio, 60 min"]


@pytest.mark.parametrize("temp", [800, 900, 1000])
def test_massoud_worst_points_match_the_notebook_figure(temp):
    fig = dict(ix.measured_comparison(ix.MEASURED[2], temp).readout)
    cells = next(b["cells"] for b in views.validation()["datasets"][2]["body"] if b["key"] == f"massoud-{temp}")
    assert float(cells[4].replace("−", "-")) == pytest.approx(float(fig["massoud_1985, worst dev"].split()[0]), abs=0.051)


def test_refusals_are_returned_with_the_package_reason():
    v = views.growth(ambient="dry", temp_c=1100, pressure_atm=1, thin_set="massoud_1985", orientation="100")
    assert set(v) == {"refusal"} and "800-1000 C" in v["refusal"]
    with pytest.raises(TypeError):
        views.growth(nonsense=1)
