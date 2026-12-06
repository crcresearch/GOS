# Frozen equation references

These files are test evidence, not classroom entry points. Do not regenerate or
reformat them when changing the active model or the translated notebooks.

`model_core_a042102.py` is an exact snapshot of `model_core.py` at commit
`a04210253799669b91f3acc278c82be3eaf2b92f`, before the classroom-entry/notebook
refactor. The preservation tests load it under a separate module name and compare
full factor matrices, costs, flows, and vectors against the active implementation.
It is never imported by classroom calculations. Updating this reference would
require an explicitly approved model change, not a formatting or refactoring pass.

The original English/Spanish notebooks and August 2024 climate notebook remain
the earlier sources for legacy equation reconciliation.
