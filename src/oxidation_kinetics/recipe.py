"""Non-isothermal furnace engine (v1 Section 4, moved in O1). The v1 built-in recipe function was removed in O2: the
example recipe is the file examples/example_wet_1000C.yaml, loaded and run through `recipe_io`."""
from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
from scipy.integrate import solve_ivp

from .constants import C_TO_K, K_B
from .errors import ExtrapolationWarning, RefusalError
from .kinetics import *  # noqa: F401,F403
from .kinetics import DG_RANGE_C, SI_MELTING_C
from .thin import *  # noqa: F401,F403
from .thin import (
    MASSOUD_FIT_MAX_UM,
    crossover_active,
    dry_dg_set_for,
    massoud_delta_rate,
    resolve_thin,
    warn_massoud_thickness,
)

# ----------------------------------------------------------------------------
# Section 4 -- Non-Isothermal Furnace Recipes
# ----------------------------------------------------------------------------

@dataclass(frozen=True)
class Segment:
    """
    One furnace recipe segment with a linear temperature ramp and an ambient.

    A real oxide is grown through a sequence of steps at different temperatures.
    Each step is one Segment, defined by a start and end temperature, a duration,
    and an ambient (dry or wet).
    """
    name        : str
    duration_min: float
    temp_start_c: float
    temp_end_c  : float
    ambient     : str    # 'inert', 'dry', or 'wet'

def check_segment_temperatures(segments):
    """Physical bounds for every step, and the Deal-Grove range for inert steps (referee audit B2, 2026-12-11).

    Every step: a finite temperature above absolute zero and not above the silicon melting point is required
    (refused otherwise). Oxidizing steps are already refused outside DG_RANGE_C by `rate_constants`. Inert steps
    only feed the boron thermal budget, whose source range is not stated here, so outside DG_RANGE_C they warn
    (ExtrapolationWarning) by default. Refuse-or-warn for inert steps is the maintainer's choice (Track
    tcad-defer-1211-oxchoices item c); warn is the default until that decision is made."""
    for s in segments:
        for T in (s.temp_start_c, s.temp_end_c):
            if not (np.isfinite(T) and -C_TO_K < T <= SI_MELTING_C):
                raise RefusalError(f"step {s.name!r}: temperature {T!r} C is refused; it must be finite, above "
                                   f"absolute zero and not above the silicon melting point {SI_MELTING_C:g} C")
    lo, hi = DG_RANGE_C
    off = [s.name for s in segments if s.ambient.lower() == "inert"
           and (min(s.temp_start_c, s.temp_end_c) < lo or max(s.temp_start_c, s.temp_end_c) > hi)]
    if off:
        warnings.warn(f"inert step(s) {', '.join(repr(n) for n in off)} go outside {lo:g}-{hi:g} C, the range the "
                      f"oxidizing steps are held to; the boron thermal budget there is an extrapolation",
                      ExtrapolationWarning, stacklevel=3)
    return off


