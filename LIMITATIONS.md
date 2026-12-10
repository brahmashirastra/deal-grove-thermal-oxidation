# Limitations

- No independent measured validation yet. The Fig. 5 and AM82 comparisons use data that the parameters came from.
- Deal-Grove 1965 Figs. 1-2 (103 points, (111), consistency only): no set is inside the band fixed beforehand
  (about 1-6 %), and neither are the paper's own constants; repeat points there differ by 7-8 %. Median absolute
  deviation: dry `icf`/`pdg2000` 3.3 %, wet `icf` 5.1 %, `pdg2000_h2o` 3.9 %, `pdg2000_wet_o2` 6.5 %. Largest gaps are
  wet 920 C: `icf` -12 %, `pdg2000_h2o` -18 %, `pdg2000_wet_o2` -31 % (median). Details: `tests/test_validation_dg1965.py`.
- Parameter uncertainties are mostly unpublished or not read, so `uncertainty.py` can report zero spread.
- Chlorine ambients, heavy-doping enhancement and two-dimensional or stress effects are not modelled; doping is ignored.
- `recipe_monte_carlo_from_file` covers one isothermal wet soak followed by inert steps, from bare silicon, with the step before
  the soak ending at the soak temperature. It samples temperatures 8 C either side of the soak, so a `massoud_1985*`
  recipe soaking within 8 C of the 800-1000 C limits is refused.
- Not every public function checks every input range.
