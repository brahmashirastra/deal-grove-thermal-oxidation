"""Views of the live page (site/): each function takes plain control values and returns one JSON-ready dictionary of
curves, points and tables (format: `viewkit`). No plotting library, so the page needs numpy and scipy only; the
notebooks keep the figures of `interactive`. Every number comes from the package with the parameter set
named in the view, and tests/test_views.py holds the two modules to the same values.

    from oxidation_kinetics import views
    views.growth(ambient="wet", temp_c=1000, minutes=120)["result"]
"""
from __future__ import annotations

import math
import warnings

import numpy as np

from . import examples, oed
from . import reference as ref
from . import viewkit as vk
from .capability import VariationModel, capability, monte_carlo, recipe_monte_carlo
from .errors import RefusalError
from .interactive import (
    DG1965_WET_ATM,
    DG1965_X_INIT_UM,
    EXAMPLE_RECIPE,
    MIN_DEV_UM,
    OED_SPECIES,
    OED_TEMP_C,
    example_recipe_variant,
)
from .kinetics import A_TO_UM, SI_CONSUMED_FRACTION, dg_thickness_analytic, rate_constants
from .parameter_sets import REGISTRY
from .recipe_io import load_recipe, recipe_segments, run_recipe
from .thin import THIN_SETS, dry_dg_set_for, massoud_delta_rate, simulate_isothermal

view = vk.make_view(RefusalError, ValueError)
AMBIENTS = ("wet", "dry")
AMBIENT_TEXT = {"wet": "H₂O", "dry": "dry O₂", "inert": "inert"}
ORIENTATIONS = ("111", "100", "110")
DG_SETS = tuple(dict.fromkeys([*REGISTRY["oxidation.dg.wet"], *REGISTRY["oxidation.dg.dry"]]))
SOURCE_TEXT = {"icf": "Plummer and Griffin 2023, Table 6-1", "pdg2000": "Plummer, Deal and Griffin 2000, Table 6.2",
               "pdg2000_h2o": "Plummer, Deal and Griffin 2000, Table 6.2 (H₂O)",
               "pdg2000_wet_o2": "Plummer, Deal and Griffin 2000, Table 6.2 (wet O₂, 95 °C bubbler)",
               "massoud_1985": "Massoud, Plummer and Irene 1985, Tables I and III",
               "massoud_1985_fit": "Massoud, Plummer and Irene 1985, Arrhenius fits",
               "icf_massoud": "Massoud 1985 *C*_{2} on the Plummer and Griffin 2023 rates"}
DG_DATA = "Data: Deal and Grove, J. Appl. Phys. 36 (1965) 3770, Figs. 1 and 2."
SUPREM = "SUPREM-IV.GS"
MASSOUD_KEYS = {t: f"massoud-{t}" for t in ref.massoud1987_points()["points"]}
DATASETS = tuple([f"{e}-{t}" for e in ("dry", "wet") for t in sorted(ref.dg1965_points()[e])] + list(MASSOUD_KEYS.values()))


def _rates_set(ambient, dg_set, thin_set):
    return dry_dg_set_for(thin_set, dg_set) if ambient == "dry" else dg_set


def _curve(ambient, temp, orientation, pressure, x0, dg_set, thin_set):
    """Thickness (um) as a function of time (min) for any array of times."""
    if ambient == "wet" or thin_set == "none":
        B, _, A = rate_constants(float(temp), ambient, orientation, pressure, dg_set)
        return lambda t: dg_thickness_analytic(np.asarray(t, dtype=float), float(B), float(A), x0)

    def run(t):
        t = np.asarray(t, dtype=float)
        ts, xs = simulate_isothermal(float(t.max()), float(temp), ambient, orientation=orientation,
                                     pressure_atm=pressure, x_init_um=x0, thin_set=thin_set, dg_set=dg_set, n_pts=1500)
        return np.interp(t, ts, xs)
    return run


def _validation_pressure(ambient, dg_set):
    """Oxidant pressure of the 1965 runs. The wet O2 set already describes the bubbler gas, so it stays at 1 atm."""
    return DG1965_WET_ATM if ambient == "wet" and dg_set != "pdg2000_wet_o2" else 1.0


def _suprem_at(t, curve):
    """SUPREM-IV.GS thickness (um) at times t, log-log interpolated; NaN more than 2 % outside the run (its first and
    last output times are the measured ones, rounded)."""
    ts, xs = (np.asarray(v, dtype=float) for v in curve)
    t = np.asarray(t, dtype=float)
    out = np.exp(np.interp(np.log(t), np.log(ts), np.log(xs)))
    return np.where((t >= 0.98 * ts[0]) & (t <= 1.02 * ts[-1]), out, np.nan)


