# SUPREM-IV.GS 1993 defaults: oxidation comparison (v0.0.1)

A code-against-code check (model-form spread), not validation against measurements. SUPREM-IV.GS (cogenda/Suprem4
`eb25a07`, Stanford 1993, public source) was compiled unchanged (only Makefile paths fixed) and run in 1-D with its default `modelrc`; numbers are quoted as "SUPREM-IV.GS 1993
default" and are not used as parameters anywhere in this package. Bands were fixed before the runs (pre-registration in
the private planning repo, research/1218/suprem4/PREREG.md); `oxidation_comparison.csv` holds every row.

| Regime | Our set | Ours / SUPREM-IV | Band | Reading |
|---|---|---|---|---|
| Wet, 900-1100 C, 30-240 min (12 recipes) | `icf` | 0.994 to 1.035 | 15 % | agree |
| Wet, same grid | `pdg2000_h2o` | 0.923 to 0.970 | 15 % | agree |
| Dry, below 30 nm (3 recipes) | `icf`, no thin term | 0.39 to 0.64 | 30 % | expected miss: SUPREM-IV adds its own thin-oxide rate by default |
| Dry, below 30 nm | `icf` + `massoud_1985` | 0.96 to 1.06 | 30 % | agree |
| Dry, above 30 nm (9 recipes) | `icf`, no thin term | 0.65 to 0.98 | 15 % | thin-term memory still showing at 900-1000 C |
| Dry, above 30 nm, in Massoud's range | `icf` + `massoud_1985` | 1.04 to 1.19 | 15 % | one miss, 1000 C 240 min (1.19, 1500 A): the thick-oxide excess D-30 already warns about |

All runs: <100> Si, 1 atm, bare silicon (ours start at 0; SUPREM-IV's model file starts at 10 A). The `massoud_1985`
set refuses 1100 C (outside 800-1000 C); those rows say so.

## Rerun (v0.0.1)

`validation/suprem4gs/run_suprem4.py` reruns every SUPREM-IV.GS case behind the comparison figures and writes them to
`src/oxidation_kinetics/data/reference/`; it stops if an earlier SUPREM-IV value is not reproduced
(`tests/test_reference_data.py` checks the stored files the same way).

Build (Linux, 32-bit: a 64-bit build compiles but crashes): clone `https://github.com/cogenda/Suprem4`, check out
`eb25a07`, install `gcc-multilib gfortran-multilib`, set in the top `Makefile` `CC = gcc -m32 -fcommon -std=gnu89 -w`
and `FC = gfortran -m32 -std=legacy`, remove the `/usr/include/*.h` dependencies from `src/*/Makefile`, create
`src/arlib/` and `bin/`, then `SUPREM4_HOME=$PWD make depend install`. No source file is changed.

    SUPREM4_HOME=/path/to/Suprem4 python validation/suprem4gs/run_suprem4.py
