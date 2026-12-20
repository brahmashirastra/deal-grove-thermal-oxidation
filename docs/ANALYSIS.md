# Result analyses

One entry per result that needs explaining: a gap beyond a stated band, a disagreement between this package and
another code or a measurement, or a number quoted in the README. Append only; a later entry supersedes. Causes are
marked `tested`, `plausible` or `not checked`; a cause without a test is never stated as fact.

## A-1  2026-12-20  comparison  Deal and Grove 1965 data: this package and SUPREM-IV within 3-6 % median
Finding: median absolute deviation over points >= 300 A, dry (55 points): this package (set `icf`) 3.3 %, SUPREM-IV.GS
4.0 %; wet (42 points, 640 Torr H2O): 5.1 % and 5.4 %. `python scripts/make_figures.py --only fig13` (report block
fig13). The fixed band of OX-V1 (about 1-6 % per point) is missed by every set, Deal and Grove's own constants included.
Compared with: Deal and Grove 1965 Figs. 1-2 (103 points, two readers, 0.54 % rms in x, 0.52 % in t; tests/data); SUPREM-IV.GS
1993 default modelrc under the same conditions (code-against-code).
Why: repeat points in the printed figures differ by 7-8 % (median), larger than the band (tested: tests/test_validation_dg1965.py
docstring); the `icf` constants are of probable Deal-Grove origin (plausible; source chain not traced).
Verdict: expected difference between models; data scatter.
Significance: unquantified (the sets print no uncertainty). Consistency check only, not validation.
Action: documented (README comparison section, LIMITATIONS).
Status: closed.

## A-2  2026-12-20  thin  SUPREM-IV.GS reads 9-19 % below the Massoud 1987 Fig. 5 points
Finding: worst deviation from Massoud and Plummer 1987 Fig. 5, from 12.5 A: SUPREM-IV.GS -18.6 % (800 C), -8.8 % (900 C),
-11.2 % (1000 C); `massoud_1985` -7.8 %, -4.0 %, -2.8 %. Report block fig14.
Compared with: eye-read points (+/-5 A); SUPREM-IV.GS default `modelrc` thin-oxide term (thinox.0, thinox.e, thinox.l for
(100)), started with `oxide initial=0.00125`.
Why: SUPREM-IV's default thin-oxide coefficients differ from Massoud 1985 Table I (not checked: the modelrc values were
not traced to a source); the eye reading (+/-5 A, about 1-6 % of these thicknesses) does not cover the gap (tested by
size).
Verdict: expected difference between models.
Significance: SUPREM-IV is not a parameter source here; nothing in this package moves.
Action: documented (Figure 14).
Status: open (which source SUPREM-IV's defaults follow).

## A-3  2026-12-20  comparison  dry `icf` alone sits 2-61 % below SUPREM-IV on the 24-recipe grid
Finding: ratio this package / SUPREM-IV.GS, dry, 900-1100 C, 30-240 min: `icf` without a thin term 0.39-0.98;
`icf` + `massoud_1985` 0.96-1.19 (one point outside the 15 % band: 1000 C, 240 min, 1.19). Report block fig15;
validation/suprem4gs/oxidation_comparison.csv.
Compared with: SUPREM-IV.GS default `modelrc`, which applies its own thin-oxide rate and starts at 10 A.
Why: SUPREM-IV adds a thin-oxide rate by default (tested: the gap closes to 0.96-1.06 below 30 nm once the Massoud term is
on); the 1000 C, 240 min excess past 650 A is the thick-oxide behaviour of the Massoud B, B/A that D-30 warns about
(tested: the warning fires there).
Verdict: expected difference between models.
Significance: the README and recipes default to a thin set; `none` is documented as Deal-Grove only.
Action: documented (Figure 15, D-30).
Status: closed.