def _finite(v):
    v = np.asarray(v, dtype=float)
    return v[np.isfinite(v)]


# --------------------------------------------------------------------------------------------------------- growth
@view
def growth(ambient="wet", orientation="111", temp_c=1000.0, minutes=120.0, pressure_atm=round(DG1965_WET_ATM, 4),
           initial_oxide_nm=0.0, dg_set="icf", thin_set="none", show_suprem=True, show_measured=True):
    """Oxide thickness against time, with Deal and Grove's 1965 points, SUPREM-IV.GS and the deviation from each point
    whenever the conditions are those of the 1965 runs ((111); dry 1 atm from 23 nm; wet 640 Torr H2O from bare Si)."""
    amb = vk.choice("ambient", ambient, AMBIENTS)
    vk.choice("orientation", orientation, ORIENTATIONS)
    temp = vk.number("temperature", temp_c, 700, 1200, "°C")
    t_end = vk.number("time", minutes, 0.1, 1e5, "min")
    p = vk.number("pressure", pressure_atm, 0.01, 25, "atm")
    x0 = vk.number("initial oxide", initial_oxide_nm, 0, 2000, "nm") * 1e-3
    thin = thin_set if amb == "dry" else "none"
    p_ref = _validation_pressure(amb, dg_set)
    p = p_ref if abs(p - p_ref) < 5e-4 else p
    same = orientation == "111" and p == p_ref and abs(x0 - DG1965_X_INIT_UM[amb]) < 1e-6
    selected = _curve(amb, temp, orientation, p, x0, dg_set, thin)
    x_end = float(selected([t_end])[-1])
    rates = _rates_set(amb, dg_set, thin)
    B, BA, A = (float(v) for v in rate_constants(temp, amb, orientation, p, rates))
    rate = B / (2.0 * x_end + A) + (float(massoud_delta_rate(x_end, temp, orientation)) if thin != "none" else 0.0)

    pts, sup = ref.dg1965_points()[amb], ref.suprem4gs_curves(f"dg1965_{amb}")
    x_lo, x_hi = (1.0, 1e3) if amb == "wet" else (10.0, 1e4)
    x_lo, x_hi = min(x_lo, 10.0 ** math.floor(math.log10(t_end))), max(x_hi, 10.0 ** math.ceil(math.log10(t_end)))
    t = np.geomspace(x_lo, x_hi, 160)
    ser, dev_all, dev_here, sup_all, sup_here, sub = [], [], [], [], [], []
    here = [k for k in pts if abs(k - temp) < 1e-9]

    def shade(temperature):                               # README Figure 13: cold is sky blue, hot is magenta
        return vk.ramp(0.3 + 0.7 * min(max((temperature - min(pts)) / (max(pts) - min(pts)), 0.0), 1.0))
    for k in sorted(pts):
        if k in here:
            continue
        try:
            f = _curve(amb, k, orientation, p, x0, dg_set, thin)
            ser.append(vk.line(t, f(t) * 1e3, "faint", tag=f"{k:g}", color=shade(k)))
        except (RefusalError, ValueError):
            f = None
        if same and show_measured:
            a = np.asarray(pts[k], dtype=float)
            ser.append(vk.points(a[:, 0], a[:, 1] * 1e3, "measured_other", color=shade(k)))
            if f is not None:
                d = 100.0 * (f(a[:, 0]) / a[:, 1] - 1.0)
                sub.append(vk.points(a[:, 0], d, "measured_other", color=shade(k)))
                keep = a[:, 1] >= MIN_DEV_UM
                dev_all += list(d[keep])
                sup_all += list(100.0 * (_suprem_at(a[keep, 0], sup[k]) / a[keep, 1] - 1.0))
    ser.append(vk.line(t, selected(t) * 1e3, "model", f"This package, {temp:g} °C", tag=f"{temp:g}", color=shade(temp)))
    if same and show_suprem:
        for i, k in enumerate(sorted(sup)):
            ser.append(vk.line(sup[k][0], np.asarray(sup[k][1]) * 1e3, "suprem", SUPREM if i == 0 else None))
    n_here = 0
    if same and show_measured and here:
        a = np.asarray(pts[here[0]], dtype=float)
        n_here = len(a)
        d = 100.0 * (selected(a[:, 0]) / a[:, 1] - 1.0)
        ser.append(vk.points(a[:, 0], a[:, 1] * 1e3, "measured", color=shade(temp)))
        sub.append(vk.points(a[:, 0], d, "model", f"{temp:g} °C", color=shade(temp)))
        keep = a[:, 1] >= MIN_DEV_UM
        dev_here = list(d[keep])
        sup_here = list(100.0 * (_suprem_at(a[keep, 0], sup[here[0]]) / a[keep, 1] - 1.0))
    if same and show_measured:
        ser[-1 if here else 1]["label"] = "Deal and Grove 1965"
    y_lo = 10.0 if x_end * 1e3 >= 10 else 10.0 ** math.floor(math.log10(max(x_end * 1e3, 1e-3)))
    y_hi = max(4000.0, x_end * 1e3 * 1.3)
    if not same:
        cond = "1 atm O₂, 23 nm initial oxide" if amb == "dry" else "0.842 atm H₂O, bare silicon"
        note = f"Comparison hidden: the 1965 data are (111) silicon at {cond}."
    elif here:
        note = f"Filled: {temp:g} °C ({n_here} points). Open: other temperatures."
    else:
        note = f"No measurements at {temp:g} °C. Open: other temperatures."
    main_note = None if same and show_measured else (note if not same else None)
    lim = max(20.0, 10.0 * math.ceil(max([abs(v) for s in sub for v in s["y"] if v is not None] or [0]) / 10.0))
    gas = f"{AMBIENT_TEXT[amb]}, ({orientation}) silicon"
    out = {
        "title": f"Oxide thickness against time, {gas}",
        "plots": [
            vk.plot(f"Oxide thickness against time, {gas}", vk.axis("Time (min)", x_lo, x_hi, "log"),
                    vk.axis("Oxide thickness (nm)", y_lo, y_hi, "log"), ser,
                    mark={"x": t_end, "y": x_end * 1e3, "text": None}, note=main_note)] + ([
            vk.plot("Deviation of the model from each measurement", vk.axis("Time (min)", x_lo, x_hi, "log"),
                    vk.axis("Deviation (%)", -lim, lim), sub, size="sub", note=note, hlines=[{"at": 0.0}])] if same and show_measured else []),
        "result": {"value": vk.num(x_end * 1e3, 1), "unit": "nm", "label": "Result"},
        "tables": [
            vk.rows("Result", ("Growth rate", vk.sig(rate * 1e3), "nm/min"),
                    ("Silicon consumed", vk.num((x_end - x0) * SI_CONSUMED_FRACTION * 1e3, 1), "nm"),
                    ("*x* / √(*Bt*)", vk.num(100.0 * x_end / math.sqrt(B * t_end + x0 * x0), 0), "%")),
            vk.rows("Rate constants", ("*B*", vk.sci(B), "µm²/min"), ("*B*/*A*", vk.sci(BA), "µm/min"),
                    ("*A*", vk.num(A, 3), "µm"))],
        "validity": [_validity(amb, dg_set, thin)],
        "sources": [f"Rates: {SOURCE_TEXT[rates]}." + (f" Thin-oxide term: {SOURCE_TEXT[thin]}." if thin != "none" else ""),
                    DG_DATA]}
    if same and show_measured:
        out["tables"].append(vk.grid("Agreement with 1965 data", ["Median |dev.|, %", "Package", "SUPREM"], [
            ["This temperature", vk.num(vk.median_abs(dev_here)), vk.num(vk.median_abs(_finite(sup_here)))],
            ["All, ≥ 30 nm", vk.num(vk.median_abs(dev_all + dev_here)), vk.num(vk.median_abs(_finite(sup_all + sup_here)))]]))
    return out


