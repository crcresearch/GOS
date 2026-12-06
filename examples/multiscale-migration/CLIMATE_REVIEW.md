# Classroom model choices and comparison

The English and Spanish classroom notebooks use identical computation cells.
The authoritative calculation is `run_model(inputs, parameters)`. Both a bare
`run_model(inputs)` and `Parameters()` select the same classroom defaults.
`classroom_parameters()` is a compatibility alias, not a separate specification.
Frozen-reference research calculations use explicit `legacy_parameters()`;
they cannot be selected accidentally by omitting classroom parameters.

Both notebooks collect scenario and weight edits before calling the model once.
Their teaching sections display the returned factor matrices and vectors rather
than recalculating them. The previous-model comparison is an explicit second
calculation. With a zero climate weight, the notebooks request the inactive
climate components for display without adding them to cost or migration.

## Approved revision: 5 December 2026

Following faculty review and Paul's implementation authorization, the classroom
model now uses the 2023 paper's Eqs. 21-23 and median RTS beta. All factor weights,
factor functions, country inputs, climate settings, and imputation rules remain
unchanged from pre-revision commit `c019df07a9dacf5c610170c8609323abf76da83d`.

For nonnegative net economic benefit `b[D,O]`, define `S[O] = sum_D b[D,O]`.
The published flow calculation is:

    rho[D,O] = b[D,O] / S[O]
    mu[O] = S[O] / max_O S[O]
    migration[D,O] = 0.15 * population[O] * mu[O] * rho[D,O]

Origins with no positive benefit send zero. If all benefits are zero, all flows
are zero. The previous denominator `+1` and destination-row normalization are
not part of this calculation. The multiplier 0.15 is retained from the previous
code, rather than newly calibrated. Expected emigration is at most 15% of origin
population. There is no destination admissions limit.

Beta is `A * exp(B * 50)`: the median of the monotonic RTS curve over the
0-100 percentile index. This interprets the paper's median-RTS wording as the
50th percentile, independently of the scenario's selected skill. The slider
still evaluates one skill value per run. It is not a cumulative population
model; subtracting runs does not identify population subgroups.

Source: [Dziadula et al. (2023)](https://doi.org/10.1007/s42001-023-00226-7),
beta definition on p. 1133 and Eqs. 21-23 on pp. 1134-1135. This revision does
not claim to restore every published factor definition or reproduce the paper's
original data and validation figures.

## Unchanged factors and inputs

| Setting | Value |
| --- | --- |
| Overall weights: distance / history / language / politics / climate | .2 / .5 / .1 / .1 / .1 |
| Political weights: passport / freedom | .1 / .9 |
| History weights: out-migration / enclave | .5 / .5 |
| Climate weights: CO2 / ND-GAIN complement | .3 / .7 |
| Country sample | 137; same aligned inputs |
| Kiribati ND-GAIN | Logged observed-sample mean; source file unchanged |
| Passport alignment | Destination welcoming rank |
| Climate scaling | Score differences divided by observed country-sample ranges |
| Climate combination | CO2 difference plus ND-GAIN complement, with the weights above |
| Migration-history scaling | Existing top-ten normalization and lower clipping |
| Cost | Existing weighted factors multiplied by origin beta; no new clipping |

Climate and political terms can exceed one. The model remains a hypothetical
fixed-skill scenario, not an empirically validated forecast or an annual flow
estimate. The sampled fourth workbook allocates rounded origin totals and is
not a forecast of actual admissions. The historical immigration `+1` export
convention is retained; comparisons below use unadjusted model vectors. Its
removal is a separate change, not one of these three approved choices.

## Comparing with the previous classroom model

The notebook's comparison holds edited inputs, selected skill and every factor
weight fixed. The previous column uses the pre-revision flow formula and RTS(82)
beta; the revised column uses published flows and RTS(50). Both include climate
and destination passport alignment. This replaces the less directly comparable
no-climate historical column. Frozen reference notebooks remain unchanged.

Run a reproducible staged comparison, including all countries and Mexico/U.S.
flows at skill indices 20, 50, 75, 80, 90 and 100:

    python compare_classroom_models.py --output-dir outputs/faculty_comparison

The script separates the flow change, beta change, and both together, records
parameters and input hashes, and checks equality of all five factor matrices.
It does not download observed migration or tune weights. At skill 100, the
previous global total is about 36.3 million; the revised total is about 580.7
million. All revised origins satisfy the 15% bound, but 28 destinations receive
modeled flows greater than their own populations. Restoring the origin-based
formula does not establish plausible destination capacities or predictive accuracy.
Review these results with the economics professor before classroom release.

## Developer and Colab verification

    python -m pytest -q tests
    python reconcile_notebook_equations.py

The frozen-reference comparison continues to exercise legacy mode. Tests for
the revised calculation include hand-calculated flows, zero incentives, origin
bounds, monetary-unit invariance, country ordering, median beta, and deliberate
negative controls. Both notebooks execute in local temporary directories and
have identical default and edited results. A current PR Colab review must select
that PR revision; the unmodified Drive setup clones the default branch. Before
release, check fresh Drive installation against the merged revision.

Older Drive checkouts are detected before imports if they lack the revised
classroom entry point. Rename the old `GOS_Climate` folder to preserve previous
results, then rerun setup for a fresh default-branch copy. External classroom
guides remain maintained by the economics teaching team.

## Maintaining the language versions

English is the canonical source for shared notebook code. Keep the cell types
and section order aligned, edit explanations in each language, and run:

    python sync_notebooks.py --write
    python sync_notebooks.py --check

The write command updates Spanish code only and clears stale code outputs;
translated Markdown is preserved. A structural mismatch is rejected rather
than guessed. CI checks synchronization and executes both language versions.
The refactor baseline `reference/model_core_a042102.py` is test evidence only.
Full-matrix regression tests compare its results at multiple skills and edited
scenarios; changing the frozen baseline is not part of routine refactoring.
