# Working on GOS

## Project workflow

GOS has two audiences: research interns contribute code through pull requests;
economics classroom students change parameters in personal Google Colab notebook
copies. Keep developer instructions separate from the classroom workflow.

Push convention: agents may implement, commit, push feature branches, and open
pull requests. Do not push directly to `master`. Maintenance pull requests may
auto-merge only after human approval and passing required checks. Repository
settings changes require Paul Brenner's approval. Paul also approves changes to
economic equations, model interpretation, and factor defaults. Never force-push.

Record substantive agent contributions with the actual available model identity,
provider, execution surface, and date in commit metadata. Preserve other authors'
attribution when reusing their work.

## Current coordination boundary

The interns' climate contribution has been merged. They now focus on testing
and discussions with the economics professor; no further intern code changes
are expected. Maintenance may include `examples/multiscale-migration/` while
preserving supported imports, input formats, and dependencies. Read current
remote state before starting and before publishing work; do not overwrite
concurrent edits. Economic-model changes still require Paul's authorization.
The GitHub code base is frozen while classroom student projects are active.
During refactoring, preserve current model results and weights until faculty
feedback explicitly authorizes an economic change.

## Verification

Follow `CONTRIBUTING.md` for the tested environment and checks. Use temporary
copies for notebook execution so source datasets and classroom outputs remain
untouched. A local computation check is not a Google Colab acceptance test or
scientific validation. Record those distinctions in pull requests.
