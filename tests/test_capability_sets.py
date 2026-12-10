"""The recipe Monte Carlo must describe the model the recipe runs (gap OX-17).

Independent expectation: with every variation zero, each sample is one deterministic run of the same recipe, so the
mean equals `run_recipe` on the same file. The native oxide is set to zero because the recipe starts from bare Si.
"""
import copy

import numpy as np
import pytest

from oxidation_kinetics import examples
from oxidation_kinetics.capability import (
    VariationModel,
    monte_carlo,
    presoak_ramp_sensitivity_um_per_min,
    recipe_monte_carlo_from_file,
)
from oxidation_kinetics.errors import RefusalError
from oxidation_kinetics.kinetics import dg_thickness_analytic, rate_constants, silicon_consumed_um
from oxidation_kinetics.recipe import Segment, simulate_recipe
from oxidation_kinetics.recipe_io import load_recipe, recipe_segments, run_recipe
from oxidation_kinetics.sensitivity import sensitivity_tornado

ZERO = VariationModel(sigma_temp_c=0.0, sigma_time_min=0.0, sigma_pressure_frac=0.0, native_mean_a=0.0,
                      native_sigma_a=0.0, sigma_ramp_min=0.0)


def _recipe(wet, dry="icf", thin="icf_massoud"):
    r = copy.deepcopy(load_recipe(examples.path("example_wet_1000C.yaml")))
    r["parameter_sets"].update({"oxidation.dg.wet": wet, "oxidation.dg.dry": dry, "oxidation.thin": thin})
    return r


@pytest.mark.parametrize("wet", ["icf", "pdg2000_h2o", "pdg2000_wet_o2"])
@pytest.mark.parametrize("dry,thin", [("icf", "icf_massoud"), ("pdg2000", "none")])
def test_zero_variation_monte_carlo_equals_the_recipe(wet, dry, thin):
    r = _recipe(wet, dry, thin)
    s = recipe_monte_carlo_from_file(3, r, variation=ZERO, rng=np.random.default_rng(0))
    # 1e-5 um = 0.1 angstrom, the level of the ODE-vs-closed-form and interpolation error
    assert np.mean(s) == pytest.approx(run_recipe(r)["final_um"], abs=1e-5)


def test_soak_monte_carlo_uses_the_named_set():
    s = monte_carlo(3, 150.0, 1000.0, "wet", variation=ZERO, dg_set="pdg2000_h2o", rng=np.random.default_rng(0))
    B, _, A = rate_constants(1000.0, "wet", dg_set="pdg2000_h2o")
    assert np.mean(s) == pytest.approx(float(dg_thickness_analytic(150.0, B, A)), rel=1e-12)


def test_recipe_the_closed_form_cannot_describe_is_refused():
    r = _recipe("icf")
    r["steps"].append({"name": "late dry", "kind": "furnace", "duration": 5, "temp": 800, "ambient": "dry"})
    with pytest.raises(RefusalError):
        recipe_monte_carlo_from_file(3, r, variation=ZERO)


@pytest.mark.parametrize("call", [
    lambda: dg_thickness_analytic(-1.0, 1e-3, 0.2),
    lambda: dg_thickness_analytic(1.0, 1e-3, 0.2, x_init_um=-0.01),
    lambda: rate_constants(1000.0, "wet", pressure_atm=-1.0),
    lambda: silicon_consumed_um(-1.0),
    lambda: simulate_recipe([Segment("s", 10.0, 1000.0, 1000.0, "wet")], x_init_um=-0.01),
    lambda: simulate_recipe([Segment("s", -10.0, 1000.0, 1000.0, "wet")]),
])
def test_negative_inputs_are_refused(call):
    """Physical limits: time and thickness are not negative, pressure is positive."""
    with pytest.raises(RefusalError):
        call()


def _steps(*steps):
    r = _recipe("icf")
    r["steps"] = [{"kind": "furnace", "name": f"s{i}", **s} for i, s in enumerate(steps)]
    return r


SOAK = {"duration": 100, "temp": 1000, "ambient": "wet"}


@pytest.mark.parametrize("lead", [
    [],
    [{"duration": 20, "temp_from": 800, "temp_to": 900, "ambient": "dry"},
     {"duration": 60, "temp": 900, "ambient": "dry"},
     {"duration": 20, "temp_from": 900, "temp_to": 1000, "ambient": "dry"}],
    [{"duration": 20, "temp_from": 800, "temp_to": 1000, "ambient": "dry"},
     {"duration": 30, "temp": 1000, "ambient": "dry"}],
])
def test_other_lead_ins_match_the_recipe(lead):
    r = _steps(*lead, SOAK)
    s = recipe_monte_carlo_from_file(3, r, variation=ZERO, rng=np.random.default_rng(0))
    assert np.mean(s) == pytest.approx(run_recipe(r)["final_um"], abs=1e-5)


def test_lead_in_that_stops_short_of_the_soak_temperature_is_refused():
    r = _steps({"duration": 20, "temp_from": 800, "temp_to": 900, "ambient": "dry"}, SOAK)
    with pytest.raises(RefusalError):
        recipe_monte_carlo_from_file(3, r, variation=ZERO)


def test_short_soak_with_time_jitter_still_samples():
    s = monte_carlo(2000, 0.5, 1000.0, "wet", rng=np.random.default_rng(0))
    assert np.all(np.isfinite(s)) and np.all(s >= 0.0)


def test_tornado_and_ramp_slope_use_the_named_sets():
    """Expected values are rebuilt from the closed form and the recipe engine with the same named set."""
    var = VariationModel()
    segs = recipe_segments(load_recipe(examples.path("example_wet_1000C.yaml")))
    x0, _ = sensitivity_tornado(150.0, 1000.0, "wet", segments=segs, dg_wet="pdg2000_h2o")
    B, _, A = rate_constants(1000.0, "wet", dg_set="pdg2000_h2o")
    assert x0 == pytest.approx(float(dg_thickness_analytic(150.0, B, A, x_init_um=var.native_mean_a * 1e-4)), rel=1e-9)

    kw = {"thin_set": "none", "dg_dry": "pdg2000"}
    lead = segs[:2]

    def grown(extra):
        ramp = lead[1]
        seg = Segment(ramp.name, ramp.duration_min + extra, ramp.temp_start_c, ramp.temp_end_c, ramp.ambient)
        return simulate_recipe([lead[0], seg], **kw)["final_um"]

    slope = presoak_ramp_sensitivity_um_per_min(1000.0, segments=segs, **kw)
    assert slope == pytest.approx((grown(1.0) - grown(-1.0)) / 2.0, rel=1e-9)
    assert slope != pytest.approx(presoak_ramp_sensitivity_um_per_min(1000.0, segments=segs), rel=1e-3)
