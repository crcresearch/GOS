# English student notebook model choices

The English GOS+Multiscale+Migration+Model.ipynb remains the student entry
point. The Spanish notebook and input workbooks remain unchanged. The
notebook calls data_loader.py, model_core.py, and sampling.py, then displays
the results in its original teaching sections, maps, country comparison,
and Excel exports.

| Topic | Default in the English notebook |
| --- | --- |
| Country sample | 137 countries with complete baseline inputs, including FSM, ROU, TLS, VEN |
| Kiribati ND-GAIN | Mean of observed scores in the model sample, logged on each run; original file unchanged |
| Passport | Destination rank: a lower (more welcoming) rank lowers cost |
| Climate | Each destination-minus-origin score difference divided by the largest observed pairwise difference for that score |
| Climate combination | Historical rho1 times CO2 difference plus rho2 times (1 minus ND-GAIN difference); with default rho2 of 0.7 the diagonal is 0.7 |
| Cost | Historical weighted cost and origin beta; factors are not clipped to 0–1 |
| Migration | Historical destination-population demand equation, with no origin or admissions cap |
| Sampling | Seeded multinomial draw of each origin's rounded demand across destinations; separate from expected-flow maps and exports |

Default climate weights are 0.2 distance, 0.5 migration history, 0.1
language, 0.1 political barriers, and 0.1 climate. The baseline comparison
uses historical weights 0.3, 0.5, 0.1, and 0.1, with no climate and
historical origin-aligned Passport Index. Both runs use the same edited
country data and skill setting. These two rows differ in multiple choices:
their difference must not be described as the isolated effect of climate.

The historical demand equation can yield origin demand above origin
population; six origins do so in the current 137-country climate run.
This reflects the economic demand signal discussed with Dr. Brenner, not
feasible migration. No extra clipping of political barriers or Cost was
introduced. The English notebook keeps its historical +1 convention for
immigration maps and exports; comparison totals use unadjusted model demand.

## Developer verification

From this directory:

    python -m pytest -q tests
    python reconcile_notebook_equations.py

Reconciliation reads the frozen original English notebook in reference/,
the unchanged Spanish notebook, and the August 2024 climate reference. It
compares 29 historical equation components on aligned data. It is not an
end-to-end equivalence proof for the original gos.World execution. A fresh
Colab run of the actual student notebook, maps, editing example, and exported
files is required before presenting the revised guide to students.
