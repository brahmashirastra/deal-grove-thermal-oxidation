# Limitations

- No independent measured validation yet. The Fig. 5 and AM82 comparisons use data that the parameters came from.
- Parameter uncertainties are mostly unpublished or not read, so `uncertainty.py` can report zero spread.
- Chlorine ambients, heavy-doping enhancement and two-dimensional or stress effects are not modelled; doping is ignored.
- `recipe_monte_carlo_from_file` covers one isothermal wet soak followed by inert steps, from bare silicon.
- Not every public function checks every input range.
