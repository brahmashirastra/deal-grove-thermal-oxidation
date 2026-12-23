# Thermal oxidation of silicon: Deal-Grove, Massoud and OED (`oxidation-kinetics-sim`)

Python package for thermal oxide growth on silicon and its effect on the wafer: Deal-Grove kinetics with named
parameter sets, the Massoud thin-oxide term, furnace recipes as schema-checked YAML, silicon consumption, the boron
thermal budget, Monte Carlo process capability and oxidation-enhanced diffusion (OED). Each constant has a source
record; inputs outside a source's range are refused, not extrapolated. Results are compared with the Deal and Grove
1965 and Massoud and Plummer 1987 measurements and with SUPREM-IV.GS. The package is the oxidation stage of a
three-repository suite (oxidation, implant, device).

<p align="center"><img src="docs/figures/demo_recipe_growth.gif" width="71%" alt="Oxide growing through the example furnace recipe"></p>

The example recipe `examples/example_wet_1000C.yaml`, step by step: furnace temperature, oxide thickness, and the
film's position against the original silicon surface; steps shaded by ambient. Sets: dry `icf`, wet `icf`, thin
`icf_massoud`. 44 % of the final oxide lies below the original surface.

**Live demo:** [brahmashirastra.github.io/deal-grove-thermal-oxidation](https://brahmashirastra.github.io/deal-grove-thermal-oxidation/).
Pyodide runs this package in the page. Each tab calls one function of `oxidation_kinetics.views`; the Validation tab sets every
published measurement beside the package, point by point.

<p align="center"><img src="docs/figures/live_page.png" width="100%" alt="The live page: conditions, plot, deviation from measurements and results"></p>

**Suite:** oxidation (this repository) ·
[implant](https://github.com/brahmashirastra/ion-implantation-ted-simulator) ·
[device](https://github.com/brahmashirastra/drift-diffusion-tcad).

## Install

```bash
pip install git+https://github.com/brahmashirastra/deal-grove-thermal-oxidation
```

Python 3.10-3.13; installs numpy, scipy, PyYAML, jsonschema and pint. Extras: `[plot]` (matplotlib), `[export]`
(h5py, for `structure.h5`), `[interactive]` (matplotlib, ipywidgets, for `examples/notebooks/`). From a checkout,
`pip install -e ".[dev]"` adds pytest, ruff and sympy.

## Quick start

Run the shipped example recipe:

```python
from oxidation_kinetics import examples, run_recipe

r = run_recipe(examples.path("example_wet_1000C.yaml"))
print(round(r["final_um"], 4), r["provenance"]["parameter_sets"]["oxidation.thin"]["name"])
for s in r["segments"]:
    print(f'{s["name"]:<10} {s["ambient"]:<6} {s["growth_um"] * 1e3:7.2f} nm')
```

```text
0.7406 icf_massoud
push       inert     0.00 nm
ramp up    dry      10.80 nm
wet soak   wet     729.77 nm
N2 anneal  inert     0.00 nm
ramp down  inert     0.00 nm
pull       inert     0.00 nm
```

Every model takes a named set; a set used outside its range raises `RefusalError`:

```python
from oxidation_kinetics import RefusalError
from oxidation_kinetics.thin import simulate_isothermal

for s in ("none", "icf_massoud", "massoud_1985"):           # dry 900 C, 100 min, from 20 A
    t, x = simulate_isothermal(100.0, 900.0, "dry", x_init_um=0.002, thin_set=s)
    print(f"{s:<13} {x[-1] * 1e4:.1f} A")

try:
    simulate_isothermal(60.0, 1100.0, "dry", thin_set="massoud_1985")
except RefusalError as e:
    print("refused:", e)
```

```text
none          171.6 A
icf_massoud   241.6 A
massoud_1985  270.8 A
refused: 'massoud_1985' is measured over 800-1000 C only; got 1100.0 C (no extrapolation)
```

Write the hand-off files the other repositories read, and draw a figure:

```python
from oxidation_kinetics import examples, interactive, run_recipe
from oxidation_kinetics.io import write_structure, write_thermal_history

r = run_recipe(examples.path("example_dry_1000C_export.yaml"))
write_thermal_history(r, "thermal_history.json")     # growth rate and OED supersaturation for the implant repo
write_structure(r, "structure.h5")                    # needs [export]; also writes structure.json
interactive.growth_curve(temp_c=900.0, ambient="dry", thin_set="massoud_1985").savefig("growth.png")  # [plot]
```

Units: thickness in µm, time in min, temperature in °C, pressure in atm.

## Models

[`docs/models.md`](docs/models.md) has the longer notes and the references; [`docs/parameter_sets.md`](docs/parameter_sets.md)
lists every named set with source and range. `scripts/make_figures.py` draws every figure (PNG, and PDF in
`docs/figures/pdf/`); `scripts/make_demos.py` the GIFs. Each caption names the source and the sets plotted.

### Deal-Grove kinetics

Linear-parabolic growth (ICF eqs 6.9-6.11):

```math
\frac{dx}{dt} = \frac{B}{2x + A}, \qquad x^2 + A x = B\thinspace (t + \tau), \qquad
B = B_0\thinspace e^{-E_B/kT}, \quad \frac{B}{A} = \left(\frac{B}{A}\right)_0 e^{-E_{B/A}/kT}
```

$`B`$ is the parabolic constant (oxidant diffusion through the oxide), $`B/A`$ the linear constant (interface reaction),
$`\tau`$ the time offset of a starting oxide. Orientation enters by ICF eq 6.20, pressure by eqs 6.18-6.19. The
package has the closed form $`x(t)`$ and its inverse $`t(x)`$.

| set | source | range | default |
|---|---|---|---|
| `icf` (dry, wet) | ICF Table 6-1 | wet warns below 900 °C (extrapolation, C-04) | yes |
| `pdg2000` (dry) | Plummer, Deal and Griffin, *Silicon VLSI Technology*, Table 6.2 (web draft) | none enforced | |
| `pdg2000_h2o`, `pdg2000_wet_o2` (wet) | same table, H₂O and wet-O₂ rows | none enforced | |
| `massoud_1985`, `massoud_1985_fit` (dry) | Massoud et al. 1985, Table III nodes and Arrhenius fits | 800-1000 °C, 1 atm | |

<p align="center"><img src="docs/figures/fig01_arrhenius_rate_constants.png" width="100%" alt="Rate constants of every named set"></p>

**Figure 1.** (a) $`B`$ and (b) $`B/A`$ against $`1000/T`$ for every Deal-Grove set, (100), 1 atm: `icf` (ICF Table
6-1), the `pdg2000` rows (PDG Table 6.2), `massoud_1985` (Massoud 1985 Table III nodes) and `massoud_1985_fit` (its
Arrhenius fits; both 800-1000 °C only). Solid: dry; dashed: wet. Dry `icf` and `pdg2000` coincide; the PDG wet rows
lie below `icf`. Grey band: wet table extrapolated. [PDF](docs/figures/pdf/fig01_arrhenius_rate_constants.pdf)

<p align="center"><img src="docs/figures/fig02_kinetics_and_validation.png" width="100%" alt="ODE against closed form"></p>

**Figure 2.** (a) Oxide at 1000 °C from the ODE integrator (RK45, rtol $`10^{-8}`$, crosses) and the closed form
(lines), set `icf`, thin set `none`, (100), 1 atm, bare start. (b) The dry curve on log axes with its linear (slope 1)
and parabolic (slope 1/2) limits; $`A^2/4B = 77`$ min marks the turn from linear to parabolic, and the two limit
lines cross at $`A^2/B = 310`$ min. [PDF](docs/figures/pdf/fig02_kinetics_and_validation.pdf)

<p align="center"><img src="docs/figures/fig03_parameter_set_deltas.png" width="100%" alt="Parameter-set deltas"></p>

**Figure 3.** (a) Oxide after 60 min against temperature for `icf` and the PDG sets (closed form, no thin term,
(100), 1 atm, bare start). (b) Difference from `icf`: dry sets within 0.16 %; `pdg2000_h2o` 4-8 % thinner;
`pdg2000_wet_o2` (95 °C bubbler) 10-49 % thinner, most at low temperature.
[PDF](docs/figures/pdf/fig03_parameter_set_deltas.pdf)

<p align="center"><img src="docs/figures/fig04_orientation_and_consumption.png" width="100%" alt="Orientation and consumption"></p>

**Figure 4.** (a) Dry oxide at 1000 °C on (111), (110) and (100), set `icf` with the ICF eq 6.20 orientation chain;
only $`B/A`$ depends on orientation, $`(B/A)_{111}/(B/A)_{100} = 1.68`$. (b) Film position against the original surface:
silicon consumed per unit oxide $`N_{\mathrm{SiO_2}}/N_\mathrm{Si} = 2.2\times10^{22}/5\times10^{22} = 0.44`$ (own
calculation); 44 % of the oxide lies below the original surface, 56 % above. ICF Fig. 6.4's 2.2× expansion gives
0.455 instead (DISPUTES). [PDF](docs/figures/pdf/fig04_orientation_and_consumption.pdf)

### Thin-oxide regime (Massoud)

In dry O₂ the rate gains a term that decays over a length $`L_2`$ (Massoud et al. 1985 Part I Table I; ICF eqs
6.15-6.16):

```math
\frac{dx}{dt} = \frac{B}{2x + A} + C_2\thinspace e^{-x/L_2}, \qquad C_2 = C_{2,0}\thinspace e^{-E_{C_2}/kT}
```

Each thin set fixes which $`B`$ and $`B/A`$ go with $`C_2`$:

| set | $`B`$, $`B/A`$ from | range | default |
|---|---|---|---|
| `massoud_1985` | Massoud 1985 Table III | 800-1000 °C, 1 atm, (100) (111) | yes, in recipes |
| `massoud_1985_fit` | Massoud 1985 Arrhenius fits | 800-1000 °C, 1 atm, (100) | |
| `icf_massoud` | ICF Table 6-1 (labelled cross-source) | 1 atm | v1 functions, example recipe |
| `none` | no thin term | | |

The isothermal functions also offer the 1987 time form (`thin_form="time_1987"`, Massoud and Plummer 1987).

<p align="center"><img src="docs/figures/fig05_thin_oxide_massoud.png" width="100%" alt="Thin oxide against Massoud 1987 Fig. 5"></p>

**Figure 5.** Dry growth on (100), 1 atm, from 12.5 Å (middle of the printed 10-15 Å native oxide) at (a) 800,
(b) 900, (c) 1000 °C, for thin sets `none`, `icf_massoud`, `massoud_1985`, `massoud_1985_fit` and the 1987 time form.
Circles: Massoud and Plummer 1987 Fig. 5, eye-read ±5 Å. `massoud_1985` is within 7.8 % of every point (worst at
800 °C); Massoud fitted that set to these runs, so this is a consistency check. `none` falls well below.
[PDF](docs/figures/pdf/fig05_thin_oxide_massoud.pdf)

<p align="center"><img src="docs/figures/demo_massoud_switch.gif" width="71%" alt="The thin-regime term fading"></p>

Dry 900 °C, (100), bare start, with and without $`C_2`$ on the same $`B`$, $`B/A`$ (thin sets `none` and `icf_massoud`;
$`C_2`$, $`L_2`$ from Massoud 1985 Part I Table I). Right: the two rate terms against thickness; dots mark the current
film. The $`C_2`$ term dominates the first tens of ångström and fades over $`L_2 = 69`$ Å (dash-dot line).

### Furnace recipes

A recipe is a YAML file checked against `src/oxidation_kinetics/schemas/recipe_v1.json`: steps with a duration, a
temperature or linear ramp and an ambient (inert, dry, wet), plus the parameter sets. `run_recipe` validates the
file, integrates growth step by step, sums the boron thermal budget $`\int D_B\thinspace dt`$ (ICF Table 7.2) and returns a
provenance block.

<p align="center"><img src="docs/figures/fig06_furnace_recipe.png" width="71%" alt="Example furnace recipe"></p>

**Figure 6.** (a) Temperature and (b) oxide through `examples/example_wet_1000C.yaml` (illustrative), steps shaded
by ambient. Sets: dry `icf`, wet `icf`, thin `icf_massoud` (cross-source, D-4); (100), 1 atm. Dry ramp 10.8 nm, wet
soak 729.8 nm, total 740.6 nm. [PDF](docs/figures/pdf/fig06_furnace_recipe.pdf)

<p align="center"><img src="docs/figures/fig07_design_chart.png" width="100%" alt="Design chart"></p>

**Figure 7.** Oxide against time, 800-1200 °C, (100), 1 atm, bare start: (a) dry with `icf_massoud`, (b) wet with
`icf`. Wet at 800 °C is an extrapolation (dotted). [PDF](docs/figures/pdf/fig07_design_chart.pdf)

<p align="center"><img src="docs/figures/fig08_recipe_design_map.png" width="71%" alt="Recipe design map"></p>

**Figure 8.** Final oxide of `examples/example_wet_1000C.yaml` with wet-soak time and temperature varied (wet `icf`,
thin `icf_massoud` in the dry ramp, (100), 1 atm). Lines: equal thickness; circle: the recipe as written; faded band:
wet extrapolation below 900 °C. [PDF](docs/figures/pdf/fig08_recipe_design_map.pdf)

### Monte Carlo and process capability

The Monte Carlo varies furnace temperature, soak time, pressure, native oxide and ramp duration (seeded
`numpy.random.Generator`). Capability is
$`C_\mathrm{pk} = \min(\mathrm{USL} - \mu,~\mu - \mathrm{LSL})/3\sigma`$, and every value carries its scenario:
`A_whole_recipe` (whole recipe, ±2 % of 0.7406 µm) or `B_isothermal_soak` (soak alone from native oxide, ±2.5 % of
0.7381 µm). All sigmas and spec limits are assumptions (D-11).

<p align="center"><img src="docs/figures/fig09_monte_carlo_cpk.png" width="71%" alt="Scenario A histograms"></p>

**Figure 9.** Final thickness for scenario `A_whole_recipe`, wet `icf`, 20 000 runs per panel (seeds 1-3), spec
±2 % (LSL, USL), normal fits. $`C_\mathrm{pk}`$: (a) baseline 0.64, (b) with pressure feed-forward 0.78, (c) also
$`\sigma_T = 0.5`$ °C 1.90. [PDF](docs/figures/pdf/fig09_monte_carlo_cpk.pdf)

<p align="center"><img src="docs/figures/fig10_cpk_vs_temperature_sigma.png" width="71%" alt="Cpk against temperature sigma"></p>

**Figure 10.** $`C_\mathrm{pk}`$ of scenario A (whole recipe) and scenario B (isothermal soak) against $`\sigma_T`$, at
pressure sigma 1 % (solid) and 0.1 % (dashed); wet 150 min at 1000 °C, (100), `icf`; 20 000 runs per point, fixed
seeds. Dotted: 1.33 and 1.67. Without feed-forward neither scenario reaches 1.33; scenario B gives 0.47 at 3 °C.
[PDF](docs/figures/pdf/fig10_cpk_vs_temperature_sigma.pdf)

<p align="center"><img src="docs/figures/demo_cpk_vs_sigma.gif" width="71%" alt="Cpk demo"></p>

Deviation from target of both scenarios as $`\sigma_T`$ grows, with each scenario's $`C_\mathrm{pk}`$ (wet 1000 °C,
150 min, `icf`, pressure sigma 1 %, fixed seeds; D-11).

<p align="center"><img src="docs/figures/fig11_sensitivity_tornado.png" width="71%" alt="Sensitivity tornado"></p>

**Figure 11.** Shift in final thickness for a +1σ move of each input during the wet soak (1000 °C, 150 min, `icf`,
sigmas of the default `VariationModel`, D-11). Temperature (60 Å) and pressure (45 Å) dominate; native oxide and ramp
duration move it about 1 Å. [PDF](docs/figures/pdf/fig11_sensitivity_tornado.pdf)

### Oxidation-enhanced diffusion

A growing oxide injects silicon interstitials. With $`f_I`$ the interstitial fraction of a dopant's diffusion
(Antoniadis and Moskowitz 1982, AM82, eqs 1, 3, 15):

```math
\frac{D_A}{D_A^*} = f_I\thinspace \frac{C_I}{C_I^*} + (1 - f_I)\thinspace \frac{C_V}{C_V^*}, \qquad
\frac{C_I}{C_I^*} = 1 + \frac{K_I}{C_I^*}\left(\frac{dx}{dt}\right)^{1/2}
```

time-averaged by AM82 eqs 5a and 17; the vacancy side follows eq 14. $`K_I/C_I^*`$, $`f_I`$ and $`\tau_V`$ exist at 1000,
1090 and 1100 °C only, and the package uses them there alone.

<p align="center"><img src="docs/figures/fig12_oxidation_enhanced_diffusion.png" width="100%" alt="Oxidation-enhanced diffusion"></p>

**Figure 12.** (a) Mean supersaturation under a growing dry oxide at 1000 °C for three thin sets, against AM82
Table I (P, 1000 °C). (b) Mean diffusivity ratio: P and B at 1000 °C with `massoud_1985`; As (1090 °C) and Sb
(1100 °C) with `icf_massoud`, since `massoud_1985` refuses above 1000 °C. Circles: AM82 Table I; Sb is retarded
(below 1). The injection coefficient comes from the same experiments, so this is a consistency check.
[PDF](docs/figures/pdf/fig12_oxidation_enhanced_diffusion.pdf)

## Comparison with measurements and SUPREM-IV

Measured data validate; SUPREM-IV.GS (Stanford 1993, public source `cogenda/Suprem4` `eb25a07`, compiled unchanged,
default `modelrc`) is code-against-code and shows model-form spread only. SUPREM-IV runs:
[`validation/suprem4gs/`](validation/suprem4gs/) (`run_suprem4.py` rewrites
`src/oxidation_kinetics/data/reference/suprem4gs_growth.csv` and reproduces every earlier SUPREM-IV number).

| comparison | kind | result |
|---|---|---|
| Deal and Grove 1965 Figs. 1-2, (111), 103 points | measurement (consistency: the sets are of probable Deal-Grove origin) | median deviation: dry 3.3 % (`icf`), 4.0 % (SUPREM-IV); wet 5.1 % and 5.4 % |
| Massoud and Plummer 1987 Fig. 5, dry (100) | measurement (consistency: `massoud_1985` was fitted to it) | worst point: `massoud_1985` 7.8 %, SUPREM-IV 18.6 % low (800 °C) |
| AM82 Table I | measurement (consistency) | within 13 % with the thin term |
| SUPREM-IV, 24 recipes, 900-1100 °C | code | wet `icf` 0.994-1.035; dry `icf` + `massoud_1985` 0.96-1.19; dry `icf` alone 0.39-0.98 |

None of these is an independent measured validation yet ([`LIMITATIONS.md`](LIMITATIONS.md)); each gap is analysed in [`docs/ANALYSIS.md`](docs/ANALYSIS.md).

<p align="center"><img src="docs/figures/fig13_dg1965_suprem.png" width="100%" alt="Deal and Grove 1965, SUPREM-IV and this package"></p>

**Figure 13.** Deal and Grove 1965 Figs. 1 (wet, 640 Torr H₂O) and 2 (dry), (111), against this package (set `icf`,
dry from 230 Å, wet at 0.842 atm, as `tests/test_validation_dg1965.py`) and SUPREM-IV.GS under the same conditions.
Median absolute deviation over points ≥ 300 Å: dry 3.3 % (this package) and 4.0 % (SUPREM-IV), 55 points; wet
5.1 % and 5.4 %, 42 points. Repeat points in the figures differ by 7-8 %.
[PDF](docs/figures/pdf/fig13_dg1965_suprem.pdf)

<p align="center"><img src="docs/figures/fig14_massoud1987_suprem.png" width="100%" alt="Massoud 1987, SUPREM-IV and this package"></p>

**Figure 14.** Thin dry oxide, (100), 1 atm, from 12.5 Å: Massoud and Plummer 1987 Fig. 5 (eye-read ±5 Å), thin sets
`massoud_1985` and `none`, and SUPREM-IV.GS with its own thin-oxide term. Worst deviation from the points:
`massoud_1985` −7.8 %, −4.0 %, −2.8 %; SUPREM-IV −18.6 %, −8.8 %, −11.2 % (800, 900, 1000 °C).
[PDF](docs/figures/pdf/fig14_massoud1987_suprem.pdf)

<p align="center"><img src="docs/figures/fig15_suprem_ratio.png" width="100%" alt="This package over SUPREM-IV"></p>

**Figure 15.** This package over SUPREM-IV.GS on the 24-recipe grid ((100), 1 atm, 900-1100 °C, 30-240 min; ours from
bare silicon, SUPREM-IV from its 10 Å default). Shaded: bands fixed before the runs, 30 % below 30 nm, 15 % above.
(a) Dry: `icf` alone 0.39-0.98 (SUPREM-IV applies its own thin-oxide rate); `icf` + `massoud_1985` 0.96-1.19, one
point outside (1000 °C, 240 min, the thick-oxide excess D-30 warns about); `massoud_1985` refuses 1100 °C. (b) Wet:
`icf` 0.994-1.035, `pdg2000_h2o` 0.92-0.97. [PDF](docs/figures/pdf/fig15_suprem_ratio.pdf)

## Scope, refusals and limits

In scope: 1-D oxide growth on silicon in dry O₂ or steam, furnace recipes, Monte Carlo spread and capability, OED at
the AM82 temperatures. Out of scope: chlorine ambients, doping-enhanced oxidation (a substrate doping is accepted but
does not change growth), 2-D and stress effects including LOCOS, deposited oxides, oxide and interface charge.

Refused (`RefusalError`):

- Massoud sets outside 800-1000 °C, away from 1 atm, or on an orientation without data; any thin-regime set at a
  pressure other than 1 atm;
- a recipe naming a `massoud_1985*` thin set and also `oxidation.dg.dry` (mixed sources); the 1987 time form in a
  recipe;
- OED at a temperature AM82 did not tabulate, a species away from its AM82 temperature, or `f_I` set `icf`;
- a Cpk without a scenario label; unknown set names; units that differ from the engine's; unreadable recipe versions;
- a substrate concentration at or above the Si atom density, $`5\times10^{22}~\mathrm{cm^{-3}}`$.

Wet oxidation below 900 °C runs with an `ExtrapolationWarning`; the figures shade it.

## Repository layout

```text
src/oxidation_kinetics/           the library; no printing or plotting at import
src/oxidation_kinetics/data/      parameter sets, provenance records, example recipes, reference/ (measurements and
                                  SUPREM-IV runs used only for comparison)
src/oxidation_kinetics/interactive.py  plot functions for the notebooks (matplotlib inside them)
src/oxidation_kinetics/views.py         curves and tables of the live page (no matplotlib); viewkit.py formats them
src/oxidation_kinetics/paperstyle.py   figure settings, identical in the three repositories
examples/                         YAML recipes; notebooks/
scripts/make_figures.py           every figure in docs/figures/ and the V5 text report
scripts/make_demos.py             the three GIFs
scripts/make_site.py              data files of the live page; its tabs and controls are in site_config.py
site/                             live page, published by .github/workflows/pages.yml
scripts/legacy/                   the standalone v1 scripts
validation/                       SUPREM-IV.GS runs and comparison table
docs/                             models.md, parameter_sets.md, figures/ (PNG, GIF; PDF in figures/pdf/)
tests/                            pytest suite; tests/data/ holds the measured points and expected reports
specs/                            one spec per milestone (O1-O8)
```

## Testing

```bash
pip install -e ".[dev]"
ruff check .
pytest -q
```

CI runs ruff and pytest on Python 3.10-3.13, the example recipe, the v1 scripts (report diffed), regenerates every
figure and diffs the text report against `tests/data/figures_report_expected.txt` (gate V5; pixels are not
compared), and rebuilds the GIFs. Figures use LaTeX when installed (`PAPERSTYLE_USETEX=0` turns it off); the report
is the same either way. The HDF5 tests skip without h5py.

## Checked numbers, units and uncertainty

Each constant has a record: source, page, table cell, the text as printed and its units.
`python scripts/check_provenance.py --list` rebuilds each chain from that text to the value in use (unit conversion
with pint) and lists every untraced, mismatched, unverified or disputed number; the test suite fails on a new one.

`oxidation_kinetics.typed` takes and returns quantities with units; `Q_(1273.15, "K")` and `Q_(1000, "degC")` give
the same oxide, and a bare number or a length in place of a time is refused:

```python
from oxidation_kinetics.typed import thickness
from oxidation_kinetics.units import Q_
thickness(Q_(1, "h"), Q_(1000, "degC"), "dry").to("nm")     # 38.6 nm
```

`oxidation_kinetics.uncertainty.dg_thickness` carries each source's printed uncertainty into the result and names
inputs whose source prints none. The model equations are re-derived with SymPy in `tests/derivations/`, without
importing the package, and compared with it in `tests/test_derivations_vs_code.py`.

## Provenance, decisions and the suite

[`PROVENANCE.md`](PROVENANCE.md): source and status word of every constant. [`DECISIONS.md`](DECISIONS.md): every
choice a source left open, append-only. [`specs/`](specs/): the milestone specs the code implements.
[`CHANGELOG.md`](CHANGELOG.md): versions (tag v0.0.N = package 0.0.N).

```mermaid
flowchart LR
    OX["Oxidation (this repository)<br/>oxide growth, OED"] -->|thermal_history.json| IMP["Implant<br/>profiles, anneal, TED"]
    OX -->|structure.h5 + JSON| DEV["Device<br/>Poisson, drift-diffusion, C-V"]
    IMP -->|structure.h5 + JSON| DEV
```

The repositories never import each other. This package writes `thermal_history.json` (growth rate and OED
supersaturation, with the conventions they were computed under) for the implant repository, and `structure.h5` with
its JSON sidecar for the device repository.

Cite with [`CITATION.cff`](CITATION.cff) and cite the physics sources in `PROVENANCE.md`. Licence: MIT
([`LICENSE`](LICENSE)).

## References

1. J. D. Plummer and P. B. Griffin, *Integrated Circuit Fabrication: Science and Technology*, chapters 6-7 (ICF).
2. B. E. Deal and A. S. Grove, "General relationship for the thermal oxidation of silicon," *J. Appl. Phys.*
   **36** (1965) 3770.
3. J. D. Plummer, M. D. Deal and P. B. Griffin, *Silicon VLSI Technology*, Table 6.2 (web draft; register C-05).
4. H. Z. Massoud, J. D. Plummer and E. A. Irene, "Thermal oxidation of silicon in dry oxygen: growth-rate
   enhancement in the thin regime, I," *J. Electrochem. Soc.* **132** (1985) 2685. $`C_2`$, $`L_2`$ (Table I).
5. H. Z. Massoud, J. D. Plummer and E. A. Irene, dry-oxidation kinetics, *J. Electrochem. Soc.* **132** (1985),
   Table III and Arrhenius fits.
6. H. Z. Massoud and J. D. Plummer, *J. Appl. Phys.* **62** (1987); time form, Fig. 5 data.
7. D. A. Antoniadis and I. Moskowitz, "Diffusion of substitutional impurities in silicon at short oxidation
   times," *J. Appl. Phys.* **53** (1982) 6788.
8. L. N. Lie, R. R. Razouk and B. E. Deal, "High pressure oxidation of silicon in dry oxygen," *J. Electrochem.
   Soc.* **129** (1982) 2828.
9. SUPREM-IV.GS B.9305, Stanford University 1993; public source `github.com/cogenda/Suprem4`, commit `eb25a07`.
10. P. M. Fahey, P. B. Griffin and J. D. Plummer, "Point defects and dopant diffusion in silicon," *Rev. Mod. Phys.*
    **61** (1989) 289-384. OED orientation dependence.
11. CODATA 2022 recommended values, NIST SP 961 (2024). Boltzmann constant.

These are the main sources. Every source, with what it supplies: [`PROVENANCE.md`](PROVENANCE.md), section Sources.
