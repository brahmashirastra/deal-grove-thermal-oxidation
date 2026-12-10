# Disputes

Places where sources give different values. The default is stated; the other value is not used unless named.

| Item | Default | Other value | Effect |
| --- | --- | --- | --- |
| Silicon consumed per unit oxide | 0.44 (rounded density ratio) | 0.455 (from a thermal-oxide density of 2.27 g/cm3) | consumed depth changes by 0.015 of the oxide thickness |
| Wet rate constants | `icf` | `pdg2000_h2o`, `pdg2000_wet_o2` | at 1000 C, 150 min, example recipe: `pdg2000_h2o` gives 703.7 nm against 740.6 nm |
