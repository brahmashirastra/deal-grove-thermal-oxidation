"""Plot functions for the notebooks (examples/notebooks/) and for quick looks: each takes plain slider values and
returns a matplotlib Figure. Needs the `plot` or `interactive` extra; matplotlib is imported inside each function, so
importing this module costs nothing and the rest of the package never needs matplotlib.

Every number drawn comes from the package with the named parameter set shown in the figure. A combination the package
refuses (for example a Massoud set above 1000 C) returns a figure that states the refusal instead of raising, so a
slider can be dragged anywhere.

Each function applies paperstyle.py without LaTeX, so it matches the figures in docs/ and stays fast while a slider
moves. A function may attach `fig.readout`, a list of at most four (label, value) strings with the key numbers of the
call; the live page (site/) shows them beside the figure.

    from oxidation_kinetics import interactive
    interactive.growth_curve(temp_c=900.0, ambient="dry", thin_set="massoud_1985").savefig("growth.png")
"""
from __future__ import annotations

import copy
import warnings

import numpy as np

from . import examples
from . import paperstyle as ps
from .capability import VariationModel, capability, monte_carlo, recipe_monte_carlo
from .errors import ExtrapolationWarning, RefusalError
from .kinetics import A_TO_UM, dg_thickness_analytic, rate_constants
from .parameter_sets import REGISTRY
from .recipe_io import load_recipe, recipe_segments, run_recipe
from .thin import THIN_SETS, dry_dg_set_for, massoud_delta_rate, simulate_isothermal

PALETTE = ps.PALETTE
SET_COLOR = {"icf": PALETTE[0], "pdg2000": PALETTE[1], "pdg2000_h2o": PALETTE[3], "pdg2000_wet_o2": PALETTE[4],
             "massoud_1985": PALETTE[2], "massoud_1985_fit": "#7CAE00", "icf_massoud": PALETTE[0], "none": PALETTE[5]}
DASHED, DOTTED = ps.DASHES[1], ps.DASHES[3]
DEGC, UM, ANG = r"$^\circ$C", r"$\mu$m", r"$\mathrm{\AA}$"
EXAMPLE_RECIPE = "example_wet_1000C.yaml"
AMBIENT_TINT = {"inert": "#e6e6e6", "dry": ps.tint(PALETTE[1], 0.2), "wet": ps.tint(PALETTE[0], 0.2)}
REFUSED = (RefusalError, ValueError)


def _figure(nrows=1, ncols=1, figsize=None):
    """A Figure not registered with pyplot (no global state; notebooks display the returned object)."""
    from matplotlib.figure import Figure

    fig = Figure(figsize=figsize or ps.figsize(ps.ONEHALF))
    axes = fig.subplots(nrows, ncols, squeeze=False)
    return fig, axes


def _styled(fn):
    """Apply paperstyle without LaTeX, turn refusals into a figure, and normalise ``fig.readout``."""
    def wrapper(*args, **kwargs):
        ps.apply(usetex=False)
        try:
            fig = fn(*args, **kwargs)
        except REFUSED as exc:
            return refusal_figure(exc)
        fig.readout = [(str(a), str(b)) for a, b in getattr(fig, "readout", [])][:4]
        return fig
    wrapper.__name__, wrapper.__doc__ = fn.__name__, fn.__doc__
    return wrapper


_SUP = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def _sci(v, digits=2):
    """1.5 × 10¹⁹ for readouts (plain text, no mathtext)."""
    m, e = f"{float(v):.{digits - 1}e}".split("e")
    return f"{m} × 10{str(int(e)).translate(_SUP)}"


def _pct(v):
    return f"{100.0 * float(v):+.1f} %"


def refusal_figure(message: str):
    """A figure that states why the package refused the combination (used instead of raising)."""
    ps.apply(usetex=False)
    fig, ax = _figure(figsize=(ps.DOUBLE, 1.4))
    ax = ax[0, 0]
    ax.axis("off")
    ax.text(0.0, 0.9, "Refused by the package", fontsize=10, va="top", transform=ax.transAxes)
    ax.text(0.0, 0.62, ps.text(_wrap(message)), fontsize=8, va="top", transform=ax.transAxes)
    fig.refusal = str(message)
    fig.readout = []
    return fig


def _wrap(text, width=95):
    import textwrap
    return "\n".join(textwrap.wrap(str(text), width))


