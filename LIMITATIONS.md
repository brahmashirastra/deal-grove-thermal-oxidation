# Limitations

- No independent measured validation yet. The Fig. 5 and AM82 comparisons use data that the parameters came from.
- Parameter uncertainties are mostly unpublished or not read, so `uncertainty.py` can report zero spread.
- Chlorine ambients, heavy-doping enhancement and two-dimensional or stress effects are not modelled; doping is ignored.
- `recipe_monte_carlo_from_file` covers one isothermal wet soak followed by inert steps, from bare silicon, with the step before
  the soak ending at the soak temperature. It samples temperatures 8 C either side of the soak, so a `massoud_1985*`
  recipe soaking within 8 C of the 800-1000 C limits is refused.
- Not every public function checks every input range.
