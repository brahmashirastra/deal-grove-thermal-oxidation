"""L0 code verification (Dec 18, now part of v0.0.1): the ODE integrator against the closed-form Deal-Grove solution.

With no thin-oxide term, dx/dt = B / (2x + A) integrates exactly to x = (A/2)(sqrt(1 + 4B t / A^2) - 1) from bare
silicon (Deal & Grove 1965 eq 9 with tau = 0), an independent derivation of the code's analytic helper.
"""
import math

import pytest

from oxidation_kinetics.kinetics import rate_constants
from oxidation_kinetics.thin import simulate_isothermal


@pytest.mark.parametrize("env", ["dry", "wet"])
@pytest.mark.parametrize("temp_c", [900, 1000, 1100])
@pytest.mark.parametrize("t_min", [30, 240])
def test_integrator_matches_closed_form(env, temp_c, t_min):
    B, BA, A = (float(v) for v in rate_constants(temp_c, env))
    exact = 0.5 * A * (math.sqrt(1 + 4 * B * t_min / A ** 2) - 1)
    _, x = simulate_isothermal(t_min, temp_c, env, use_massoud=False, n_pts=2)
    assert x[-1] == pytest.approx(exact, rel=1e-6)