@_styled
def growth_curve(temp_c=1000.0, ambient="dry", minutes=120.0, thin_set="massoud_1985", dg_set="icf",
                 orientation="100", initial_oxide_nm=0.0):
    """Oxide thickness against time at one temperature, with the chosen thin set and Deal-Grove alone for reference.
    Wet growth has no thin term (the package applies it in dry O2 only)."""
    try:
        x0 = float(initial_oxide_nm) * 1e-3
        t, x = simulate_isothermal(float(minutes), float(temp_c), ambient, orientation=orientation, x_init_um=x0,
                                   thin_set=thin_set, dg_set=dg_set, n_pts=200)
        t_r, x_r = simulate_isothermal(float(minutes), float(temp_c), ambient, orientation=orientation,
                                       x_init_um=x0, thin_set="none", dg_set=dg_set, n_pts=200)
    except REFUSED as exc:
        return refusal_figure(exc)
    fig, ax = _figure()
    ax = ax[0, 0]
    used = ps.setname(thin_set) if ambient == "dry" else ps.setname("none") + " (wet)"
    ax.plot(t, x * 1e3, color=SET_COLOR.get(thin_set if ambient == "dry" else dg_set, PALETTE[0]),
            label=f"thin set {used}, {ambient} set {ps.setname(dg_set)}: {x[-1] * 1e3:.2f} nm")
    if ambient == "dry" and thin_set != "none":
        ax.plot(t_r, x_r * 1e3, color=PALETTE[5], ls=DASHED,
                label=f"Deal-Grove only ({ps.setname('none')}, {ps.setname(dg_set)})")
    _wet_note(ax, ambient, temp_c, dg_set)
    ax.set_xlim(0.0, float(minutes))
    ax.set_xlabel(r"Oxidation time $t$ (min)")
    ax.set_ylabel(r"Oxide thickness $x_\mathrm{ox}$ (nm)")
    ax.text(0.97, 0.05, f"{ambient}, {float(temp_c):g} " + DEGC + f", ({orientation})", transform=ax.transAxes,
            ha="right", va="bottom")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.readout = [("Oxide thickness", f"{x[-1] * 1e3:.1f} nm")]
    if ambient == "dry" and thin_set != "none":
        fig.readout += [("Deal-Grove only", f"{x_r[-1] * 1e3:.1f} nm"),
                        ("Thin-regime excess", f"{(x[-1] - x_r[-1]) * 1e3:+.1f} nm")]
    return fig


def _wet_note(ax, ambient, temp_c, dg_set):
    lo = REGISTRY["oxidation.dg.wet"].get(dg_set, {}).get("valid_min_c") if ambient == "wet" else None
    if lo is not None and float(temp_c) < lo:
        ax.text(0.97, 0.14, "extrapolation: the " + ps.setname(dg_set) + f" wet table is used below {lo:g} " + DEGC
                + " (C-04)", ha="right", va="bottom", fontsize=7, color=PALETTE[1], transform=ax.transAxes)


@_styled
def compare_sets(temp_c=1000.0, ambient="dry", minutes=120.0, orientation="100"):
    """Thickness against time for every registered set of one ambient (dry: Deal-Grove sets and thin sets; wet:
    Deal-Grove sets). Sets the package refuses at these conditions are listed, not drawn."""
    if ambient not in ("dry", "wet"):
        return refusal_figure(f"ambient must be 'dry' or 'wet', got {ambient!r}")
    if ambient == "wet":
        runs = [(f"wet {s}", "wet " + ps.setname(s), dict(thin_set="none", dg_set=s), s, "-")
                for s in REGISTRY["oxidation.dg.wet"]]
    else:
        runs = [(f"dry {s}, thin none", "dry " + ps.setname(s) + ", thin " + ps.setname("none"),
                 dict(thin_set="none", dg_set=s), s, DASHED) for s in REGISTRY["oxidation.dg.dry"]]
        runs += [(f"thin {s}", "thin " + ps.setname(s), dict(thin_set=s), s, "-") for s in THIN_SETS if s != "none"]
    fig, ax = _figure()
    ax = ax[0, 0]
    refused, finals = [], {}
    for label, shown, kw, name, ls in runs:
        try:
            t, x = simulate_isothermal(float(minutes), float(temp_c), ambient, orientation=orientation, n_pts=150,
                                       **kw)
        except REFUSED as exc:
            refused.append(f"{label}: {exc}")
            continue
        finals[label] = float(x[-1])
        ax.plot(t, x * 1e3, color=SET_COLOR.get(name, PALETTE[5]), ls=ls, label=f"{shown}: {x[-1] * 1e3:.2f} nm")
    _wet_note(ax, ambient, temp_c, "icf")
    ax.set_xlim(0.0, float(minutes))
    ax.set_xlabel(r"Oxidation time $t$ (min)")
    ax.set_ylabel(r"Oxide thickness $x_\mathrm{ox}$ (nm)")
    ax.text(0.97, 0.05, f"{ambient}, {float(temp_c):g} " + DEGC + f", ({orientation})", transform=ax.transAxes,
            ha="right", va="bottom")
    ax.legend(loc="upper left", fontsize=7)
    if refused:
        fig.text(0.01, 0.005, ps.text(_wrap("Refused: " + " | ".join(refused), 110)), fontsize=6)
    fig.tight_layout(rect=(0, 0.08 if refused else 0, 1, 1))
    fig.refused = refused
    if finals:
        lo, hi = min(finals, key=finals.get), max(finals, key=finals.get)
        fig.readout = [("Thinnest: " + lo, f"{finals[lo] * 1e3:.1f} nm"),
                       ("Thickest: " + hi, f"{finals[hi] * 1e3:.1f} nm"),
                       ("Spread", f"{(finals[hi] - finals[lo]) * 1e3:.1f} nm"),
                       ("Sets drawn", f"{len(finals)} of {len(runs)}")]
    return fig


