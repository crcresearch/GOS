"""Repeatable missing-climate-data experiments and export helpers."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import json
import numpy as np
import pandas as pd

from model_core import (ModelInputs, ModelResult, Parameters, legacy_parameters, assert_unchanged_components,
                        impute_climate, run_model)

STRATEGIES = ("mean", "median", "minimum", "maximum", "complete_case")


def run_scenarios(data: ModelInputs, *, output_dir: str | Path,
                  params: Parameters = legacy_parameters(), write_full_matrices: bool = True):
    """Three controlled versions per missingness strategy.

    A: original weights, NO climate (weights sum to 1).
    B: climate-version nonclimate weights, NO climate (weights sum to .9).
    C: same weights as B with +.1 climate (weights sum to 1).
    B->C isolates adding climate; A->B isolates weight change.
    """
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    summaries, imputation_rows, countries_rows, component_checks = [], [], [], []
    results: dict[str, dict[str, ModelResult]] = {}
    missing_inventory = pd.DataFrame({"country": data.economy.index,
            "ND_GAIN_missing": data.nd_gain.isna().to_numpy(),
            "CO2_missing": data.co2.isna().to_numpy()})
    missing_inventory.to_csv(output / "missing_inventory.csv", index=False)
    for strategy in STRATEGIES:
        sample, imputations = impute_climate(data, strategy)
        if not imputations.empty:
            imputation_rows.append(imputations)
        original = replace(params, alpha_distance=.3, alpha_history=.5,
                           alpha_language=.1, alpha_political=.1, alpha_climate=0)
        reweighted = replace(params, alpha_distance=.2, alpha_history=.5,
                             alpha_language=.1, alpha_political=.1, alpha_climate=0)
        with_climate = replace(reweighted, alpha_climate=.1)
        baseline = run_model(sample, original)
        diagnostic = run_model(sample, reweighted)
        climate = run_model(sample, with_climate)
        check_b = assert_unchanged_components(baseline, diagnostic)
        check_c = assert_unchanged_components(baseline, climate)
        component_checks.append({"strategy": strategy, "baseline_vs_reweighted": max(check_b.values()),
                                 "baseline_vs_climate": max(check_c.values())})
        results[strategy] = {"original": baseline, "reweighted_no_climate": diagnostic,
                             "climate": climate}
        for label, res in results[strategy].items():
            scenario = f"{strategy}__{label}"
            summaries.append({"strategy": strategy, "variant": label,
                              "countries": len(res.countries),
                              "imputations": int((imputations.action == "imputed").sum()) if not imputations.empty else 0,
                              "excluded_climate_countries": len(data.economy) - len(res.countries),
                              "total_predicted_migration": float(res.migration.to_numpy().sum()),
                              "sum_net_migration": float(res.net_migration.sum()),
                              "min_cost": float(res.cost.min().min()),
                              "max_cost": float(res.cost.max().max()),
                              "scenario_id": scenario})
            if write_full_matrices:
                res.cost.to_csv(output / f"{scenario}__cost.csv")
                res.migration.to_csv(output / f"{scenario}__migration.csv")
                if label == "climate":
                    res.components["climate"].to_csv(output / f"{scenario}__climate_term.csv")
            for code in res.countries:
                countries_rows.append({"strategy": strategy, "variant": label,
                                       "country": code,
                                       "immigration": float(res.immigration[code]),
                                       "emigration": float(res.emigration[code]),
                                       "net_migration": float(res.net_migration[code])})
    summary = pd.DataFrame(summaries)
    by_country = pd.DataFrame(countries_rows)
    by_country = by_country.merge(
        by_country.query("strategy == 'mean' and variant == 'climate'")
          [["country", "net_migration"]].rename(columns={"net_migration": "mean_climate_net"}),
        how="left", on="country")
    by_country["net_difference_from_mean_climate"] = by_country["net_migration"] - by_country["mean_climate_net"]
    # Isolated climate addition: identical weights/data and no climate vs climate.
    changes = []
    for name, variants in results.items():
        b, c = variants["reweighted_no_climate"], variants["climate"]
        delta_cost = c.cost - b.cost
        delta_flow = c.migration - b.migration
        changes.append({"strategy": name,
                        "climate_added_max_abs_cost_change": float(delta_cost.abs().max().max()),
                        "climate_added_total_abs_flow_change": float(delta_flow.abs().sum().sum()),
                        "climate_added_max_abs_flow_change": float(delta_flow.abs().max().max()),
                        "reweighting_max_abs_cost_change": float((b.cost - variants["original"].cost).abs().max().max())})
    sensitivity = compare_missingness_strategies(results)
    sensitivity.to_csv(output / "strategy_vs_mean_diagnostics.csv", index=False)
    for name, table in [("scenario_summary", summary), ("country_results", by_country),
                        ("isolated_effects", pd.DataFrame(changes)),
                        ("component_regression_checks", pd.DataFrame(component_checks))]:
        table.to_csv(output / f"{name}.csv", index=False)
    imputation_table = pd.concat(imputation_rows, ignore_index=True) if imputation_rows else pd.DataFrame(
        columns=["country", "variable", "strategy", "replacement", "action"])
    imputation_table.to_csv(output / "imputation_log.csv", index=False)
    (output / "run_manifest.json").write_text(json.dumps({
        "note": "Local independent reproduction, not yet validated against original GOS outputs",
        "country_axis": "rows destination; columns origin",
        "data_status": "actual only if real source data were supplied",
        "missing_strategies": list(STRATEGIES), "parameters": params.__dict__,
        "models": {"original": [0.3, 0.5, 0.1, 0.1, 0],
                   "reweighted_no_climate": [0.2, 0.5, 0.1, 0.1, 0],
                   "climate": [0.2, 0.5, 0.1, 0.1, 0.1]},
        "important": "A vs C confounds weight changes and climate; B vs C isolates climate addition",
    }, indent=2), encoding="utf-8")
    return summary, by_country, pd.DataFrame(changes), imputation_table


def compare_missingness_strategies(results: dict[str, dict[str, ModelResult]]) -> pd.DataFrame:
    """Compare each climate scenario to mean imputation on SHARED ordered labels.

    The complete-case sample is different. These diagnostics only compare
    common labelled cells; re-normalization can still affect all common cells.
    """
    reference = results["mean"]["climate"]
    comparisons = []
    for strategy, variants in results.items():
        other = variants["climate"]
        common = reference.countries.intersection(other.countries, sort=False)
        m_ref = reference.migration.loc[common, common]
        m_other = other.migration.loc[common, common]
        net_ref = reference.net_migration.loc[common]
        net_other = other.net_migration.loc[common]
        comparisons.append({
            "strategy": strategy, "countries_in_common": len(common),
            "same_country_sample": reference.countries.equals(other.countries),
            "max_absolute_flow_difference_on_shared_pairs": float((m_ref-m_other).abs().max().max()),
            "sum_absolute_flow_difference_on_shared_pairs": float((m_ref-m_other).abs().sum().sum()),
            "max_absolute_net_difference_on_shared_countries": float((net_ref-net_other).abs().max()),
            "spearman_net_rank_correlation_on_shared_countries":
                float(net_ref.corr(net_other, method="spearman")) if len(common) > 2 else float("nan"),
            "note": "complete-case sample differs; comparison is descriptive only"
                    if not reference.countries.equals(other.countries) else "same model-country sample",
        })
    return pd.DataFrame(comparisons)


def parameter_sweep(data: ModelInputs, *, output_dir: str | Path,
                    params: Parameters = legacy_parameters()) -> pd.DataFrame:
    """Ten fixed, labeled parameter scenarios to create reproducibility snapshots.

    Uses mean-imputation for an identical country set. The defaults are
    hypothetical sensitivity scenarios, not faculty-approved parameter estimates.
    """
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    completed, log = impute_climate(data, "mean")
    climate_weights = dict(alpha_distance=.2, alpha_history=.5,
                           alpha_language=.1, alpha_political=.1, alpha_climate=.1)
    cases = {
        "01_default": {},
        "02_more_passport": dict(delta1=.3, delta2=.7),
        "03_less_passport": dict(delta1=.05, delta2=.95),
        "04_emigration_history_weight": dict(gamma1=.8, gamma2=.2),
        "05_enclave_history_weight": dict(gamma1=.2, gamma2=.8),
        "06_skill_50": dict(skill=50),
        "07_skill_75": dict(skill=75),
        "08_equal_climate_rhos": dict(rho1=.5, rho2=.5),
        "09_nd_gain_dominant": dict(rho1=.1, rho2=.9),
        "10_co2_dominant": dict(rho1=.9, rho2=.1),
    }
    records = []
    for scenario, adjustments in cases.items():
        p = replace(params, **climate_weights, **adjustments)
        r = run_model(completed, p)
        r.migration.to_csv(output / f"{scenario}__migration.csv")
        r.cost.to_csv(output / f"{scenario}__cost.csv")
        r.net_migration.to_csv(output / f"{scenario}__net_migration.csv")
        records.append({"scenario": scenario, "countries": len(r.countries),
                        "total_model_flow": float(r.migration.to_numpy().sum()),
                        "max_net_migration": float(r.net_migration.max()),
                        "min_net_migration": float(r.net_migration.min()), **p.__dict__})
    table = pd.DataFrame(records)
    table.to_csv(output / "parameter_sweep_manifest.csv", index=False)
    return table
