"""The recipe Monte Carlo must describe the model the recipe runs (gap OX-17).

Independent expectation: with every variation zero, each sample is one deterministic run of the same recipe, so the
mean equals `run_recipe` on the same file. The native oxide is set to zero because the recipe starts from bare Si.
"""
import copy

import numpy as np
import pytest

from oxidation_kinetics import examples
from oxidation_kinetics.capability import VariationModel, monte_carlo, recipe_monte_carlo_from_file
from oxidation_kinetics.errors import RefusalError
from oxidation_kinetics.kinetics import dg_thickness_analytic, rate_constants, silicon_consumed_um
from oxidation_kinetics.recipe import Segment, simulate_recipe
from oxidation_kinetics.recipe_io import load_recipe, run_recipe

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