@_styled
def thin_regime(temp_c=900.0, minutes=120.0, thin_set="massoud_1985", initial_oxide_nm=0.0):
    """Dry growth with and without the thin-regime term (same B, B/A), and the two rate terms against thickness."""
    try:
        if thin_set == "none":
            raise RefusalError("choose a thin set other than 'none' to see the thin-regime term")
        x0 = float(initial_oxide_nm) * 1e-3
        dg = dry_dg_set_for(thin_set)
        t, x = simulate_isothermal(float(minutes), float(temp_c), "dry", x_init_um=x0, thin_set=thin_set, n_pts=200)
        B, _, A = rate_constants(float(temp_c), "dry", dg_set=dg)
        x_dg = dg_thickness_analytic(t, B, A, x_init_um=x0)
        xs = np.linspace(x0, max(float(x[-1]), x0 + 1e-4), 200)
        r_dg = B / (2.0 * xs + A) / A_TO_UM
        r_c2 = massoud_delta_rate(xs, float(temp_c), "100") / A_TO_UM
    except REFUSED as exc:
        return refusal_figure(exc)
    fig, axes = _figure(1, 2, figsize=(ps.DOUBLE, 2.8))
    axl, axr = axes[0]
    axl.plot(t, x / A_TO_UM, color=SET_COLOR[thin_set], label=ps.setname(thin_set) + r": $B$, $B/A$ + $C_2$")
    axl.plot(t, x_dg / A_TO_UM, color=PALETTE[5], ls=DASHED,
             label=r"same $B$, $B/A$ (" + ps.setname(dg) + r") without $C_2$")
    axl.set_xlim(0.0, float(minutes))
    axl.set_xlabel(r"Oxidation time $t$ (min)")
    axl.set_ylabel(r"Oxide thickness $x_\mathrm{ox}$ (" + ANG + ")")
    axl.text(0.97, 0.05, f"dry, {float(temp_c):g} " + DEGC + ", (100)", transform=axl.transAxes, ha="right",
             va="bottom")
    axl.legend(loc="upper left")
    axr.semilogy(xs / A_TO_UM, r_dg, color=PALETTE[5], ls=DASHED, label=r"$B/(2x + A)$")
    axr.semilogy(xs / A_TO_UM, r_c2, color=PALETTE[4], ls=DOTTED, label=r"$C_2\,e^{-x/L_2}$")
    axr.semilogy(xs / A_TO_UM, r_dg + r_c2, color=SET_COLOR[thin_set], label="total")
    axr.set_xlabel(r"Oxide thickness $x$ (" + ANG + ")")
    axr.set_ylabel(r"Growth rate $dx/dt$ (" + ANG + "/min)")
    axr.legend(loc="upper right")
    fig.tight_layout()
    fig.readout = [("With thin term", f"{x[-1] / A_TO_UM:.0f} Å"), ("Deal-Grove only", f"{x_dg[-1] / A_TO_UM:.0f} Å"),
                   ("Thin-regime excess", f"{(x[-1] - x_dg[-1]) / A_TO_UM:+.0f} Å")]
    return fig


def example_recipe_variant(soak_temp_c=None, soak_min=None, thin_set=None) -> dict:
    """The shipped example recipe with its soak temperature (every temperature equal to the wet step's), its wet-step
    duration and its thin set replaced; None keeps the file's value."""
    raw = copy.deepcopy(load_recipe(examples.path(EXAMPLE_RECIPE)))
    wet = next(s for s in raw["steps"] if s["ambient"] == "wet")
    t_old = wet["temp"]
    for s in raw["steps"]:
        for k in ("temp", "temp_from", "temp_to"):
            if soak_temp_c is not None and s.get(k) == t_old:
                s[k] = float(soak_temp_c)
    if soak_min is not None:
        wet["duration"] = float(soak_min)
    if thin_set is not None:
        raw.setdefault("parameter_sets", {})["oxidation.thin"] = thin_set
    return raw


