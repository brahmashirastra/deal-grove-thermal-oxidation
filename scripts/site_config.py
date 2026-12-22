"""Texts, tabs and controls of this package's live page; scripts/make_site.py writes them to site/panels.json.

A tab names one function of ``oxidation_kinetics.views`` and its controls. ``layout`` is ``bench`` (conditions, plots,
values) or ``record`` (tables of data sets whose rows set the argument named by ``select``). Control kinds: ``select``
(options are [value, label]), ``check`` and ``number``; a number may have ``scale: log``, ``slider: False`` or
``integer: True``. ``when`` ({control, in}) shows a control only for some values of another; ``sets`` ({value:
{name: value}}) changes other controls with it; ``only`` ({control, map})
limits a select to the options that exist for the value of another control; ``group`` starts a section.
"""
from __future__ import annotations

from importlib.metadata import version

from oxidation_kinetics import interactive as ix
from oxidation_kinetics import views
from oxidation_kinetics.parameter_sets import REGISTRY
from oxidation_kinetics.thin import THIN_SETS

HOME = "https://brahmashirastra.github.io/"
REPO = "https://github.com/brahmashirastra/deal-grove-thermal-oxidation"


def number(name, label, value, lo, hi, step, unit="", **more):
    return {"kind": "number", "name": name, "label": label, "value": value, "min": lo, "max": hi, "step": step, "unit": unit, **more}


def select(name, label, value, options, **more):
    return {"kind": "select", "name": name, "label": label, "value": value,
            "options": [list(o) if isinstance(o, tuple) else [o, str(o)] for o in options], **more}


def check(name, label, value=True, **more):
    return {"kind": "check", "name": name, "label": label, "value": value, **more}


PAGE = {
    "name": "Thermal oxidation of silicon", "package": "oxidation_kinetics", "version": version("oxidation-kinetics-sim"),
    "author": "deal-grove-thermal-oxidation contributors", "repo": REPO, "download": "20 MB",
    "packages": ["numpy", "scipy", "pyyaml", "jsonschema"],
    "links": [{"label": "Ion implantation and diffusion", "href": HOME + "ion-implantation-ted-simulator/"},
              {"label": "Drift-diffusion device simulator", "href": HOME + "drift-diffusion-tcad/"}],
}

THIN_NAMES = {"massoud_1985": "massoud_1985 (measured rates)", "massoud_1985_fit": "massoud_1985_fit (fitted rates)",
              "icf_massoud": "icf_massoud (Massoud term, icf rates)", "none": "none (Deal-Grove only)"}
THIN = [(s, THIN_NAMES[s]) for s in THIN_SETS]
THIN_ON = [o for o in THIN if o[0] != "none"]
SETS = [("icf", "icf (Plummer and Griffin 2023)"), ("pdg2000", "pdg2000 (Plummer et al. 2000)")]
WET, DRY = {"control": "ambient", "in": ["wet"]}, {"control": "ambient", "in": ["dry"]}
GAS = [("wet", "H₂O (steam)"), ("dry", "Dry O₂")]
FACES = [(o, f"({o})") for o in views.ORIENTATIONS]

TABS = [
    {"id": "growth", "label": "Growth", "view": "growth", "layout": "bench",
     "reset": {"label": "Reset to 1965 conditions", "keep": ["ambient"]}, "controls": [
         select("ambient", "Ambient", "wet", GAS, group="Conditions", sets={
             "wet": {"pressure_atm": 0.8421, "initial_oxide_nm": 0, "dg_set": "icf"},
             "dry": {"pressure_atm": 1, "initial_oxide_nm": 23, "dg_set": "icf"}}),
         select("orientation", "Orientation", "111", FACES),
         number("temp_c", "Temperature", 1000, 700, 1200, 5, "°C"),
         number("minutes", "Time", 120, 1, 10000, 1, "min", scale="log"),
         number("pressure_atm", "Pressure", 0.8421, 0.01, 25, 0.01, "atm", slider=False),
         number("initial_oxide_nm", "Initial oxide", 0, 0, 2000, 1, "nm", slider=False),
         select("dg_set", "Rate constants", "icf", [
             ("icf", "icf (Plummer and Griffin 2023)"), ("pdg2000", "pdg2000, dry O₂ (2000)"),
             ("pdg2000_h2o", "pdg2000_h2o, steam (2000)"), ("pdg2000_wet_o2", "pdg2000_wet_o2, bubbler (2000)")], group="Model",
                only={"control": "ambient", "map": {"wet": list(REGISTRY["oxidation.dg.wet"]), "dry": list(REGISTRY["oxidation.dg.dry"])}}),
         select("thin_set", "Thin-oxide term", "none", THIN, when=DRY),
         check("show_suprem", "Show SUPREM-IV.GS"), check("show_measured", "Show measurements")]},
    {"id": "thin", "label": "Thin oxide", "view": "thin_oxide", "layout": "bench", "reset": {"label": "Reset to 1987 conditions"}, "controls": [
        number("temp_c", "Temperature", 900, 700, 1200, 5, "°C", group="Conditions"),
        number("minutes", "Time", 150, 1, 1000, 1, "min", scale="log", figures=3),
        number("initial_oxide_nm", "Initial oxide", 1.25, 0, 20, 0.05, "nm", slider=False),
        select("thin_set", "Thin-oxide term", "massoud_1985", THIN_ON, group="Model"),
        check("show_measured", "Show measurements and SUPREM-IV.GS")]},
    {"id": "sets", "label": "Parameter sets", "view": "parameter_sets", "layout": "bench", "controls": [
        select("ambient", "Ambient", "dry", GAS, group="Conditions"),
        select("orientation", "Orientation", "100", FACES),
        number("temp_c", "Temperature", 1000, 700, 1200, 5, "°C"),
        number("minutes", "Time", 30, 1, 5000, 1, "min", scale="log")]},
    {"id": "recipe", "label": "Recipe", "view": "recipe", "layout": "bench", "controls": [
        number("soak_temp_c", "Soak temperature", 1000, 800, 1200, 5, "°C", group="Conditions"),
        number("soak_min", "Soak time", 150, 5, 1000, 5, "min"),
        select("thin_set", "Thin-oxide term, dry steps", "icf_massoud", [o for o in THIN if o[0] in ("icf_massoud", "none")],
               group="Model")]},
    {"id": "capability", "label": "Capability", "view": "process_capability", "layout": "bench", "controls": [
        number("sigma_temp_c", "Temperature spread *σ*", 1.5, 0, 5, 0.1, "°C", group="Furnace noise"),
        number("sigma_pressure_pct", "Pressure spread *σ*", 1.0, 0, 5, 0.1, "%"),
        number("n", "Runs", 5000, 500, 20000, 500, integer=True, group="Monte Carlo"),
        number("seed", "Random seed", 1, 1, 9999, 1, integer=True, slider=False)]},
    {"id": "oed", "label": "OED", "view": "oxidation_enhanced_diffusion", "layout": "bench", "controls": [
        select("species", "Dopant", "phosphorus", [(s, s.capitalize()) for s in ix.OED_SPECIES], group="Conditions"),
        number("minutes", "Oxidation time", 60, 5, 120, 5, "min"),
        select("thin_set", "Thin-oxide term", "icf_massoud", THIN, group="Model")]},
    {"id": "validation", "label": "Validation", "view": "validation", "layout": "record", "select": "dataset",
     "start": {"dataset": "wet-1000"}, "controls": [select("dg_set", "Rate constants, 1965 data", "icf", SETS)]},
]
