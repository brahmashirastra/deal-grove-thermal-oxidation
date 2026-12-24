# Changelog

All notable changes, in the [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) layout. Versions are v0.0.0, v0.0.1,
..., one per batch of updates; tag `v0.0.N` = package version 0.0.N. v0.0.0 is the code as of 2026-12-12 (main at
PR #15), whose package metadata still reads 2.0.0 from the earlier numbering (sections [2.0.0] and older below; that
number was never tagged).

## [Unreleased]

## [v0.0.2] - 2026-12-22

### Added
- `oxidation_kinetics.views`: one function per tab of the live page. Each returns curves, points, tables, validity and sources as a
  plain dictionary, without matplotlib (`viewkit.py`, identical in the three repositories). `tests/test_views.py` holds
  them to the notebook figures and the README.
- Validation tab: Deal and Grove 1965 (103 points) and Massoud and Plummer 1987 (16 points);
  median and worst deviation per data set, then the selected set point by point.

### Changed
- Live page redesigned as a workbench: conditions, plot with the deviation from measurements, results, validity range and
  sources. Tabs: growth, thin oxide, parameter sets, recipe, capability, OED and validation.
  Export CSV, Copy link (conditions in the URL), Cite, and the Python call that gives the same result.
- The page uses the palette, dash order and concentration map of the README figures; `tests/test_site.py` compares them.
- The page opens with every tab already computed at build time (`site/defaults.json`) and recomputes with the package
  once Pyodide has loaded. It no longer downloads matplotlib; fonts are served from `site/fonts/` (IBM Plex, OFL).
- Refused combinations show the package's own reason.
- Labels of horizontal lines sit below the line, clear of the marker's label.

## [v0.0.1] - 2026-12-20