@_styled
def recipe_profile(soak_temp_c=None, soak_min=None, thin_set=None):
    """Temperature and oxide thickness through the example recipe, with soak temperature, soak time and thin set
    adjustable (None keeps the value in examples/example_wet_1000C.yaml)."""
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ExtrapolationWarning)
            res = run_recipe(example_recipe_variant(soak_temp_c, soak_min, thin_set))
    except REFUSED as exc:
        return refusal_figure(exc)
    arr = res["arrays"]
    fig, axes = _figure(2, 1, figsize=(ps.ONEHALF, 3.8))
    ax1, ax2 = axes[0, 0], axes[1, 0]
    t0 = 0.0
    for s in res["segments"]:
        for ax in (ax1, ax2):
            ax.axvspan(t0, t0 + s["duration_min"], color=AMBIENT_TINT[s["ambient"]], lw=0, zorder=0)
        t0 += s["duration_min"]
    sets = res["provenance"]["parameter_sets"]
    ax1.plot(arr["t_min"], arr["temp_c"], color="black")
    ax1.set_ylabel("Temperature (" + DEGC + ")")
    ax2.plot(arr["t_min"], arr["x_um"] * 1e3, color=PALETTE[0],
             label=f"final {res['final_um'] * 1e3:.1f} nm; thin set " + ps.setname(sets["oxidation.thin"]["name"])
             + ", wet set " + ps.setname(sets["oxidation.dg.wet"]["name"]))
    ax2.set_ylabel(r"Oxide thickness $x_\mathrm{ox}$ (nm)")
    ax2.set_xlabel(r"Time $t$ (min)")
    for ax in (ax1, ax2):
        ax.set_xlim(0.0, float(arr["t_min"][-1]))
    ax2.legend(loc="lower right", fontsize=7)
    if caught or res["warnings"]:
        ax2.text(0.02, 0.95, ps.text(_wrap("; ".join(res["warnings"]) or str(caught[0].message), 70)), ha="left",
                 va="top", fontsize=7, color=PALETTE[1], transform=ax2.transAxes)
    fig.tight_layout()
    fig.result = res
    fig.readout = [("Final oxide thickness", f"{res['final_um'] * 1e3:.1f} nm"), ("Recipe length", f"{arr['t_min'][-1]:.0f} min")]
    return fig


@_styled
def cpk_vs_sigma(sigma_temp_c=1.5, sigma_pressure_pct=1.0, n=5000, seed=1):
    """Monte Carlo thickness distributions for both labelled scenarios at one furnace temperature sigma: A, the whole
    example recipe against +/-2 % of its nominal; B, the isothermal soak from native oxide against +/-2.5 % of the
    bare-soak nominal. Sigmas and spec limits are assumptions (DECISIONS D-11)."""
    try:
        raw = load_recipe(examples.path(EXAMPLE_RECIPE))
        segs = recipe_segments(raw)
        soak = next(s for s in segs if s.ambient == "wet")
        var = VariationModel(sigma_temp_c=float(sigma_temp_c), sigma_pressure_frac=float(sigma_pressure_pct) / 100.0)
        nom_a = run_recipe(raw)["final_um"]
        B, _, A = rate_constants(soak.temp_start_c, "wet")
        nom_b = float(dg_thickness_analytic(soak.duration_min, B, A))
        sa = recipe_monte_carlo(int(n), soak.duration_min, soak.temp_start_c, variation=var, segments=segs,
                                rng=np.random.default_rng(int(seed)))
        sb = monte_carlo(int(n), soak.duration_min, soak.temp_start_c, "wet", variation=var,
                         rng=np.random.default_rng(int(seed) + 1))
        ca, cb = capability(sa, nom_a, 0.02), capability(sb, nom_b, 0.025)
    except REFUSED as exc:
        return refusal_figure(exc)
    fig, axes = _figure(1, 2, figsize=(ps.DOUBLE, 2.6))
    bins = np.linspace(-6.0, 6.0, 61)
    for ax, s, nom, tol, cap, c in ((axes[0, 0], sa, nom_a, 2.0, ca, PALETTE[0]),
                                    (axes[0, 1], sb, nom_b, 2.5, cb, PALETTE[1])):
        _, _, bars = ax.hist(100.0 * (np.asarray(s) / nom - 1.0), bins=bins, color=c, alpha=0.5)
        for v in (-tol, tol):
            spec = ax.axvline(v, color="black", ls=DASHED, lw=0.8)
        bars[0].set_label(ps.setname(cap["scenario"]) + r", $C_\mathrm{pk} = " + f"{cap['cpk']:.2f}$")
        spec.set_label(r"spec $\pm" + f"{tol:g}" + r"\,\%$ of " + f"{nom:.4f} " + UM)
        ax.set_xlim(bins[0], bins[-1])
        ax.set_ylim(0.0, ax.get_ylim()[1] * 1.45)
        ax.set_xlabel(r"Deviation from target ($\%$)")
        ax.set_yticks([])
        ax.tick_params(axis="y", which="both", left=False, right=False)
        ax.legend(loc="upper center", fontsize=7)
    fig.tight_layout()
    fig.capability = {"A": ca, "B": cb}
    fig.readout = [("Cpk, whole recipe", f"{ca['cpk']:.2f}"), ("Cpk, soak alone", f"{cb['cpk']:.2f}"),
                   ("Nominal, recipe", f"{nom_a * 1e3:.1f} nm"), ("Nominal, soak", f"{nom_b * 1e3:.1f} nm")]
    return fig