def _validity(amb, dg_set, thin):
    if thin in ("massoud_1985", "massoud_1985_fit"):
        return "Thin-oxide term measured at 800 to 1000 °C and 1 atm; other conditions are refused."
    if thin == "icf_massoud":
        return "Thin-oxide term at 1 atm only. It combines two sources: Massoud's fast-start term and the 2023 table's rates."
    lo = REGISTRY[f"oxidation.dg.{amb}"].get(dg_set, {}).get("valid_min_c")
    text = "Rates are measured from 700 to 1200 °C; other temperatures are refused."
    if lo:
        text += f" The {dg_set} H₂O table starts at {lo:g} °C, so lower temperatures are an extrapolation."
    if amb == "dry":
        text += " Without the thin-oxide term, dry oxide below about 25 nm comes out too thin."
    return text


# ----------------------------------------------------------------------------------------------------- thin oxide
@view
def thin_oxide(temp_c=900.0, minutes=150.0, thin_set="massoud_1985", initial_oxide_nm=1.25, show_measured=True):
    """The first nanometres of dry growth with and without Massoud's extra term, the two growth-rate terms, and the
    points of Massoud and Plummer 1987 at 800, 900 and 1000 C."""
    temp = vk.number("temperature", temp_c, 700, 1200, "°C")
    t_end = vk.number("time", minutes, 1, 1000, "min")
    vk.choice("thin set", thin_set, [s for s in THIN_SETS if s != "none"])
    x0 = vk.number("initial oxide", initial_oxide_nm, 0, 20, "nm") * 1e-3
    m = ref.massoud1987_points()
    t, x = simulate_isothermal(t_end, temp, "dry", x_init_um=x0, thin_set=thin_set, n_pts=241)
    dg = dry_dg_set_for(thin_set)
    B, _, A = (float(v) for v in rate_constants(temp, "dry", dg_set=dg))
    x_dg = dg_thickness_analytic(t, B, A, x_init_um=x0)
    xs = np.linspace(x0, max(float(x[-1]), x0 + 1e-4), 161)
    r_dg, r_c2 = B / (2.0 * xs + A) * 1e3, massoud_delta_rate(xs, temp, "100") * 1e3
    ser = [vk.line(t, x_dg * 1e3, "reference", "Same rates without the thin term"),
           vk.line(t, x * 1e3, "model", "This package")]
    key = next((k for k in m["points"] if abs(k - temp) < 1e-9), None)
    dev, table = [], None
    if key is not None and show_measured and abs(x0 * 1e3 - m["x0_A"] / 10) < 1e-6:
        a = np.asarray(m["points"][key], dtype=float)
        a = a[a[:, 0] <= t_end]
        ser.append(vk.points(a[:, 0], a[:, 1] / 10.0, "measured", "Massoud and Plummer 1987"))
        if len(a):
            sc = ref.suprem4gs_curves("massoud1987_dry")[key]
            ser.insert(2, vk.line(sc[0], np.asarray(sc[1]) * 1e3, "suprem", SUPREM))
            meas = a[:, 1] * A_TO_UM
            dev = 100.0 * (np.interp(a[:, 0], t, x) / meas - 1.0)
            table = vk.grid("Agreement with 1987 data", ["Deviation, %", "Median", "Worst"], [
                ["This package", vk.num(vk.median_abs(dev)), vk.num(vk.largest(dev), 1, True)],
                ["Without the term", *_two(100.0 * (np.interp(a[:, 0], t, x_dg) / meas - 1.0))],
                ["SUPREM", *_two(100.0 * (np.interp(a[:, 0], *map(np.asarray, sc)) / meas - 1.0))]])
        note = "Points read by eye from Fig. 5, ±0.5 nm. (100) silicon, 1 atm, from 1.25 nm."
    else:
        note = "The 1987 points are at 800, 900 and 1000 °C from a 1.25 nm initial oxide; they are hidden at other conditions."
    top = float(np.max(x)) * 1e3
    tables = [vk.rows("Result", ("Without the thin term", vk.num(float(x_dg[-1]) * 1e3, 2), "nm"),
                      ("Added by the term", vk.num(float(x[-1] - x_dg[-1]) * 1e3, 2, True), "nm"),
                      ("Term at the start", vk.sig(float(r_c2[0])), "nm/min"),
                      ("Term at the end", vk.sig(float(r_c2[-1])), "nm/min"))]
    if table:
        tables.append(table)
    return {"title": f"Thin dry oxide, {temp:g} °C, (100) silicon", "plots": [
                vk.plot(f"Thin dry oxide against time, {temp:g} °C, (100) silicon", vk.axis("Time (min)", 0, t_end),
                        vk.axis("Oxide thickness (nm)", 0, top * 1.08), ser, note=note,
                        mark={"x": t_end, "y": float(x[-1]) * 1e3, "text": None}),
                vk.plot("Growth rate against thickness", vk.axis("Oxide thickness (nm)", x0 * 1e3, float(xs[-1]) * 1e3),
                        vk.axis("Growth rate (nm/min)", 0, float(np.max(r_dg + r_c2)) * 1.08),
                        [vk.line(xs * 1e3, r_dg, "reference", "*B* / (2*x* + *A*)"),
                         vk.line(xs * 1e3, r_c2, "c2", "*C*_{2} exp(−*x*/*L*_{2})"),
                         vk.line(xs * 1e3, r_dg + r_c2, "model", "Total")], size="sub")],
            "result": {"value": vk.num(float(x[-1]) * 1e3, 2), "unit": "nm", "label": "Result"}, "tables": tables,
            "validity": [_validity("dry", dg, thin_set)],
            "sources": [f"Set {thin_set}: {SOURCE_TEXT[thin_set]}.",
                        "Data: Massoud and Plummer, J. Appl. Phys. 62 (1987) 3416, Fig. 5."]}