One release for the work first planned as three (branches v0.01 and v0.02, PRs #16 and #17, and the planned v0.03; D-35).

### Added
- Comparison with measurements and SUPREM-IV.GS (README section, Figures 13-15): Deal and Grove 1965 (111) data,
  Massoud and Plummer 1987 thin-oxide data and the 24-recipe SUPREM-IV grid, each with this package under the same
  conditions. SUPREM-IV.GS (cogenda/Suprem4 `eb25a07`, compiled unchanged) is rerun by
  `validation/suprem4gs/run_suprem4.py`, which reproduces every 2026-12-18 SUPREM-IV value; results ship in
  `src/oxidation_kinetics/data/reference/` and load through `oxidation_kinetics.reference`.
- `validation/suprem4gs/`: oxidation against SUPREM-IV.GS 1993 defaults on 24 recipes (dry and wet, 900-1100 C,
  30-240 min), bands fixed before the runs. Wet `icf` within 4 %; dry within 6 % below 30 nm with the Massoud term.
- OX-V1: Deal-Grove 1965 figure points and deviation tests (consistency only).
- `tests/test_l0_ode_vs_analytic.py`: the ODE integrator matches closed-form Deal-Grove to 1e-6 (worst 1.5e-11
  over 24 recipes).
- `tests/test_reference_data.py`: shipped reference copies identical to the test data; SUPREM-IV data reproduce the
  2026-12-18 table.
- Live page: two panels, `measured_comparison` (Deal-Grove 1965, Massoud 1987 and the SUPREM-IV grid at one
  temperature, with the deviation) and `oed_enhancement` (AM82 eq 5a and eq 17 against Table I). Every panel now has
  a typed input beside each slider, numeric readouts under the figure, Reset, Copy link (state in the URL) and PNG,
  and redraws at most once per drag step. The page code is shared with the implant and device repositories.

### Changed
- `PROVENANCE.md` Sources is now a table of every work the code, data, tests, figures and README cite (12 rows), with
  its library key and what it supplies; earlier it listed only the main sources. `tests/test_provenance_sources.py`
  fails when a data file cites a key the table lacks.
- Package version 0.0.1.
- README rewritten: terse, equations in LaTeX, figures shown at widths proportional to their physical size, a
  comparison section, the suite diagram, references.
- GIFs rendered at 1000 px width (were 600 px).
- Thermal-history export and OED record frozen for the device code (D-34, now at v0.0.1; D-35).
- The exported OED supersaturation states its f_I set, K set and Si-consumption basis; substrate doping at or above
  5e22 cm^-3 is refused; README scope section (D-32).

### Fixed
- Provenance: every BROKEN, INCOMPLETE and UNVERIFIED record cleared (page images read 2026-12-18: ICF PDF p.257,
  258, 262, 265, 405; AM82 PDF p.7). Two design constants get their entry (D-33). The silicon-consumption fraction is
  recorded as its own calculation, 2.2e22 / 5e22 = 0.44, with the dispute kept: ICF Fig. 6.4 prints a 2.2x
  expansion (0.4545), and no ICF page prints 0.44.
- Figure 5 report source line said a 20 A start; the data and the figure use 12.5 A. README Fig. 5 text said 7.9 %;
  the worst point is 7.8 %.
- Figure 6: the first ambient label was cut by the frame. Figure 8: contour labels cut by the frame are dropped.
  Figure 9: LSL and USL labels moved off their lines. Recipe GIF: the oxide-thickness label sat in the silicon;
  the cross-section now labels SiO2 above the film and Si below. Massoud GIF: the key no longer crosses the moving
  marker.
- `ruff check .` failed on a 2026-12-18 test file (line length), so CI on that branch would have failed.

### Not run
- OX-V3/OX-V4 (Dutta 1991, Muduli 2020 thin-oxide data): core.ac.uk refused the cloud browser at its bot check.
  Pre-registered bands stand for when the PDFs arrive.

## [v0.0.0] - 2026-12-12 (everything below, up to PR #15)

### Added
- Opt-in `massoud_thick="crossover"` (simulate_isothermal, final_thickness, time_for_thickness_numeric, simulate_recipe): a `massoud_1985*` set hands its dry B, B/A over to the Deal-Grove set past 650 A. Off by default; the warning (D-30) stays the default until the maintainer picks. D-31.
- Provenance records for every constant and a checker that rebuilds each chain from the printed text (`scripts/check_provenance.py`); unit-typed functions in `typed.py` (pint); SymPy re-derivations in `tests/derivations/`; source uncertainties carried into results (`uncertainty.py`). D-25.

### Fixed
- `massoud_1985*` sets warn when dry oxide grows past 650 A, the thickest oxide Massoud fitted his B on; past it they run 15-30 % thicker than Lie 1982 thick dry data. D-30.
- OED export gives no value for non-(100) wafers (AM82 measured (100) only); every recipe step is refused above the silicon melting point or below absolute zero, and inert steps outside 700-1200 C warn; README Fig. 2 caption corrected (limits cross at A²/B). D-29.
- The Monte Carlo and tornado now use the named parameter sets; before, they always ran `icf` whatever the recipe chose. New `recipe_monte_carlo_from_file` reads sets, orientation and pressure from the recipe. D-28.
- Negative time or thickness and non-positive pressure are refused in the direct functions too. D-28.
- README Fig. 5 text now matches the 12.5 A start of the figure (worst point 7.8 %, not 3.2 %).
- AM82 Table I: third boron time is 15 min (was 20); arsenic 60-min supersaturation is 3.36 (was 3.16). D-27.

### Changed
- Deal-Grove sets refuse temperatures outside 700-1200 C; time must be positive and the start thickness not negative. The Fig. 5 comparison starts at the printed native oxide (10-15 A) and is labelled a consistency check. D-27.
- `CLAUDE.md` and `.agent/` (notes for coding agents) removed.
- PDF copies of the figures moved to `docs/figures/pdf/`; the unused `.binder/` setup removed; README, docstrings and comments trimmed to describe what each part does.

## [2.0.0] - 2026-12-03

### Added
- A live slider page on GitHub Pages (https://brahmashirastra.github.io/deal-grove-thermal-oxidation/): `site/` runs the package in the browser with Pyodide, built by `scripts/make_site.py` and `.github/workflows/pages.yml`; README links to it in place of the Colab and Binder buttons.
- Package `oxidation_kinetics` in `src/` with ruff, pytest and CI; the v1 scripts `deal_grove_oxidation.py` and `oed.py` remain as thin adapters (O1).
- Recipes as YAML data in `examples/`, validated by a JSON schema; `run_recipe` returns a provenance block with set names, sources, constants mode and recipe hash (O2). Recipe schema 1.1 adds the optional `conditions.substrate` (O8).
- Named Deal-Grove parameter sets (`icf`, `pdg2000`, `pdg2000_h2o`, `pdg2000_wet_o2`) and thin-regime sets (`massoud_1985`, `massoud_1985_fit`, `icf_massoud`, `none`), with every value in `src/oxidation_kinetics/data/` beside its source (O3, O4).
- Massoud-Plummer 1987 time form (`thin_form: time_1987`) for the isothermal API (O4).
- Thin-regime benchmark against eye-read Massoud 1987 Fig. 5 points (O5).
- OED takes a thin set; named f_I sets `am82` and `icf` (O6).
- Monte Carlo samples and Cpk results carry their scenario (`A_whole_recipe`, `B_isothermal_soak`); samplers take a `numpy.random.Generator` (O7).
- Suite export: `structure.h5` + `structure.json` sidecar and `thermal_history.json` (`oxidation_kinetics.io`), unit adapters (O8).
- `CITATION.cff`, this changelog.
- `oxidation_kinetics.interactive` (plot functions that return a Figure), the slider notebook `examples/notebooks/explore_oxidation.ipynb`, Colab and Binder setup; README rewritten, longer notes in `docs/models.md` and `docs/parameter_sets.md` (D-19).
- One regenerated figure set (`scripts/make_figures.py`, twelve figures in `docs/figures/`, shared style with the implant repo, V5 text report) and three animated demos (`scripts/make_demos.py`, GIF) (D-18).

### Changed
- Layout (D-17): v1 adapters and the v1 report code in `scripts/legacy/` (same printed output; legacy figures go to `build/legacy_figures/`), figures in `docs/figures/`; `requirements.txt` removed, `pyproject.toml` is the one dependency list with extras `plot`, `export`, `interactive`, `all`, `dev`; example recipes ship in the wheel (`oxidation_kinetics.examples`).
- Constants mode `exact` (CODATA 2022 k_B, T + 273.15) is the default (D-5).
- A recipe that names no thin set uses `massoud_1985` (D-4); v1 calls (`use_massoud=True`) keep `icf_massoud`, so the v1 text report and `python oed.py` output are unchanged.
- Out-of-range inputs raise `RefusalError` (a `ValueError`).
- Figures and demos in a paper style set in Computer Modern (LaTeX when installed), written as PDF and PNG through the shared `oxidation_kinetics.paperstyle`; captions and sources moved from inside the figures to the README; the V5 report has caption and source lines instead of titles (D-20).
- README cites plummer2023icf (Cambridge University Press, 2023), not 2022 (C-09); every Cpk quote names its scenario (C-24).

### Removed
- The built-in recipe function in `src/`; the recipe lives in `examples/example_wet_1000C.yaml`.

See `DECISIONS.md` (D-1 to D-19) for every choice and `PROVENANCE.md` for the source of every number.