# ---------------------------------------------------------------------------------------------------------------
# Comparison with measurements and SUPREM-IV.GS (data through oxidation_kinetics.reference)
# ---------------------------------------------------------------------------------------------------------------

MEASURED = ("Deal-Grove 1965 dry (111)", "Deal-Grove 1965 wet (111)", "Massoud 1987 thin dry (100)",
            "SUPREM-IV grid dry (100)", "SUPREM-IV grid wet (100)")
SUPREM_STYLE = dict(color="black", ls=(0, (3.0, 1.6)), lw=ps.LW_THIN)       # other simulator: thin dashed line
SUPREM_MARK = dict(color="black", ls="none", marker=".", ms=3.0)
DG1965_X_INIT_UM = {"dry": 0.023, "wet": 0.0}        # tests/test_validation_dg1965.py: dry from 230 A (dealgrove1965 p.6)
DG1965_WET_ATM = 640.0 / 760.0                      # the bubbler gas is 640 Torr H2O
MIN_DEV_UM = 0.030                                  # deviations over points of 300 A and thicker, as in fig13
GRID_BAND = ((0.030, 0.30), (None, 0.15))           # +-30 % below 30 nm, +-15 % above (validation/suprem4gs)
OED_TEMP_C = {"phosphorus": 1000.0, "boron": 1000.0, "arsenic": 1090.0, "antimony": 1100.0}   # AM82 Table III
OED_SPECIES = tuple(OED_TEMP_C)


def measured_datasets() -> dict:
    """{dataset label: [temperatures C]} of measured_comparison; the page limits its temperature list to these."""
    from . import reference as ref

    pts, m = ref.dg1965_points(), ref.massoud1987_points()
    return {MEASURED[0]: sorted(pts["dry"]), MEASURED[1]: sorted(pts["wet"]), MEASURED[2]: sorted(m["points"]),
            MEASURED[3]: sorted(ref.suprem4gs_curves("grid100_dry")),
            MEASURED[4]: sorted(ref.suprem4gs_curves("grid100_wet"))}


def _loglog(t_new, t, x):
    return np.exp(np.interp(np.log(t_new), np.log(t), np.log(x)))


def _in_span(t_new, t):
    return (np.asarray(t_new) >= t[0]) & (np.asarray(t_new) <= t[-1])


def _log_time_axis(ax):
    """Log time axis labelled at 1, 2, 5 times powers of ten, without the crowded minor labels."""
    from matplotlib.ticker import LogLocator, NullFormatter, ScalarFormatter

    ax.xaxis.set_major_locator(LogLocator(subs=(1.0, 2.0, 5.0)))
    ax.xaxis.set_major_formatter(ScalarFormatter())
    ax.xaxis.set_minor_formatter(NullFormatter())


def _median_abs(v):
    return f"{100.0 * float(np.median(np.abs(v))):.1f} %" if len(v) else "n/a"


