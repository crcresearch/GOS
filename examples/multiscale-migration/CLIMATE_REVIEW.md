# Student notebook model choices

The English GOS+Multiscale+Migration+Model.ipynb and Spanish+GOS+Multiscale+Migration+Model.ipynb
use identical computation cells. The Spanish explanations are translated; code
identifiers, printed labels, and export formats stay consistent across languages.
The input workbooks remain unchanged. Both notebooks call data_loader.py,
model_core.py, and sampling.py, then display the teaching sections, maps,
country comparison, and Excel exports.

| Topic | Default in both student notebooks |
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
population; the comparison table reports the count for the selected scenario.
This reflects the economic demand signal discussed with Dr. Brenner, not
feasible migration. No extra clipping of political barriers or Cost was
introduced. Both notebooks keep the historical +1 convention for
immigration maps and exports; comparison totals use unadjusted model demand.

## Model decisions and language alignment

On December 4, 2026, Paul approved retaining the economic-demand interpretation,
destination passport alignment, provisional mean imputation for Kiribati, the
0.2/0.5/0.1/0.1/0.1 cost weights, and a common model for both language versions.
Maximum-difference climate scaling is retained as the closest structural match
to the model's normalized, weighted factors; this update does not introduce a
new climate equation. The 0.3/0.7 internal climate mix remains separate from the
overall climate weight of 0.1.

The historical Spanish notebook has been preserved in reference/ alongside the
historical English notebook. Reconciliation continues to use those frozen
references; updating the classroom language version must not redefine the
historical baseline. Earlier notes describing Spanish as the live historical
model are superseded by this alignment.

## Developer verification

From this directory:

    python -m pytest -q tests
    python reconcile_notebook_equations.py

Reconciliation reads the frozen original English and Spanish notebooks in
reference/, and the August 2024 climate reference. It
compares 29 historical equation components on aligned data. It is not an
end-to-end equivalence proof for the original gos.World execution. A fresh
Colab run of the actual student notebook, maps, editing example, and exported
files is required before presenting the revised guide to students.
