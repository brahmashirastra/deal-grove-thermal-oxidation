"""Write site/panels.json, the settings of the live slider page (site/, published on GitHub Pages).

The page in site/ (index.html, app.js, style.css, worker.js) is byte-identical in both process repos; only PAGE
and GROUPS below differ. Each panel calls one function of the package's ``interactive`` module with the control
values as keyword arguments, so the page and the notebooks in examples/notebooks/ draw the same figures. Run after
building the wheel into site/wheels/:

    pip wheel . --no-deps -w site/wheels && python scripts/make_site.py

Control kinds: ``slider`` (linear), ``log`` (the slider moves in powers of ten; min and max are values, step is in
decades), ``int`` and ``select``. A select may carry ``options_by`` ({"control": name, "map": {value: options}}) to
list its options by the value of another control, and any control may carry ``show_when`` ({"control": name, "in":
[values]}) to appear only for some values of another control.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
sys.path.insert(0, str(ROOT / "src"))

from oxidation_kinetics import interactive as ix  # noqa: E402
from oxidation_kinetics.parameter_sets import REGISTRY  # noqa: E402

THIN = list(REGISTRY["oxidation.thin"])
DG = sorted(set(REGISTRY["oxidation.dg.dry"]) | set(REGISTRY["oxidation.dg.wet"]))
DG_DRY, DG_WET = list(REGISTRY["oxidation.dg.dry"]), list(REGISTRY["oxidation.dg.wet"])
MEASURED = ix.measured_datasets()                       # {data set: temperatures}
GRID_DRY, GRID_WET = ix.MEASURED[3], ix.MEASURED[4]

OX_REPO = "https://github.com/brahmashirastra/deal-grove-thermal-oxidation"
IM_REPO = "https://github.com/brahmashirastra/ion-implantation-ted-simulator"
IM_DEMO = "https://brahmashirastra.github.io/ion-implantation-ted-simulator/"
BLOB = OX_REPO + "/blob/main/"


def slider(name, label, value, lo, hi, step, unit="", kind="slider", digits=None):
    c = {"name": name, "label": label, "kind": kind, "value": value, "min": lo, "max": hi, "step": step, "unit": unit}
    if digits is not None:
        c["digits"] = digits
    return c


def select(name, label, value, options):
    return {"name": name, "label": label, "kind": "select", "value": value, "options": list(options)}


PAGE = {
    "kicker": "Silicon process simulation · thermal oxidation",
    "title": "Deal-Grove oxidation: interactive figures",
    "lede": "Pyodide runs the package's own code; every panel calls one public plot function with the controls as "
            "arguments.",
    "module": "oxidation_kinetics.interactive",
    "packages": ["numpy", "scipy", "matplotlib", "pyyaml", "jsonschema"],
    "download": "about 30 MB",
    "links": [
        {"label": "Code on GitHub", "href": OX_REPO},
        {"label": "Notebooks", "href": OX_REPO + "/tree/main/examples/notebooks"},
        {"label": "PROVENANCE.md", "href": BLOB + "PROVENANCE.md"},
        {"label": "Implant and anneal, interactive", "href": IM_DEMO},
        {"label": "Implant code", "href": IM_REPO},
    ],
    "footer": [
        {"label": "Runtime.", "text": "Pyodide 0.29.5 (jsdelivr) runs in a worker thread. The first visit downloads "
                                      "about 30 MB (Python, numpy, scipy, matplotlib, the package wheel); the "
                                      "browser caches it afterwards."},
        {"label": "Notebooks.", "text": "The same functions drive the ipywidgets notebook",
         "links": [{"label": "explore_oxidation.ipynb",
                    "href": OX_REPO + "/blob/main/examples/notebooks/explore_oxidation.ipynb"}]},
        {"label": "Provenance.", "text": "Every constant and data set is traced in",
         "links": [{"label": "PROVENANCE.md", "href": BLOB + "PROVENANCE.md"}]},
    ],
}

GROUPS = [
    {"title": "Growth", "text": ("A parameter set refuses conditions outside the range of its source; the figure then "
                                 "states the refusal."), "panels": [
        {"id": "growth", "fn": "growth_curve", "title": "Oxide thickness over time",
         "caption": ("Oxide thickness against time at one temperature, with the thin-regime term (solid) and "
                     "Deal-Grove alone (dashed). The thin-regime term applies in dry O₂ only."),
         "controls": [
             slider("temp_c", "Temperature", 900, 700, 1200, 10, "°C"),
             select("ambient", "Ambient", "dry", ["dry", "wet"]),
             slider("minutes", "Time", 120, 5, 600, 5, "min"),
             select("thin_set", "Thin-oxide set", "massoud_1985", THIN),
             select("dg_set", "Deal-Grove set", "icf", DG),
             select("orientation", "Orientation", "100", ["100", "110", "111"]),
             slider("initial_oxide_nm", "Starting oxide", 0, 0, 5, 0.1, "nm"),
         ]},
        {"id": "compare", "fn": "compare_sets", "title": "Every parameter set side by side",
         "caption": ("Every registered parameter set of one ambient on the same axes. A set that refuses the "
                     "conditions is listed under the plot."),
         "controls": [
             slider("temp_c", "Temperature", 1000, 700, 1200, 10, "°C"),
             select("ambient", "Ambient", "dry", ["dry", "wet"]),
             slider("minutes", "Time", 60, 5, 300, 5, "min"),
             select("orientation", "Orientation", "100", ["100", "110", "111"]),
         ]},
        {"id": "thin", "fn": "thin_regime", "title": "The first few nanometres",
         "caption": ("Dry growth with and without the Massoud thin-regime term C₂ (same B and B/A), and the two "
                     "rate terms against thickness. Dry oxide grows faster at the start than Deal-Grove predicts."),
         "controls": [
             slider("temp_c", "Temperature", 900, 800, 1000, 10, "°C"),
             slider("minutes", "Time", 120, 5, 600, 5, "min"),
             select("thin_set", "Thin-oxide set", "massoud_1985", [s for s in THIN if s != "none"]),
             slider("initial_oxide_nm", "Starting oxide", 0, 0, 3, 0.1, "nm"),
         ]},
    ]},
    {"title": "Recipes and process control", "text": "", "panels": [
        {"id": "recipe", "fn": "recipe_profile", "title": "A furnace recipe, step by step",
         "caption": ("The recipe examples/example_wet_1000C.yaml with its wet soak changed. Each step is shaded by "
                     "its ambient."),
         "controls": [
             slider("soak_temp_c", "Soak temperature", 1000, 800, 1200, 10, "°C"),
             slider("soak_min", "Soak time", 150, 10, 600, 10, "min"),
             select("thin_set", "Thin-oxide set", "icf_massoud", THIN),
         ]},
        {"id": "cpk", "fn": "cpk_vs_sigma", "title": "Process capability",
         "caption": ("Monte Carlo thickness spread of the whole recipe and of the soak alone under furnace noise. "
                     "The spreads and spec limits are assumptions (DECISIONS.md D-11)."),
         "controls": [
             slider("sigma_temp_c", "Temperature spread (σ)", 1.5, 0.1, 3.0, 0.1, "°C"),
             slider("sigma_pressure_pct", "Pressure spread (σ)", 1.0, 0.0, 2.0, 0.1, "%"),
             slider("n", "Monte Carlo runs", 5000, 1000, 20000, 1000, kind="int"),
             slider("seed", "Random seed", 1, 1, 50, 1, kind="int"),
         ]},
    ]},
    {"title": "Comparison with measurements and SUPREM-IV", "text": (
        "Measured points validate a model; SUPREM-IV.GS 1993 is another code, so agreement with it is a "
        "consistency check only."), "panels": [
        {"id": "measured", "fn": "measured_comparison", "title": "Printed data and SUPREM-IV.GS at one temperature",
         "caption": ("Deal and Grove 1965 (Figs. 1, 2; icf set, (111)), Massoud and Plummer 1987 (Fig. 5; "
                     "massoud_1985 and none, (100), 12.5 Å start) and the SUPREM-IV.GS 1993 grid against this "
                     "package, with the deviation below. The Deal-Grove and thin sets apply to the grid only."),
         "controls": [
             select("dataset", "Data set", ix.MEASURED[0], ix.MEASURED),
             {**select("temp_c", "Temperature", 1000, MEASURED[ix.MEASURED[0]]), "unit": "°C",
              "options_by": {"control": "dataset", "map": MEASURED}},
             {**select("thin_set", "Thin-oxide set", "none", THIN),
              "show_when": {"control": "dataset", "in": [GRID_DRY]}},
             {**select("dg_set", "Deal-Grove set", "icf", DG_DRY),
              "options_by": {"control": "dataset",
                            "map": {ds: (DG_WET if ds == GRID_WET else DG_DRY) for ds in ix.MEASURED}},
              "show_when": {"control": "dataset", "in": [GRID_DRY, GRID_WET]}},
         ]},
        {"id": "oed", "fn": "oed_enhancement", "title": "Oxidation-enhanced diffusion against AM82 Table I",
         "caption": ("Time-averaged interstitial supersaturation (AM82 eq 5a) and dopant diffusivity ratio (eq 17) "
                     "under a growing dry oxide, with AM82 Table I. Each species is evaluated at the one "
                     "temperature AM82 measured it at; massoud_1985 sets refuse arsenic and antimony."),
         "controls": [
             select("species", "Species", "phosphorus", ix.OED_SPECIES),
             slider("minutes", "Oxidation time", 60, 5, 60, 5, "min"),
             select("thin_set", "Thin-oxide set", "icf_massoud", THIN),
         ]},
    ]},
]


def config(wheel: str) -> dict:
    return {**PAGE, "wheel": wheel, "groups": GROUPS}


def main() -> None:
    wheels = sorted((SITE / "wheels").glob("*.whl"))
    if len(wheels) != 1:
        sys.exit(f"expected one wheel in site/wheels/, found {len(wheels)}; run: pip wheel . --no-deps -w site/wheels")
    out = SITE / "panels.json"
    text = json.dumps(config(f"wheels/{wheels[0].name}"), ensure_ascii=False, indent=1)
    out.write_text(text + "\n", encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} ({sum(len(g['panels']) for g in GROUPS)} panels, wheel {wheels[0].name})")


if __name__ == "__main__":
    main()