@_styled
def measured_comparison(dataset=MEASURED[0], temp_c=1000, thin_set="none", dg_set="icf"):
    """One temperature of a measured or SUPREM-IV.GS data set against this package, with the deviation below.

    Deal-Grove 1965 (Figs. 1 and 2, (111)): points, SUPREM-IV.GS and this package with set icf, dry from 230 A, wet at
    640 Torr H2O (tests/test_validation_dg1965.py). Massoud 1987 Fig. 5 (dry (100), 12.5 A start): points, SUPREM-IV.GS
    and this package with thin sets massoud_1985 and none. SUPREM-IV grid (bare (100) silicon, 1 atm): SUPREM-IV.GS
    against this package with `dg_set` and, in dry O2, `thin_set`. SUPREM-IV.GS is a code, not a measurement: those
    comparisons say "agrees with", never "validated"."""
    from . import reference as ref

    avail = measured_datasets()
    if dataset not in avail:
        raise ValueError(f"unknown dataset {dataset!r}; accepted: {', '.join(avail)}")
    temp = int(round(float(temp_c)))
    if temp not in avail[dataset]:
        raise ValueError(f"{dataset} has no {temp} C data; temperatures: {', '.join(map(str, avail[dataset]))}")
    fig, axes = _figure(1, 2, figsize=(ps.DOUBLE, 2.9))
    ax, bx = axes[0]
    sup_label = ref.SUPREM_LABEL
    if dataset == MEASURED[2]:
        _massoud_panel(fig, ax, bx, ref, temp)
    elif dataset in MEASURED[:2]:
        _dg1965_panel(fig, ax, bx, ref, "dry" if dataset == MEASURED[0] else "wet", temp)
    else:
        _grid_panel(fig, ax, bx, ref, "dry" if dataset == MEASURED[3] else "wet", temp, thin_set, dg_set)
    ax.set_xlabel(r"Oxidation time $t$ (min)")
    bx.set_xlabel(r"Oxidation time $t$ (min)")
    ax.legend(loc="lower right", fontsize=6.5)
    grid = dataset in MEASURED[3:]
    if not grid and bx.get_yscale() == "linear":
        lo, hi = bx.get_ylim()
        bx.set_ylim(lo, hi + 0.15 * (hi - lo))                    # room for the panel letter above the points
    for a, letter in ((ax, "a"), (bx, "b")):
        ps.panel_label(a, letter, x=0.93 if grid and letter == "b" else 0.03)
        if a.get_xscale() == "log":
            _log_time_axis(a)
    fig.tight_layout()
    fig.suprem_label = sup_label
    return fig


def _dg1965_panel(fig, ax, bx, ref, env, temp):
    pts = np.array(ref.dg1965_points()[env][temp])
    ts, xs = (np.asarray(v) for v in ref.suprem4gs_curves(f"dg1965_{env}")[temp])
    p_atm = DG1965_WET_ATM if env == "wet" else 1.0
    B, _, A = rate_constants(float(temp), env, "111", p_atm, "icf")
    x_init = DG1965_X_INIT_UM[env]
    t = np.geomspace(min(pts[:, 0].min(), ts[0]) * 0.8, max(pts[:, 0].max(), ts[-1]) * 1.1, 200)
    ax.plot(t, dg_thickness_analytic(t, B, A, x_init) * 1e3, color=PALETTE[0],
            label=f"this package, {ps.setname('icf')}, (111)")
    ax.plot(ts, xs * 1e3, label=ref.SUPREM_LABEL, **SUPREM_STYLE)
    ax.plot(pts[:, 0], pts[:, 1] * 1e3, color="black", marker="o", label="Deal and Grove 1965", **ps.DATA_MARKER)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_ylabel(r"Oxide thickness $x_\mathrm{ox}$ (nm)")
    keep = pts[:, 1] >= MIN_DEV_UM
    tk, xk = pts[keep, 0], pts[keep, 1]
    dev_pkg = dg_thickness_analytic(tk, B, A, x_init) / xk - 1.0
    inside = _in_span(tk, ts)
    dev_sup = _loglog(tk[inside], ts, xs) / xk[inside] - 1.0
    bx.axhline(0.0, color=PALETTE[5], lw=ps.LW_THIN, ls=DOTTED)
    bx.plot(tk, 100 * dev_pkg, color=PALETTE[0], marker="o", ms=3, ls="none", label="this package")
    bx.plot(tk[inside], 100 * dev_sup, label=ref.SUPREM_LABEL, **SUPREM_MARK)
    bx.set_xscale("log")
    bx.set_ylabel(r"Deviation from the points ($\%$)")
    bx.legend(loc="best", fontsize=6.5)
    ax.set_title(("dry O$_2$" if env == "dry" else "wet, 640 Torr H$_2$O") + f", {temp} " + DEGC, fontsize=8)
    bx.set_title(r"points of 30 nm and thicker", fontsize=8)
    fig.readout = [("This package, median |dev|", _median_abs(dev_pkg)),
                   ("SUPREM-IV, median |dev|", _median_abs(dev_sup)),
                   ("This package, largest |dev|", _median_abs([np.max(np.abs(dev_pkg))]) if len(dev_pkg) else "n/a"),
                   ("Points ≥ 30 nm", f"{len(dev_pkg)} of {len(pts)}")]


