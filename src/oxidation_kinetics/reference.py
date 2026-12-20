"""Reference data for comparisons: printed measurements and SUPREM-IV.GS runs, shipped in data/reference/.

None of these numbers is a parameter of the model; they are what the model is compared with.

- ``dg1965_points()``: Deal and Grove 1965 Figs. 1 (wet, 640 Torr H2O) and 2 (dry), (111) silicon; 103 points read
  from the figures (copy of tests/data/dg1965_figs.csv; two readers agree to 0.54 % rms in x, 0.52 % in t).
- ``massoud1987_points()``: Massoud and Plummer 1987 Fig. 5 (p.3420), dry O2, (100), 1 atm; eye-read, +/-5 A
  (copy of tests/data/massoud1987_fig5_eyeread.yaml).
- ``suprem4gs_curves(case)``: SUPREM-IV.GS 1993 (cogenda/Suprem4 eb25a07) oxide thickness against time, written by
  validation/suprem4gs/run_suprem4.py. Code-against-code data, not measurements.

tests/test_reference_data.py keeps the copies identical to the test data.
"""
from __future__ import annotations

import csv
import io
from collections import defaultdict
from importlib import resources

SUPREM_CASES = ("grid100_dry", "grid100_wet", "dg1965_dry", "dg1965_wet", "massoud1987_dry")
SUPREM_LABEL = "SUPREM-IV.GS 1993"


def _text(name: str) -> str:
    return resources.files("oxidation_kinetics").joinpath("data/reference", name).read_text(encoding="utf-8")


def _rows(name: str) -> list[dict]:
    lines = [ln for ln in _text(name).splitlines() if not ln.startswith("#")]
    return list(csv.DictReader(io.StringIO("\n".join(lines))))


def dg1965_points() -> dict[str, dict[int, list[tuple[float, float]]]]:
    """{'wet' | 'dry': {temp C: [(time min, thickness um), ...]}} from Deal and Grove 1965 Figs. 1 and 2, (111)."""
    out: dict[str, dict[int, list]] = {"wet": defaultdict(list), "dry": defaultdict(list)}
    for r in _rows("dg1965_figs.csv"):
        amb = "wet" if r["fig"] == "1" else "dry"
        out[amb][int(float(r["T_C"]))].append((60.0 * float(r["t_h"]), float(r["x_um"])))
    return {k: {t: sorted(v) for t, v in sorted(d.items())} for k, d in out.items()}


def massoud1987_points() -> dict:
    """{'points': {temp C: [(time min, thickness A), ...]}, 'x0_A': 12.5, 'uncertainty_A': 5, ...}."""
    import yaml

    data = yaml.safe_load(_text("massoud1987_fig5_eyeread.yaml"))
    data["points"] = {int(t): [tuple(map(float, p)) for p in pts] for t, pts in data["points"].items()}
    return data


def suprem4gs_curves(case: str) -> dict[int, tuple[list[float], list[float]]]:
    """{temp C: ([time min], [oxide um])} for one SUPREM-IV case (see SUPREM_CASES)."""
    if case not in SUPREM_CASES:
        raise ValueError(f"unknown SUPREM-IV case {case!r}; known: {', '.join(SUPREM_CASES)}")
    out: dict[int, tuple[list, list]] = {}
    for r in _rows("suprem4gs_growth.csv"):
        if r["case"] == case:
            t, x = out.setdefault(int(r["temp_c"]), ([], []))
            t.append(float(r["time_min"]))
            x.append(float(r["oxide_um"]))
    return dict(sorted(out.items()))


def suprem4gs_conditions(case: str) -> dict:
    """Orientation, pressure (atm) and starting oxide (um, None = SUPREM-IV's 10 A default) of one case."""
    for r in _rows("suprem4gs_growth.csv"):
        if r["case"] == case:
            return {"orientation": r["orientation"], "ambient": r["ambient"], "pressure_atm": float(r["pressure_atm"]),
                    "x_init_um": float(r["x_init_um"]) if r["x_init_um"] else None}
    raise ValueError(f"unknown SUPREM-IV case {case!r}")