def simulate_recipe(segments, orientation="100", pressure_atm=1.0, x_init_um=0.0,
                    use_massoud=True, pts_per_segment=150, thin_set=None, dg_dry="icf", dg_wet="icf",
                    massoud_thick="warn"):
    """
    Integrate the oxide growth over a multi-segment furnace recipe.
    The oxide thickness x is the state variable, so it carries correctly
    from one segment to the next (across ambient changes).

    Returns dict with t, x, temp_c arrays, per-segment growth and Dt,
    and segment boundaries for plotting.

    O3/O4: `dg_dry`, `dg_wet` name the Deal-Grove sets and `thin_set` the thin-regime set (default: the v1 meaning
    of `use_massoud`, i.e. `icf_massoud` or `none`). A massoud_1985* thin set supplies the dry B, B/A too.
    massoud_thick ("warn" default, or "crossover"): past MASSOUD_FIT_MAX_UM a dry step either keeps Massoud's
    B, B/A and warns (D-30) or hands them over to `dg_dry` (D-31).
    """
    if not x_init_um >= 0.0:
        raise RefusalError(f"initial oxide must be >= 0, got {x_init_um}")
    if not pressure_atm > 0.0:
        raise RefusalError(f"pressure must be > 0 atm, got {pressure_atm}")
    bad = [s.name for s in segments if not s.duration_min > 0.0]
    if bad:
        raise RefusalError(f"segment duration must be > 0 min: {', '.join(bad)}")
    check_segment_temperatures(segments)
    thin_name = resolve_thin(thin_set, use_massoud)
    dry_set = dry_dg_set_for(thin_name, dg_dry)
    cross = crossover_active(thin_name, massoud_thick)
    # Initialize arrays to hold the time, thickness, temperature, and segment boundaries.
    t_all = [np.array([0.0])]
    x_all = [np.array([x_init_um])]
    T_all = [np.array([segments[0].temp_start_c])]
    seg_growth, seg_dt_cm2, boundaries = [], [], [0.0]

    t0, x0 = 0.0, x_init_um
    x_dry_max = 0.0                     # thickest oxide a dry step reached (D-30 Massoud range warning)
    for seg in segments:
        # Local time array for this segment, and the corresponding linear temperature ramp.
        tt = np.linspace(0.0, seg.duration_min, pts_per_segment)
        Tc = seg.temp_start_c + (seg.temp_end_c - seg.temp_start_c) * (
            tt / seg.duration_min)

        if seg.ambient.lower() == "inert":
            # No oxidant, no growth. The oxide thickness remains constant.
            xx = np.full_like(tt, x0)
        else:
            # Growing segment: integrate the ODE, but temperature changes with time, so
            # rhs uses t unlike the isothermal case.
            def rhs(t_loc, y, seg=seg):
                T_loc = seg.temp_start_c + (seg.temp_end_c - seg.temp_start_c) * (
                    t_loc / seg.duration_min)
                dry = seg.ambient.lower() == "dry"
                use_set = dry_set if dry else dg_wet
                if dry and cross and y[0] > MASSOUD_FIT_MAX_UM:
                    use_set = dg_dry
                B, _, A = rate_constants(T_loc, seg.ambient, orientation, pressure_atm, dg_set=use_set)
                rate = B / (2.0 * y[0] + A)
                if dry and thin_name != "none":
                    rate += massoud_delta_rate(y[0], T_loc, orientation)
                return [rate]

            # Start segment from the current thickness x0, integrate over the segment duration.
            sol = solve_ivp(rhs, (0.0, seg.duration_min), [x0], t_eval=tt,
                            method="RK45", rtol=1e-8, atol=1e-12,
                            max_step=max(seg.duration_min / 100.0, 1e-3))
            if not sol.success:
                raise RuntimeError(f"ODE solver failed in segment {seg.name}: {sol.message}")
            xx = sol.y[0]
            if seg.ambient.lower() == "dry":
                x_dry_max = max(x_dry_max, float(xx[-1]))

        # Boron diffusion: integrate D(t) over the segment to get the diffusion length squared.
        # This runs even for inert steps because boron diffusion occurs regardless of the ambient.
        # D in cm^2/s, tt in min, so multiply by 60 to convert to seconds for the integral.
        D = BORON["D0_cm2_s"] * np.exp(-BORON["Ea_eV"] / (K_B * (Tc + C_TO_K)))
        seg_dt_cm2.append(np.trapezoid(D, tt * 60.0))

        seg_growth.append(xx[-1] - x0)  # Growth in this segment
        # Append everything except the first point to avoid duplicates at segment boundaries.
        t_all.append(t0 + tt[1:])
        x_all.append(xx[1:])
        T_all.append(Tc[1:])
        t0 += seg.duration_min          # Advance running time
        x0 = xx[-1]                     # Hand final thickness to next segment
        boundaries.append(t0)           # Segment edge, for plotting

    if not cross:
        warn_massoud_thickness(x_dry_max, thin_name, " in a dry step")
    # Stitch all segments into single arrays for output.
    return {
        "t"            : np.concatenate(t_all),
        "x"            : np.concatenate(x_all),
        "temp_c"       : np.concatenate(T_all),
        "segments"     : segments,
        "seg_growth_um": seg_growth,             # Per-segment oxide grown
        "seg_dt_cm2"   : seg_dt_cm2,             # Per-segment thermal budget
        "boundaries"   : boundaries,
        "final_um"     : x0,                     # Final oxide thickness
        "dt_total_cm2" : float(sum(seg_dt_cm2)), # Total boron thermal budget
    }