def _massoud_panel(fig, ax, bx, ref, temp):
    m = ref.massoud1987_points()
    pts = np.array(m["points"][temp], dtype=float)
    x0 = m["x0_A"] * A_TO_UM
    ts, xs = (np.asarray(v) for v in ref.suprem4gs_curves("massoud1987_dry")[temp])
    t_end = float(pts[-1, 0]) * 1.04
    curves = {}
    for name, ls in (("massoud_1985", "-"), ("none", DASHED)):
        t, x = simulate_isothermal(t_end, float(temp), "dry", x_init_um=x0, thin_set=name, n_pts=1000)
        curves[name] = (t, x)
        ax.plot(t, x / A_TO_UM, color=SET_COLOR[name], ls=ls,
                label=ps.setname(name) + (" (Deal-Grove only)" if name == "none" else ""))
    ax.plot(np.r_[0.0, ts], np.r_[m["x0_A"], xs / A_TO_UM], label=ref.SUPREM_LABEL, **SUPREM_STYLE)
    ax.plot(pts[:, 0], pts[:, 1], color="black", marker="o", label="Massoud and Plummer 1987", **ps.DATA_MARKER)
    ax.set_xlim(0.0, t_end)
    ax.set_ylim(0.0, None)
    ax.set_ylabel(r"Oxide thickness $x_\mathrm{ox}$ (" + ANG + ")")
    bx.axhline(0.0, color=PALETTE[5], lw=ps.LW_THIN, ls=DOTTED)
    worst = {}
    for name, ls in (("massoud_1985", "-"), ("none", DASHED)):
        t, x = curves[name]
        dev = np.interp(pts[:, 0], t, x) / A_TO_UM / pts[:, 1] - 1.0
        worst[name] = dev[np.argmax(np.abs(dev))]
        bx.plot(pts[:, 0], 100 * dev, color=SET_COLOR[name], ls=ls, marker="o", ms=3, label=ps.setname(name))
    dev_sup = np.interp(pts[:, 0], ts, xs) / A_TO_UM / pts[:, 1] - 1.0
    worst["suprem"] = dev_sup[np.argmax(np.abs(dev_sup))]
    bx.plot(pts[:, 0], 100 * dev_sup, label=ref.SUPREM_LABEL, **{**SUPREM_STYLE, "marker": ".", "ms": 3.0})
    bx.set_xlim(0.0, t_end)
    bx.set_ylabel(r"Deviation from the points ($\%$)")
    bx.legend(loc="best", fontsize=6.5)
    ax.set_title(f"dry O$_2$, {temp} " + DEGC + ", (100), 1 atm, 12.5 $\\mathrm{\\AA}$ start", fontsize=8)
    bx.set_title(r"points eye-read, $\pm 5\ \mathrm{\AA}$", fontsize=8)
    fig.readout = [("massoud_1985, worst dev", _pct(worst["massoud_1985"])),
                   ("Deal-Grove only, worst dev", _pct(worst["none"])),
                   ("SUPREM-IV, worst dev", _pct(worst["suprem"])), ("Points", str(len(pts)))]


def _grid_panel(fig, ax, bx, ref, env, temp, thin_set, dg_set):
    ts, xs = (np.asarray(v) for v in ref.suprem4gs_curves(f"grid100_{env}")[temp])
    kw = dict(dg_set=dg_set, thin_set=thin_set if env == "dry" else "none")
    t, x = simulate_isothermal(float(ts[-1]), float(temp), env, n_pts=300, **kw)
    t, x = t[1:], x[1:]
    ax.plot(t, x * 1e3, color=PALETTE[0],
            label=f"this package, {ps.setname(dg_set)}" + (f", thin {ps.setname(thin_set)}" if env == "dry" else ""))
    ax.plot(ts, xs * 1e3, label=ref.SUPREM_LABEL, **SUPREM_STYLE)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_ylabel(r"Oxide thickness $x_\mathrm{ox}$ (nm)")
    ratio_t = np.interp(ts, t, x) / xs
    band = np.where(xs < GRID_BAND[0][0], GRID_BAND[0][1], GRID_BAND[1][1])
    bx.fill_between(ts, 1.0 - band, 1.0 + band, color=ps.tint(PALETTE[5], 0.15), lw=0)
    bx.axhline(1.0, color=PALETTE[5], lw=ps.LW_THIN, ls=DOTTED)
    bx.plot(ts, ratio_t, color=PALETTE[0], marker="o", ms=3)
    bx.set_xscale("log")
    bx.set_ylabel(r"$x_\mathrm{ox}$ ratio, package / SUPREM-IV")
    ax.set_title(("dry O$_2$" if env == "dry" else "wet (H$_2$O)") + f", {temp} " + DEGC + ", (100), 1 atm, bare start",
                 fontsize=8)
    bx.set_title(r"shaded: $\pm 30\ \%$ below 30 nm, $\pm 15\ \%$ above", fontsize=8)
    k = (ts >= 30.0) & (ts <= 240.0)                     # the recipe times of fig15 (30 to 240 min)
    fig.readout = [("Median ratio, 30–240 min", f"{np.median(ratio_t[k]):.3f}"),
                   ("Ratio range, 30–240 min", f"{ratio_t[k].min():.3f} – {ratio_t[k].max():.3f}"),
                   (f"This package, {ts[-1]:g} min", f"{x[-1] * 1e3:.1f} nm"),
                   (f"SUPREM-IV, {ts[-1]:g} min", f"{xs[-1] * 1e3:.1f} nm")]


