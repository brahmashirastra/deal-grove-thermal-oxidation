"""O8 thermal_history.json (Vol I ch01 Thermal history): arrays t_min, T_C, x_oxide_um and the OED block."""
import json
from pathlib import Path

import numpy as np
import pytest

from oxidation_kinetics import oed, run_recipe
from oxidation_kinetics.errors import RecipeValidationError
from oxidation_kinetics.io import thermal_history, write_thermal_history

ROOT = Path(__file__).resolve().parent.parent
EXPORT = ROOT / "examples" / "example_dry_1000C_export.yaml"
WET = ROOT / "examples" / "example_wet_1000C.yaml"


def test_thermal_history_arrays(tmp_path):
    r = run_recipe(WET)
    p = write_thermal_history(r, tmp_path / "thermal_history.json")
    d = json.loads(p.read_text())
    assert d["schema_version"] == "1.0" and d["kind"] == "thermal_history"
    assert len(d["t_min"]) == len(d["T_C"]) == len(d["x_oxide_um"]) == len(d["growth_rate_um_min"])
    assert np.all(np.diff(d["t_min"]) > 0)
    assert d["x_oxide_um"][-1] == pytest.approx(r["final_um"], rel=1e-12)
    assert d["units"] == {"t": "min", "T": "C", "x_oxide": "um", "growth_rate": "um/min"}


def test_oed_block_null_off_table():
    # ch01: null with a reason when no oxidizing step is at 1000, 1090 or 1100 C
    r = run_recipe({"recipe_version": "1.0", "name": "dry950", "units": {"time": "min", "temperature": "C",
                    "thickness": "um"}, "steps": [{"name": "dry", "kind": "furnace", "duration": 30, "temp": 950,
                                                   "ambient": "dry"}]})
    d = thermal_history(r)
    assert d["oed_supersaturation"] is None and "1000, 1090, 1100 C" in d["oed_supersaturation_reason"]
    # the wet example is at 1000 C, but AM82 measured K_I/C_I* in dry O2 (D-16)
    d = thermal_history(run_recipe(WET))
    assert d["oed_supersaturation"] is None and "dry O2" in d["oed_supersaturation_reason"]


def test_oed_block_present_at_1000C():
    # the recipe engine and the O6 module agree on the 60 min dry average (9.27 regression, T2), D-16
    d = thermal_history(run_recipe(EXPORT))
    blk = d["oed_supersaturation"]
    assert blk["temperature_C"] == 1000.0 and blk["method"] == "am82_eq5a_dry_step_average"
    assert abs(blk["value"] - 9.27) <= 0.005
    assert blk["value"] == pytest.approx(oed.average_supersaturation(60.0, 1000.0, thin_set="icf_massoud"), rel=1e-3)


def test_oed_block_null_for_non_100():
    # Referee audit B1 (Dec 11): AM82 measured K_I/C_I* on (100) wafers only (antoniadis1982 p.3, conditions), and
    # measured OED is weakest on (111) (Fahey 1989 p.347), so applying the (100) value to (111) moved it the wrong
    # way (10.42 vs 9.27). The export now gives no value, with a reason (default of the maintainer's refuse-or-warn choice).
    import yaml
    raw = yaml.safe_load(EXPORT.read_text())
    raw["conditions"]["orientation"] = "111"
    d = thermal_history(run_recipe(raw))
    assert d["oed_supersaturation"] is None and "(100) silicon only" in d["oed_supersaturation_reason"]
def test_oed_block_states_its_convention():
    # D11 / C-49: the value travels with the sets it was made under (AM82 f_I and K) and the Si-consumption basis
    blk = thermal_history(run_recipe(EXPORT))["oed_supersaturation"]
    assert (blk["quantity"], blk["f_I_set"], blk["K_set"]) == ("C_I/C_I*", "am82", "am82_eq5a")
    assert blk["si_consumed_fraction"] == 0.44          # N(SiO2)/N(Si) = 2.2e22 / 5.0e22


@pytest.mark.parametrize("conc,ok", [(1e20, True), (5.1e22, False)])
def test_substrate_above_silicon_atom_density_is_refused(conc, ok):
    # more dopant atoms than silicon has sites, 5e22 cm^-3 (plummer2023icf PDF p405), is not a wafer
    recipe = {"recipe_version": "1.1", "name": "doped", "units": {"time": "min", "temperature": "C",
              "thickness": "um"}, "conditions": {"substrate": {"species": "boron", "concentration_cm3": conc}},
              "steps": [{"name": "dry", "kind": "furnace", "duration": 10, "temp": 1000, "ambient": "dry"}]}
    if ok:
        run_recipe(recipe)
    else:
        with pytest.raises(RecipeValidationError, match="concentration_cm3|maximum"):
            run_recipe(recipe)