def _two(dev):
    return vk.num(vk.median_abs(dev)), vk.num(vk.largest(dev), 1, True)


# -------------------------------------------------------------------------------------------------- parameter sets
@view
def parameter_sets(ambient="dry", temp_c=1000.0, minutes=30.0, orientation="100"):
    """Every registered parameter set of one ambient at the same conditions, from bare silicon at 1 atm."""
    amb = vk.choice("ambient", ambient, AMBIENTS)
    temp = vk.number("temperature", temp_c, 700, 1200, "°C")
    t_end = vk.number("time", minutes, 1, 5000, "min")
    vk.choice("orientation", orientation, ORIENTATIONS)
    if amb == "wet":
        runs = [(s, dict(thin_set="none", dg_set=s), s) for s in REGISTRY["oxidation.dg.wet"]]
    else:
        runs = [(s, dict(thin_set="none", dg_set=s), s) for s in REGISTRY["oxidation.dg.dry"]]
        runs += [(s + " (thin)", dict(thin_set=s), s) for s in THIN_SETS if s != "none"]
    ser, body, finals, refused = [], [], {}, []
    for (name, kw, src), role in zip(runs, ("model", "c1", "c2", "c3", "c4")):
        try:
            t, x = simulate_isothermal(t_end, temp, amb, orientation=orientation, n_pts=161, **kw)
        except (RefusalError, ValueError) as exc:
            refused.append(f"{name}: {exc}")
            body.append([name, "refused", "n/a"])
            continue
        finals[name] = float(x[-1]) * 1e3
        ser.append(vk.line(t, x * 1e3, role, name))
        body.append([name, vk.num(finals[name], 1), ""])
    if not finals:
        raise RefusalError("; ".join(refused))
    base = finals.get("icf") or next(iter(finals.values()))
    for r in body:
        if r[0] in finals:
            r[2] = vk.num(100.0 * (finals[r[0]] / base - 1.0), 1, True)
    lo, hi = min(finals.values()), max(finals.values())
    gas = f"{AMBIENT_TEXT[amb]}, {temp:g} °C, ({orientation}) silicon"
    return {"title": f"Parameter sets compared, {gas}", "plots": [
                vk.plot(f"Oxide thickness against time by parameter set, {gas}", vk.axis("Time (min)", 0, t_end),
                        vk.axis("Oxide thickness (nm)", 0, hi * 1.08), ser,
                        note="Every curve starts from bare silicon at 1 atm. Sets are never mixed.")],
            "result": {"value": vk.num(hi - lo, 1), "unit": "nm", "label": "Spread between sets"},
            "tables": [vk.grid(f"Thickness at {t_end:g} min", ["Set", "nm", "vs icf, %"], body)],
            "validity": ["A set refuses conditions its source did not measure."] + refused,
            "sources": [f"{s}: {SOURCE_TEXT[s]}." for s in dict.fromkeys(r[2] for r in runs)]}