@_styled
def oed_enhancement(species="phosphorus", minutes=60.0, thin_set="icf_massoud"):
    """Oxidation-enhanced (or retarded) diffusion under a dry oxide: time-averaged supersaturation (AM82 eq 5a) and
    diffusivity ratio (eq 17) against oxidation time, with AM82 Table I. Each species has the one temperature AM82
    measured it at (Table III); a thin set the package refuses there (massoud_1985* above 1000 C) is refused."""
    from matplotlib.ticker import ScalarFormatter

    from . import oed

    sp = str(species).lower()
    if sp not in OED_TEMP_C:
        raise ValueError(f"unknown species {species!r}; accepted: {', '.join(OED_SPECIES)}")
    temp, t_end = OED_TEMP_C[sp], float(minutes)
    if not t_end > 0:
        raise ValueError(f"oxidation time must be positive; got {minutes} min")
    rows = [r for r in oed.TABLE_I[(sp, temp)] if r[0] <= t_end]
    t_grid = np.unique(np.r_[np.linspace(min(2.0, t_end), t_end, 10), [r[0] for r in rows], t_end])
    s_cur = np.array([oed.average_supersaturation(t, temp, thin_set=thin_set) for t in t_grid])
    d_cur = np.array([oed.average_enhancement(sp, t, temp, thin_set=thin_set) for t in t_grid])
    fig, axes = _figure(1, 2, figsize=(ps.DOUBLE, 2.9))
    ax, bx = axes[0]
    color = SET_COLOR.get(thin_set, PALETTE[0])
    ax.plot(t_grid, s_cur, color=color, label="this package, thin set " + ps.setname(thin_set))
    bx.plot(t_grid, d_cur, color=color, label="this package, thin set " + ps.setname(thin_set))
    if rows:
        tab = np.array(rows, dtype=float)
        ax.plot(tab[:, 0], tab[:, 2], color="black", marker="o", label="AM82 Table I", **ps.DATA_MARKER)
        bx.plot(tab[:, 0], tab[:, 1], color="black", marker="o", label="AM82 Table I", **ps.DATA_MARKER)
    bx.axhline(1.0, color=PALETTE[5], lw=ps.LW_THIN, ls=DOTTED)
    bx.set_yscale("log")
    for axis in (bx.yaxis.set_major_formatter, bx.yaxis.set_minor_formatter):
        axis(ScalarFormatter())
    bx.margins(y=0.08)
    for a, letter in ((ax, "a"), (bx, "b")):
        a.set_xlim(0.0, t_end * 1.03)
        a.set_xlabel(r"Oxidation time $t$ (min)")
        a.legend(loc="upper right", fontsize=6.5)
        ps.panel_label(a, letter, y=0.12)          # lower left: the curves start at the top left
    ax.set_ylim(0.0, None)
    ax.set_ylabel(r"Supersaturation $\langle C_I\rangle/C_I^*$")
    bx.set_ylabel(r"Diffusivity ratio $\langle D_A\rangle/D_A^*$")
    ax.set_title(f"{sp}, {temp:g} " + DEGC + ", dry O$_2$", fontsize=8)
    bx.set_title("diffusivity of " + sp + " (retarded below 1)", fontsize=8)
    fig.tight_layout()
    fig.readout = [(f"Mean supersaturation, {t_end:g} min", f"{s_cur[-1]:.2f}"),
                   (f"Diffusivity ratio, {t_end:g} min", f"{d_cur[-1]:.2f}")]
    if rows:
        k = int(np.argmin(np.abs(t_grid - rows[-1][0])))
        fig.readout += [(f"Supersaturation vs Table I, {rows[-1][0]:g} min", _pct(s_cur[k] / rows[-1][2] - 1.0)),
                        (f"Diffusivity vs Table I, {rows[-1][0]:g} min", _pct(d_cur[k] / rows[-1][1] - 1.0))]
    fig.curve = (t_grid, s_cur, d_cur)
    return fig


FUNCTIONS = ("growth_curve", "compare_sets", "thin_regime", "recipe_profile", "cpk_vs_sigma", "measured_comparison",
             "oed_enhancement")
