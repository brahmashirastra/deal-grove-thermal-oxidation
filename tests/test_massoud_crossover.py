"""D-31 draft (option B of Track tcad-defer-1212-massoudthick): massoud_thick='crossover' hands a massoud_1985* set's
dry B, B/A over to the Deal-Grove set past MASSOUD_FIT_MAX_UM. Off by default (D-30 warn stays the default).
Expectations come from the rate equation itself, not from earlier runs of this code."""
import math
import warnings

import pytest

from oxidation_kinetics import RefusalError
from oxidation_kinetics.constants import C_TO_K
from oxidation_kinetics.errors import ExtrapolationWarning
from oxidation_kinetics.kinetics import MASSOUD, arrhenius, dg_thickness_analytic, rate_constants
from oxidation_kinetics.recipe import Segment, simulate_recipe
from oxidation_kinetics.thin import MASSOUD_FIT_MAX_UM, final_thickness

XC = MASSOUD_FIT_MAX_UM


def test_default_is_warn():
    # Off by default: no massoud_thick argument means the D-30 behaviour (warn past the bound)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        final_thickness(600.0, 1000.0, "dry", thin_set="massoud_1985")
    assert [x for x in w if issubclass(x.category, ExtrapolationWarning) and "650 A" in str(x.message)]


def test_below_bound_identical_to_warn():
    # For x <= XC the crossover leaves dx/dt = B_M/(2x+A_M) + C2 exp(-x/L2) untouched, so a run that stays
    # below the bound (1000 C, 30 min, about 330 A) is the same ODE solved the same way: equal to rounding.
    a = final_thickness(30.0, 1000.0, "dry", thin_set="massoud_1985")
    b = final_thickness(30.0, 1000.0, "dry", thin_set="massoud_1985", massoud_thick="crossover")
    assert a < XC and b == pytest.approx(a, rel=1e-12)


@pytest.mark.parametrize("ori", ["100", "111"])
@pytest.mark.parametrize("temp_c", [900.0, 1000.0])
def test_past_bound_is_deal_grove_with_dg_set(ori, temp_c):
    # Start just above the bound: dx/dt = B_I/(2x+A_I) + C2 exp(-x/L2). Without the C2 term the solution is the
    # closed Deal-Grove form from x0 (x^2 + A x = B t + x0^2 + A x0). The C2 term can add at most
    # C2(T) exp(-x0/L2) * t, which bounds the difference (derivation, not a stored output).
    x0, t = XC + 1e-6, 240.0
    B, _, A = rate_constants(temp_c, "dry", ori, 1.0, dg_set="icf")
    x_dg = float(dg_thickness_analytic(t, B, A, x_init_um=x0))
    m = MASSOUD[ori]
    c2_um_min = arrhenius(m["C2_0_A_min"], m["Ea_C2"], temp_c + C_TO_K) * 1e-4
    bound = c2_um_min * math.exp(-x0 / m["L2_um"]) * t
    x = final_thickness(t, temp_c, "dry", orientation=ori, thin_set="massoud_1985", x_init_um=x0,
                        massoud_thick="crossover")
    assert x_dg - 1e-9 <= x <= x_dg + bound + 1e-9


def test_crossover_silent_and_thinner_past_bound():
    # Massoud's B is larger than ICF's at 1000 C (massoud1985a Table III vs ICF Table 6-1), so after the
    # handover the oxide grows more slowly: thinner than warn mode, and no extrapolation warning.
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        xc = final_thickness(600.0, 1000.0, "dry", thin_set="massoud_1985", massoud_thick="crossover")
    assert not [x for x in w if issubclass(x.category, ExtrapolationWarning) and "650 A" in str(x.message)]
    xw = final_thickness(600.0, 1000.0, "dry", thin_set="massoud_1985")
    assert XC < xc < xw


def test_no_effect_on_other_thin_sets():
    # icf_massoud already uses ICF B, B/A everywhere; 'none' has no Massoud term: the mode changes nothing
    for ts in ("icf_massoud", "none"):
        a = final_thickness(600.0, 1000.0, "dry", thin_set=ts)
        b = final_thickness(600.0, 1000.0, "dry", thin_set=ts, massoud_thick="crossover")
        assert b == a


def test_refusals():
    with pytest.raises(ValueError):
        final_thickness(60.0, 1000.0, "dry", thin_set="massoud_1985", massoud_thick="refuse")
    with pytest.raises(RefusalError):
        final_thickness(60.0, 1000.0, "dry", thin_set="massoud_1985", thin_form="time_1987",
                        massoud_thick="crossover")


def test_recipe_matches_isothermal():
    # One isothermal dry segment through simulate_recipe solves the same ODE as simulate_isothermal
    seg = [Segment("dry", 600.0, 1000.0, 1000.0, "dry")]
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        r = simulate_recipe(seg, thin_set="massoud_1985", massoud_thick="crossover")
    assert not [x for x in w if issubclass(x.category, ExtrapolationWarning) and "dry step" in str(x.message)]
    x = final_thickness(600.0, 1000.0, "dry", thin_set="massoud_1985", massoud_thick="crossover")
    assert r["final_um"] == pytest.approx(x, rel=1e-6)
