"""Run SUPREM-IV.GS 1993 (1-D, default modelrc) for the comparison figures; write its oxide thickness curves.

Needs a compiled cogenda/Suprem4 tree (commit eb25a07, Stanford 1993 public source; build notes in README.md):

    SUPREM4_HOME=/path/to/Suprem4 python validation/suprem4gs/run_suprem4.py

One SUPREM-IV run per (case, temperature, time): a restarted `diffuse` step does not reproduce a single step of the
same total time (1.2 % thinner at dry 900 C, 2 x 30 min), so every point is its own run from the starting oxide.
Oxide thickness is the integral of z = 1 over the oxide layers printed by `print.1d layers`.

Writes src/oxidation_kinetics/data/reference/suprem4gs_growth.csv. Code-against-code data: model-form spread, not
measurements, and never used as parameters by the package.
"""
from __future__ import annotations

import csv
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "src" / "oxidation_kinetics" / "data" / "reference" / "suprem4gs_growth.csv"

MESH = """option quiet
mode one.dim
line x loc=0 spacing=0.002 tag=top
line x loc=0.6 spacing=0.004
line x loc=2.0 spacing=0.05
line x loc=6.0 spacing=0.5 tag=bottom
region silicon xlo=top xhi=bottom
bound exposed xlo=top xhi=top
init boron conc=1e15 orient={orient}
"""
GAS = {"dry": "dryo2", "wet": "weto2"}


def log_times(t_min: float, t_max: float, n: int) -> list[float]:
    """n times (min), log-spaced, rounded to 4 significant figures."""
    import math
    a, b = math.log10(t_min), math.log10(t_max)
    return [float(f"{10 ** (a + (b - a) * i / (n - 1)):.4g}") for i in range(n)]


GRID = sorted(set(log_times(1, 1000, 16)) | {30.0, 60.0, 120.0, 240.0})

# case: (orientation, pressure atm, starting oxide um or None for the modelrc default 10 A, {temp C: times min})
CASES = {
    # (100), 1 atm, bare start: the grid of the dry and wet comparison panels.
    # The 2026-12-18 comparison times (30, 60, 120, 240 min; oxidation_comparison.csv) are included and re-checked.
    "grid100_dry": ("100", 1.0, None, "dry", {T: GRID for T in (800, 900, 1000, 1100, 1200)}),
    "grid100_wet": ("100", 1.0, None, "wet", {T: GRID for T in (800, 900, 1000, 1100, 1200)}),
    # Deal and Grove 1965 conditions, (111): dry from 230 A (their p.6), wet in 640 Torr H2O (their bubbler).
    "dg1965_dry": ("111", 1.0, 0.023, "dry", {700: log_times(600, 6000, 12), 800: log_times(300, 4000, 12),
                                               920: log_times(60, 1400, 12), 1000: log_times(60, 1700, 12),
                                               1100: log_times(20, 1600, 12), 1200: log_times(10, 1500, 12)}),
    "dg1965_wet": ("111", 640 / 760, None, "wet", {920: log_times(5, 600, 12), 1000: log_times(5, 260, 12),
                                                   1100: log_times(2, 160, 12), 1200: log_times(2, 260, 12)}),
    # Massoud and Plummer 1987 Fig. 5 conditions, (100), dry, 1 atm, from 12.5 A.
    "massoud1987_dry": ("100", 1.0, 0.00125, "dry", {800: log_times(10, 1300, 12), 900: log_times(5, 320, 12),
                                                      1000: log_times(2, 90, 12)}),
}


def oxide_um(log: str) -> float:
    return sum(float(m.group(1)) for m in re.finditer(r"^\s*\d+\s+oxide\s+\S+\s+([0-9.eE+-]+)", log, re.M)) * 1e4


def run(home: Path, deck: str) -> str:
    env = dict(os.environ, SUP4KEYFILE=f"{home}/data/suprem.uk", SUP4MODELRC=f"{home}/data/modelrc",
               SUP4IMPDATA=f"{home}/data/sup4gs.imp", SUP4MANDIR=f"{home}/help")
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "run.in"
        path.write_text(deck)
        r = subprocess.run([str(home / "bin" / "suprem"), str(path)], capture_output=True, text=True, env=env,
                           cwd=d, timeout=600)
    if r.returncode:
        raise RuntimeError(f"suprem exit {r.returncode}:\n{r.stdout[-2000:]}")
    return r.stdout + r.stderr


def check_against_v001(rows: list[dict]) -> None:
    """The (100) grid must reproduce every SUPREM-IV value of oxidation_comparison.csv (2026-12-18 runs) to its last
    printed decimal."""
    ref = {}
    with (Path(__file__).parent / "oxidation_comparison.csv").open() as f:
        for r in csv.DictReader(f):
            m = re.match(r"(dry|wet) (\d+) C (\d+) min", r["case"])
            if m:
                dec = len(r["suprem"].split(".")[1]) if "." in r["suprem"] else 0
                ref[(m[1], int(m[2]), float(m[3]))] = (float(r["suprem"]), dec)
    got = {(r["ambient"], r["temp_c"], r["time_min"]): float(r["oxide_um"])
           for r in rows if r["case"].startswith("grid")}
    bad = [(k, v, got.get(k)) for k, (v, dec) in ref.items()
           if got.get(k) is None or abs(got[k] - v) > 0.5 * 10 ** -dec]
    if bad:
        sys.exit(f"SUPREM-IV does not reproduce the Dec 18 runs: {bad[:5]}")
    print(f"reproduces all {len(ref)} Dec 18 SUPREM-IV values", file=sys.stderr)


def main() -> None:
    home = Path(os.environ.get("SUPREM4_HOME", ""))
    if not (home / "bin" / "suprem").exists():
        sys.exit("set SUPREM4_HOME to a compiled cogenda/Suprem4 tree")
    rows = []
    for case, (orient, p_atm, x0, ambient, temps) in CASES.items():
        for temp_c, times in temps.items():
            for t in times:
                deck = MESH.format(orient=orient)
                if x0 is not None:
                    deck += f"oxide initial={x0}\n"
                deck += (f"diffuse time={t} temp={temp_c} {GAS[ambient]} pressure={p_atm:.6g}\n"
                         "select z=1\nprint.1d layers\n")
                x = oxide_um(run(home, deck))
                rows.append({"case": case, "orientation": orient, "ambient": ambient, "temp_c": temp_c,
                             "pressure_atm": f"{p_atm:.6g}", "x_init_um": "" if x0 is None else x0,
                             "time_min": t, "oxide_um": f"{x:.6g}"})
            print(f"{case} {temp_c} C: {len(times)} runs", file=sys.stderr)
    check_against_v001(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        f.write("# SUPREM-IV.GS B.9305 (cogenda/Suprem4 eb25a07, Stanford 1993), 1-D, default modelrc and sup4gs.imp.\n"
                "# Written by validation/suprem4gs/run_suprem4.py; one run per row. x_init_um empty = modelrc default\n"
                "# (10 A). Code-against-code data: not measurements, not used as parameters.\n")
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {OUT.relative_to(ROOT)}: {len(rows)} rows", file=sys.stderr)


if __name__ == "__main__":
    main()
