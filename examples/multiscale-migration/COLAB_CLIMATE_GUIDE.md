# Running the migration model in Google Colab

The English notebook is GOS+Multiscale+Migration+Model.ipynb and the Spanish
notebook is Spanish+GOS+Multiscale+Migration+Model.ipynb, both in
examples/multiscale-migration. Both use the same climate model, parameter
defaults, and four export formats. Spanish explanatory text is included in
the Spanish notebook; variable names and code-generated labels remain in English.

1. Open the notebook in your preferred language using the link supplied by your instructor.
   In Colab, select File > Save a copy in Drive. Work in your copy.
2. Select Runtime > Run all. Allow access to your Google Drive when Colab
   requests it. On the first run, the notebook copies the GOS repository to
   My Drive/GOS_Climate and installs its Python dependencies. No ZIP upload
   or command-line testing is required.
3. Wait for the maps and the message "Saved expected immigration, emigration,
   and net migration, plus sampled demand." The notebook will show the
   previous and revised classroom calculations on the same 137 countries,
   with identical factor weights and scenario edits.
4. Open My Drive/GOS_Climate/examples/multiscale-migration/data to find
   climate_default_immigration.xlsx, climate_default_emigration.xlsx,
   climate_default_net_migration.xlsx, and climate_default_sampled_demand.xlsx.
   The first three are expected migration estimates. The last one is one
   random allocation of demand across destinations, not actual migration.
5. To try a new scenario, change the skill slider or an example line in
   "Editing Variable Values" ("Edición de los valores de las variables" in Spanish).
   Remove its leading #, change the country
   code/value, and choose a new run_name (letters, numbers, hyphens, or
   underscores). Then select Runtime > Run all again. You can also edit
   delta, gamma, rho, or alpha weights in their labeled sections; each group
   must be nonnegative and sum to 1. Use "Comparing 2 countries" to change
   which migration pair appears in the diagram.

Scenario and weight controls are grouped near the top, before "Calculate the
scenario" ("Calcular el escenario"). The later sections let you inspect the
inputs and factor values used in that calculation. After changing any controls,
select Runtime > Run all so the displayed results and exports stay consistent.

Enter unemployment as a fraction: 0.09 means 9%. When comparing language
versions, use distinct run_name values if you want to preserve both sets of
files, since both versions use the same Drive checkout and export naming scheme.

The notebook writes results to your Google Drive. Rerunning with the same
run_name replaces those four result files; change the name to keep prior runs.
The revised model uses the published origin-based flow equations and median
RTS cost multiplier. Expected emigration cannot exceed 15% of origin population.
There is no destination admissions limit; these are hypothetical scenarios,
not validated forecasts. The sampled output illustrates a random allocation
of rounded expected totals, not individual decisions or actual admissions.

The skill slider evaluates each country's earnings curve at one selected
skill/income-percentile index. A value of 80 does not include everyone below 80
or count the actual population at that percentile. Do not subtract two runs
to estimate a population subgroup. The median cost multiplier uses index 50
independently of the selected scenario skill.

If a run stops during setup, check the first error. If My Drive already has
an older GOS_Climate folder, rename it before running all again so the
notebook can obtain a fresh copy. This preserves your earlier files. If a Drive
mount fails while authorization is pending, finish authorization and run all
again. If Colab still appears stuck after an
interrupted installation, select Runtime > Disconnect and delete runtime,
then run all again.
