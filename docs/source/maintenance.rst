Maintaining the teaching workflow
=================================

Two audiences
-------------

Research interns develop GOS and contribute pull requests. Economics classroom
students work in individual Google Colab notebook copies, changing parameters
and comparing immigration, emigration, and net migration. They do not need a
local development environment or GitHub write access.

The primary teaching entry points remain the English and Spanish notebooks in
``examples/multiscale-migration/``. The older agent-based migration examples and
the Schelling notebook are historical or experimental, not the supported
classroom baseline.

Maintenance checks
------------------

The repository includes a Python 3.12 environment with exact dependency
constraints, pytest checks, and a Sphinx documentation build. See
`CONTRIBUTING.md <https://github.com/crcresearch/GOS/blob/master/CONTRIBUTING.md>`_
for commands and the contribution process.

The notebook harness executes computational cells against temporary copies of
the bundled data. It adapts the Colab setup cells and omits inline display.
It checks both language versions, country/matrix alignment, finite nonnegative
flows, aggregate net conservation, and spreadsheet exports. The offline map
check draws the bundled country geometry and colorbar without downloading
Natural Earth backgrounds.

Known limits
------------

* Local execution does not verify Google Drive authentication, Colab setup,
  widgets, or runtime restarts. A real Colab run remains required before a
  classroom release.
* The immigration export currently adds one per country. Tests record this as a
  strict expected failure until a coordinated notebook correction is reviewed.
* Population scaling, matrix orientation in economic expressions, skill-level
  interpretation, and predictive accuracy require scientific review. A green
  infrastructure check does not approve these assumptions.
* The public library provides ``World``, ``Neighborhood``, and the placeholder
  ``Agent``. The historical ``Globe`` implementation is archived and is not part
  of the current public interface.

Classroom release acceptance
----------------------------

Use a fresh personal Drive copy to run the baseline, edit one parameter, compare
the results, and export distinguishable scenarios. Confirm that rerunning setup
preserves notebook edits and earlier exports. Check maps, country-pair results,
and recovery instructions. A future versioned teaching release should keep its
notebook, dependencies, input data, and guide consistent throughout an assignment.
