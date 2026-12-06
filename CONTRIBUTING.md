# Contributing to GOS

Research interns develop code and submit pull requests. Economics classroom
students use personal Google Colab notebook copies and change parameters; they do
not need the developer setup below.

## Developer setup

Use Python 3.12 for the reproducible maintenance environment. From a fresh clone:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt -c constraints-py312.txt
python -m pip check
pre-commit install
python -m pytest -q
python -m sphinx -W --keep-going -b html docs docs/_build/html
```

The constraints file records exact package versions for this test environment.
It does not claim that the current notebook's Colab installer uses those versions.
Do not apply it to an arbitrary preinstalled Colab runtime without testing that
runtime. Both classroom notebooks install the checkout's `requirements.txt`
in Colab; they no longer apply a separate Shapely 1.8.0 downgrade. The review
used a pinned PR checkout in temporary Colab storage. A fresh, unmodified
Drive setup remains a release check after the PR is integrated.

Run tests from the repository root. No editable package installation is needed.
Keep runtime dependencies in `requirements.txt`; put test/documentation tools in
`requirements-dev.txt`. When upgrading dependencies, regenerate the constraints
from a clean Python 3.12 environment and run both local and GitHub checks.
The pandas upper bound preserves the notebooks' current positional indexing
behavior pending a coordinated migration.

## What the checks establish

- Library tests exercise exports, serialization, country translation, and
  intersection of both axes of pairwise matrices.
- Both language versions of the multiscale notebook run against copied data in
  temporary directories. Colab setup/path/warning cells are explicitly checked
  and adapted, and inline display is omitted. All other code cells execute.
- The harness checks matrix alignment, finite/nonnegative flows, aggregate net
  conservation, and exported workbook contents. These are structural and numeric
  consistency checks, not evidence of economic predictive accuracy.
- The known `+1` in immigration exports is a strict expected failure for each
  language. A future notebook correction should remove those expected-failure
  markers and pass conservation normally.
- The map smoke test draws bundled country shapes and the colorbar. It omits
  external Natural Earth backgrounds so automated tests work without downloads.

A setup-cell change should fail the harness until its adaptation is reviewed.
Do not bypass a new failure just to get a green check. Confirm a check can detect
the defect it is intended to catch, using a known bad fixture or the unfixed code.

Before a classroom release, separately test a fresh personal Drive copy in Google
Colab: initial setup, restart if needed, baseline run, maps, parameter changes,
country-pair comparisons, exports, and preservation of prior scenario files. The
local tests do not establish Drive authentication or Colab interaction behavior.

## Pull requests and review

Create a feature branch from current master and keep changes focused. Preserve
the author credit of students and other contributors. Include the problem,
resulting behavior, tests, and any remaining limitations in the pull request.
For substantive AI work, record the model identity actually exposed by the tool,
provider, execution surface, and date; do not guess a hidden model version.

Paul Brenner approves economic equations, factor defaults, and interpretation.
New factors should document units, source years, country coverage, normalization,
and the neutral-factor case, then compare baseline and contrasting scenarios.
Keep the English and Spanish computation consistent.

For classroom calculations, `model_core.Parameters()` defines the defaults and
`run_model()` is the authoritative entry point. Historical research helpers
must select `legacy_parameters()` explicitly. Notebook factors should display
returned model components, not duplicate the equations.

Edit shared code in the English notebook and translate explanatory Markdown in
both notebooks. From `examples/multiscale-migration`, run
`python sync_notebooks.py --write`, then `python sync_notebooks.py --check`.
The synchronization tool preserves Spanish text and rejects structural drift;
CI runs the check and both notebook execution tests.

The interns' factor contribution has been merged; they now focus on testing
and economic review. Maintenance may include the classroom notebooks, while
preserving supported imports, data formats, and dependencies. Coordinate any
new overlapping contributions and keep both notebook languages synchronized.

Agents may commit and push branches and open pull requests. Maintenance auto-merge
is permitted only after human approval and passing required checks. Repository
settings changes require Paul's approval; direct pushes to master and force
pushes are not permitted. Follow `AGENTS.md` for the repository convention.

## Documentation

Build with the Sphinx command above. Do not use the root Makefile's `gh-pages`
target in a working checkout: it invokes `git clean -fxd`, which removes untracked
and ignored files. Publishing documentation is a separate reviewed operation.