# ------------------------------------------------------------------------------------------- recipe and capability
@view
def recipe(soak_temp_c=1000.0, soak_min=150.0, thin_set="icf_massoud"):
    """Temperature and thickness through examples/example_wet_1000C.yaml with its soak changed."""
    res = run_recipe(example_recipe_variant(vk.number("soak temperature", soak_temp_c, 700, 1200, "°C"),
                                            vk.number("soak time", soak_min, 1, 5000, "min"), thin_set))
    arr, sets = res["arrays"], res["provenance"]["parameter_sets"]
    t, temp, x = (np.asarray(arr[k], dtype=float) for k in ("t_min", "temp_c", "x_um"))
    bands, body, t0 = [], [], 0.0
    for i, s in enumerate(res["segments"], 1):
        t1 = t0 + s["duration_min"]
        x1 = float(np.interp(t1, t, x)) * 1e3
        x0 = float(np.interp(t0, t, x)) * 1e3
        bands.append({"from": t0, "to": t1, "label": AMBIENT_TEXT[s["ambient"]]})
        body.append([str(i), AMBIENT_TEXT[s["ambient"]], vk.num(s["duration_min"], 0), vk.num(x1 - x0, 1), vk.num(x1, 1)])
        t0 = t1
    n = max(1, len(t) // 500)
    end = float(t[-1])
    return {"title": "Furnace recipe, step by step", "plots": [
                vk.plot("Oxide thickness through the recipe", vk.axis("Time (min)", 0, end),
                        vk.axis("Oxide thickness (nm)", 0, float(x.max()) * 1e3 * 1.08),
                        [vk.line(np.r_[t[::n], end], np.r_[x[::n], x[-1]] * 1e3, "model", "This package")], bands=bands),
                vk.plot("Furnace temperature", vk.axis("Time (min)", 0, end),
                        vk.axis("Temperature (°C)", 50.0 * math.floor(temp.min() / 50 - 0.5), 50.0 * math.ceil(temp.max() / 50 + 0.5)),
                        [vk.line(np.r_[t[::n], end], np.r_[temp[::n], temp[-1]], "reference", "Set point")], size="sub", bands=bands)],
            "result": {"value": vk.num(res["final_um"] * 1e3, 1), "unit": "nm", "label": "Final thickness"},
            "tables": [vk.rows("Final thickness", ("Recipe length", vk.num(end, 0), "min")),
                       vk.grid("Steps", ["Step", "Gas", "min", "Grown, nm", "Total, nm"], body)],
            "notes": list(res["warnings"]),
            "validity": ["Each step uses the rates of its own gas; nothing grows in an inert step."],
            "sources": [f"Recipe: examples/{EXAMPLE_RECIPE}.",
                        f"Dry steps: set {sets['oxidation.thin']['name']}. Wet steps: set {sets['oxidation.dg.wet']['name']}."]}


@view
def process_capability(sigma_temp_c=1.5, sigma_pressure_pct=1.0, n=5000, seed=1):
    """Monte Carlo thickness spread of the whole recipe and of the soak alone under furnace noise."""
    n = int(vk.number("Monte Carlo runs", n, 100, 50000))
    raw = load_recipe(examples.path(EXAMPLE_RECIPE))
    segs = recipe_segments(raw)
    soak = next(s for s in segs if s.ambient == "wet")
    var = VariationModel(sigma_temp_c=vk.number("temperature spread", sigma_temp_c, 0, 10, "°C"),
                         sigma_pressure_frac=vk.number("pressure spread", sigma_pressure_pct, 0, 10, "%") / 100.0)
    nom_a = run_recipe(raw)["final_um"]
    B, _, A = rate_constants(soak.temp_start_c, "wet")
    nom_b = float(dg_thickness_analytic(soak.duration_min, B, A))
    sa = recipe_monte_carlo(n, soak.duration_min, soak.temp_start_c, variation=var, segments=segs,
                            rng=np.random.default_rng(int(seed)))
    sb = monte_carlo(n, soak.duration_min, soak.temp_start_c, "wet", variation=var,
                     rng=np.random.default_rng(int(seed) + 1))
    ca, cb = capability(sa, nom_a, 0.02), capability(sb, nom_b, 0.025)
    edges, plots, top = np.linspace(-6.0, 6.0, 61), [], 0.0
    for name, s, nom, tol, role in (("Whole recipe", sa, nom_a, 2.0, "model"), ("Soak alone", sb, nom_b, 2.5, "c1")):
        h = np.histogram(100.0 * (np.asarray(s) / nom - 1.0), bins=edges)[0] / n * 100.0
        top = max(top, float(h.max()))
        plots.append(vk.plot(f"{name}: thickness against its {vk.num(nom * 1e3, 1)} nm target", vk.axis("Deviation from target (%)", -6, 6),
                             vk.axis("Share of runs (%)", 0, 1), [vk.bars(edges, h, role, name)], size="sub",
                             vlines=[{"at": -tol, "label": f"−{tol:g} %"}, {"at": tol, "label": f"+{tol:g} %"}]))
    for q in plots:
        q["y"]["max"] = top * 1.12
    sd = [100.0 * c["sigma"] / nom for c, nom in ((ca, nom_a), (cb, nom_b))]
    return {"title": "Process capability of the example recipe", "plots": plots,
            "result": {"value": vk.num(ca["cpk"], 2), "unit": "*C*_{pk}, whole recipe", "label": "Result"},
            "tables": [vk.grid("Capability", ["", "Recipe", "Soak"], [
                ["*C*_{pk}", vk.num(ca["cpk"], 2), vk.num(cb["cpk"], 2)],
                ["Target, nm", vk.num(nom_a * 1e3, 1), vk.num(nom_b * 1e3, 1)],
                ["Spread *σ*, %", vk.num(sd[0], 2), vk.num(sd[1], 2)],
                ["Spec limits, %", "±2.0", "±2.5"]])],
            "validity": ["The noise levels and spec limits are assumptions, not fab data (DECISIONS.md D-11)."],
            "sources": [f"Recipe: examples/{EXAMPLE_RECIPE}. {n} runs, seed {int(seed)}."]}


# ------------------------------------------------------------------------------------------------------------ OED
@view
def oxidation_enhanced_diffusion(species="phosphorus", minutes=60.0, thin_set="icf_massoud"):
    """Interstitial supersaturation and dopant diffusivity ratio under a growing dry oxide, against Table I of
    Antoniadis and Moskowitz 1982 (each species at the one temperature they measured)."""
    sp = vk.choice("species", species, OED_SPECIES)
    temp, t_end = OED_TEMP_C[sp], vk.number("oxidation time", minutes, 1, 300, "min")
    tab = np.array([r for r in oed.TABLE_I[(sp, temp)] if r[0] <= t_end], dtype=float).reshape(-1, len(oed.TABLE_I[(sp, temp)][0]))
    t = np.unique(np.r_[np.linspace(min(2.0, t_end), t_end, 12), tab[:, 0], t_end])
    s = np.array([oed.average_supersaturation(v, temp, thin_set=thin_set) for v in t])
    d = np.array([oed.average_enhancement(sp, v, temp, thin_set=thin_set) for v in t])
    at = [int(np.argmin(np.abs(t - v))) for v in tab[:, 0]]
    body = [[vk.num(r[0], 0), vk.num(r[2], 2), vk.num(s[k], 2), vk.num(r[1], 2), vk.num(d[k], 2)] for r, k in zip(tab, at)]
    top_s, top_d = max(float(s.max()), *(tab[:, 2] if len(tab) else [0])), max(float(d.max()), *(tab[:, 1] if len(tab) else [0]), 1.0)
    plots = [vk.plot(f"Interstitial supersaturation, {temp:g} °C, dry O₂", vk.axis("Oxidation time (min)", 0, t_end * 1.03),
                     vk.axis("Supersaturation", 0, top_s * 1.1),
                     [vk.line(t, s, "model", "This package"), vk.points(tab[:, 0], tab[:, 2], "measured", "Antoniadis and Moskowitz 1982")]),
             vk.plot(f"Diffusivity of {sp} relative to an inert anneal", vk.axis("Oxidation time (min)", 0, t_end * 1.03),
                     vk.axis("Diffusivity ratio", 0, top_d * 1.15),
                     [vk.line(t, d, "model", "This package"), vk.points(tab[:, 0], tab[:, 1], "measured", "Antoniadis and Moskowitz 1982")],
                     size="sub", hlines=[{"at": 1.0}], note="Below 1, oxidation slows the dopant down.")]
    tables = [vk.rows("Diffusivity ratio", ("Supersaturation", vk.num(s[-1], 2), ""), ("Temperature", vk.num(temp, 0), "°C"))]
    if len(tab):
        tables.append(vk.grid("Against Table I", ["min", "*S* 1982", "Package", "*D* 1982", "Package"], body))
    return {"title": f"Oxidation-enhanced diffusion, {sp}", "plots": plots,
            "result": {"value": vk.num(d[-1], 2), "unit": f"× inert, after {t_end:g} min", "label": "Diffusivity ratio"},
            "tables": tables,
            "validity": ["Each species is computed only at the temperature of its 1982 measurement."],
            "sources": ["Model and data: Antoniadis and Moskowitz, J. Appl. Phys. 53 (1982) 6788, eqs 5a and 17, Table I.",
                        f"Oxide growth: set {thin_set}, {SOURCE_TEXT.get(thin_set, 'no thin-oxide term')}."]}


# ----------------------------------------------------------------------------------------------------- validation
def _dg_deviation(env, temp, name):
    """(points um, package dev %, SUPREM dev %) of one 1965 temperature."""
    a = np.asarray(ref.dg1965_points()[env][temp], dtype=float)
    f = _curve(env, temp, "111", _validation_pressure(env, name), DG1965_X_INIT_UM[env], name, "none")
    return a, 100.0 * (f(a[:, 0]) / a[:, 1] - 1.0), 100.0 * (_suprem_at(a[:, 0], ref.suprem4gs_curves(f"dg1965_{env}")[temp]) / a[:, 1] - 1.0), f


@view
def validation(dataset="wet-1000", dg_set="icf"):
    """Median and worst deviation from every published data set, and one of them point by point."""
    vk.choice("dataset", dataset, DATASETS)
    vk.choice("parameter set", dg_set, ("icf", "pdg2000"))
    names = {"dry": dg_set, "wet": "icf" if dg_set == "icf" else "pdg2000_h2o"}
    head = ["*T* (°C)", "*n*", "Package", "SUPREM", "Worst"]
    tables = []
    for env, title in (("dry", "Dry O₂, 1 atm, 23 nm initial oxide"), ("wet", "H₂O, 640 Torr, bare silicon")):
        body, every, every_s = [], [], []
        for temp in sorted(ref.dg1965_points()[env]):
            a, dev, sup, _ = _dg_deviation(env, temp, names[env])
            k = a[:, 1] >= MIN_DEV_UM
            dev, sup = dev[k], _finite(sup[k])
            every += list(dev)
            every_s += list(sup)
            body.append((f"{env}-{temp}", [f"{temp:g}", len(dev), vk.num(vk.median_abs(dev)), vk.num(vk.median_abs(sup)), vk.num(vk.largest(dev), 1, True)]))
        body.append((None, ["All", len(every), vk.num(vk.median_abs(every)), vk.num(vk.median_abs(every_s)), vk.num(vk.largest(every), 1, True)]))
        tables.append(vk.dataset_table(title, head, body))
    m, body, thin = ref.massoud1987_points(), [], {}
    x0 = m["x0_A"] * A_TO_UM
    for temp in sorted(m["points"]):
        a = np.asarray(m["points"][temp], dtype=float) * [1.0, A_TO_UM]
        f = _curve("dry", temp, "100", 1.0, x0, "icf", "massoud_1985")
        with warnings.catch_warnings():                  # the 1000 C run ends just past the fitted range; the note
            if dataset != MASSOUD_KEYS[temp]:            # belongs to that data set only
                warnings.simplefilter("ignore")
            dev = 100.0 * (f(a[:, 0]) / a[:, 1] - 1.0)
        sup = 100.0 * (np.interp(a[:, 0], *map(np.asarray, ref.suprem4gs_curves("massoud1987_dry")[temp])) / a[:, 1] - 1.0)
        thin[temp] = (a, dev, sup, f)
        body.append((MASSOUD_KEYS[temp], [f"{temp:g}", len(dev), vk.num(vk.median_abs(dev)), vk.num(vk.median_abs(sup)), vk.num(vk.largest(dev), 1, True)]))
    tables.append(vk.dataset_table("Thin dry oxide, Massoud and Plummer 1987", head, body))

    env, temp = dataset.split("-")
    temp = int(temp)
    if env == "massoud":
        a, dev, sup, f = thin[temp]
        end = float(a[-1, 0])
        t = np.linspace(end / 200, end, 200)
        sc = ref.suprem4gs_curves("massoud1987_dry")[temp]
        top = max(float(a[:, 1].max()), float(f(t)[-1])) * 1e3 * 1.08
        ax, ay = vk.axis("Time (min)", 0, end * 1.05), vk.axis("Oxide thickness (nm)", 0, top)
        title, sub = f"{temp} °C, dry O₂ at 1 atm, (100) silicon", "Set massoud_1985, from 1.25 nm. Points read by eye from Fig. 5, ±0.5 nm."
    else:
        a, dev, sup, f = _dg_deviation(env, temp, names[env])
        lo, hi = float(a[:, 0].min()), float(a[:, 0].max())
        x_lo, x_hi = 10.0 ** math.floor(math.log10(lo * 0.8)), 10.0 ** math.ceil(math.log10(hi * 1.05))
        y_lo, y_hi = 10.0 ** math.floor(math.log10(a[:, 1].min() * 800)), 10.0 ** math.ceil(math.log10(a[:, 1].max() * 1050))
        t = np.geomspace(x_lo, x_hi, 160)
        sc = ref.suprem4gs_curves(f"dg1965_{env}")[temp]
        ax, ay = vk.axis("Time (min)", x_lo, x_hi, "log"), vk.axis("Oxide thickness (nm)", y_lo, y_hi, "log")
        gas = "H₂O at 640 Torr" if env == "wet" else "dry O₂ at 1 atm"
        title, sub = f"{temp} °C, {gas}, (111) silicon", f"Set {names[env]}. Points digitised from Fig. {1 if env == 'wet' else 2} of the 1965 paper."
    pts = [[vk.num(r[0], 1), vk.num(r[1] * 1e3, 1), vk.num(r[1] * 1e3 * (1 + d / 100), 1), vk.num(d, 1, True),
            vk.num(r[1] * 1e3 * (1 + s / 100), 1), vk.num(s, 1, True)] for r, d, s in zip(a, dev, sup)]
    return {"title": title, "subtitle": sub,
            "lead": {"title": "Comparison with measurements", "text": "Absolute deviation from the measurement, in percent: median, and "
                     "the worst point with its sign. The 1965 rows count points of 30 nm or more."},
            "datasets": tables, "selected": dataset,
            "caveats": ["The icf and pdg2000 rates probably descend from the 1965 data, so agreement there is a consistency check, not "
                        "independent validation.", "SUPREM-IV.GS (1993) is another code, not a measurement. It ran with its own defaults at the same conditions."],
            "plots": [vk.plot(title, ax, ay, [vk.line(t, f(t) * 1e3, "model", "This package"), vk.line(sc[0], np.asarray(sc[1]) * 1e3, "suprem", SUPREM),
                                              vk.points(a[:, 0], a[:, 1] * 1e3, "measured", "Measured")])],
            "points": vk.grid("Point by point", ["*t* (min)", "Measured (nm)", "Package (nm)", "Dev. (%)", "SUPREM (nm)", "Dev. (%)"], pts),
            "sources": [DG_DATA, "Data: Massoud and Plummer, J. Appl. Phys. 62 (1987) 3416, Fig. 5."]}


VIEWS = ("growth", "thin_oxide", "parameter_sets", "recipe", "process_capability", "oxidation_enhanced_diffusion", "validation")
