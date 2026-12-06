"""Missing-climate-data sensitivity analysis for the LOCAL GOS workbench.

This file changes no existing model code or source datasets. Run from the
GOS_Local_Workbench folder. The legacy climate equation is intentionally
preserved: this study tests missing-data choices, not a new climate theory.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from data_loader import load_model_inputs
from model_core import (
    ModelInputs, Parameters, legacy_parameters, assert_unchanged_components,
    impute_climate, run_model,
)

METHODS = ("mean", "median", "minimum", "maximum", "zero", "one", "complete_case")
PREDICTIVE_METHODS = ("mean", "median", "minimum", "maximum", "zero", "one")


def fill_missing(data: ModelInputs, method: str) -> tuple[ModelInputs, pd.DataFrame]:
    """Apply one documented strategy; never mutate the loaded observations."""
    if method not in METHODS:
        raise ValueError(f"Unknown method {method!r}; choose from {METHODS}")
    if method not in ("zero", "one"):
        return impute_climate(data, method)

    replacement = 0.0 if method == "zero" else 1.0
    nd = data.nd_gain.copy()
    co = data.co2.copy()
    log = []
    for label, values in (("ND-GAIN", nd), ("CO2", co)):
        for code in values.index[values.isna()]:
            log.append({"country": code, "variable": label,
                        "strategy": method, "replacement": replacement,
                        "action": "imputed (hypothetical boundary)"})
        values.loc[values.isna()] = replacement
    return ModelInputs(data.economy.copy(), data.distance.copy(),
                       data.language.copy(), data.migrant_stock.copy(), nd, co), pd.DataFrame(
        log, columns=["country", "variable", "strategy", "replacement", "action"]
    )


def candidate_prediction(observed: np.ndarray, method: str) -> float:
    """Predict a masked score using only other available scores."""
    if observed.size == 0:
        raise ValueError("No other observed scores available")
    return float({
        "mean": lambda: np.mean(observed),
        "median": lambda: np.median(observed),
        "minimum": lambda: np.min(observed),
        "maximum": lambda: np.max(observed),
        "zero": lambda: 0,
        "one": lambda: 1,
    }[method]())


def cross_validation(data: ModelInputs) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Leave-one-country-out validation of each replacement rule.

    Every observed score is hidden in turn and predicted using remaining
    observations. This cannot validate any strategy for a systematically
    missing country or score the 'complete_case' method as a predictor.
    """
    predictions = []
    for variable, series in (("ND-GAIN", data.nd_gain), ("CO2", data.co2)):
        observed = series.dropna().astype(float)
        if len(observed) < 3:
            raise ValueError(f"Insufficient observed scores to validate {variable}")
        labels = observed.index.to_list()
        vals = observed.to_numpy()
        bottom_quartile = float(np.quantile(vals, 0.25))
        for i, code in enumerate(labels):
            others = np.delete(vals, i)  # no target leakage
            actual = float(vals[i])
            for method in PREDICTIVE_METHODS:
                pred = candidate_prediction(others, method)
                predictions.append({
                    "variable": variable, "held_out_country": code,
                    "method": method, "actual_score": actual,
                    "predicted_score": pred, "signed_error": pred - actual,
                    "absolute_error": abs(pred - actual),
                    "squared_error": (pred - actual) ** 2,
                    "actual_in_lowest_quartile": actual <= bottom_quartile,
                })
    detail = pd.DataFrame(predictions)
    rows = []
    for (variable, method), group in detail.groupby(["variable", "method"], sort=False):
        tail = group.loc[group.actual_in_lowest_quartile, "absolute_error"]
        rows.append({
            "variable": variable, "method": method, "observed_countries": len(group),
            "mae": float(group.absolute_error.mean()),
            "rmse": float(np.sqrt(group.squared_error.mean())),
            "mean_signed_error": float(group.signed_error.mean()),
            "lowest_quartile_mae": float(tail.mean()),
        })
    summary = pd.DataFrame(rows).sort_values(["variable", "mae"]).reset_index(drop=True)
    return summary, detail


def bootstrap_mean_vs_median(detail: pd.DataFrame, seed: int = 2026) -> pd.DataFrame:
    """Paired resampling CI for MAE(mean) minus MAE(median), by country."""
    rng = np.random.default_rng(seed)
    rows = []
    for variable, d in detail.groupby("variable"):
        errors = d.pivot(index="held_out_country", columns="method", values="absolute_error")
        differences = (errors["mean"] - errors["median"]).to_numpy()
        # Positive means median has a lower MAE; zero implies indistinguishable.
        draws = rng.choice(differences, size=(4000, len(differences)), replace=True)
        means = draws.mean(axis=1)
        rows.append({"variable": variable, "difference_mean_mae_minus_median_mae":
                    float(differences.mean()), "bootstrap_95_low": float(np.quantile(means, .025)),
                    "bootstrap_95_high": float(np.quantile(means, .975)),
                    "interval_includes_zero": bool(np.quantile(means, .025) <= 0 <= np.quantile(means, .975))})
    return pd.DataFrame(rows)


def compare_scenarios(data: ModelInputs) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Run seven strategies through the SAME published legacy climate equation."""
    baseline_params = replace(legacy_parameters(), alpha_distance=.2, alpha_history=.5,
                              alpha_language=.1, alpha_political=.1, alpha_climate=0)
    climate_params = replace(baseline_params, alpha_climate=.1, climate_formula="legacy")
    reference_data, _ = fill_missing(data, "mean")
    reference = run_model(reference_data, climate_params)
    summaries, countries, logs = [], [], []
    for method in METHODS:
        filled, log = fill_missing(data, method)
        if not log.empty:
            logs.append(log)
        no_climate = run_model(filled, baseline_params)
        with_climate = run_model(filled, climate_params)
        # This must fail if a preexisting calculation changes unexpectedly.
        unchanged = assert_unchanged_components(no_climate, with_climate)
        assert len(unchanged) == 7
        common = reference.countries.intersection(with_climate.countries, sort=False)
        flow_difference = (with_climate.migration.loc[common, common]
                           - reference.migration.loc[common, common])
        net_difference = (with_climate.net_migration.loc[common]
                          - reference.net_migration.loc[common])
        row = {
            "method": method, "countries": len(with_climate.countries),
            "countries_excluded": len(data.economy) - len(with_climate.countries),
            "same_country_sample_as_mean": reference.countries.equals(with_climate.countries),
            "total_predicted_migration": float(with_climate.migration.to_numpy().sum()),
            "difference_in_total_from_mean": float(with_climate.migration.to_numpy().sum()
                                                  - reference.migration.to_numpy().sum()),
            "sum_absolute_pair_flow_difference_vs_mean_on_shared_countries":
                float(flow_difference.abs().to_numpy().sum()),
            "max_absolute_pair_flow_difference_vs_mean":
                float(flow_difference.abs().to_numpy().max()),
            "max_absolute_country_net_difference_vs_mean": float(net_difference.abs().max()),
            "preexisting_component_max_difference": max(unchanged.values()),
        }
        for code in data.economy.index[data.nd_gain.isna() | data.co2.isna()]:
            tag = code.lower()
            row[f"{tag}_nd_gain_used"] = (float(filled.nd_gain.loc[code])
                                           if code in filled.nd_gain.index else float("nan"))
            row[f"{tag}_co2_used"] = (float(filled.co2.loc[code])
                                       if code in filled.co2.index else float("nan"))
            row[f"{tag}_net_migration"] = (float(with_climate.net_migration.loc[code])
                                           if code in with_climate.countries else float("nan"))
        summaries.append(row)
        for code in with_climate.countries:
            countries.append({"method": method, "country": code,
                              "immigration": float(with_climate.immigration.loc[code]),
                              "emigration": float(with_climate.emigration.loc[code]),
                              "net_migration": float(with_climate.net_migration.loc[code]),
                              "net_change_vs_mean": float(with_climate.net_migration.loc[code]
                                                           - reference.net_migration.loc[code])})
    audit = (pd.concat(logs, ignore_index=True) if logs else pd.DataFrame(
        columns=["country", "variable", "strategy", "replacement", "action"]))
    return pd.DataFrame(summaries), pd.DataFrame(countries), audit


def run_checks(data: ModelInputs) -> None:
    """Check that extreme replacements never change source data or other fields."""
    original_nd, original_co = data.nd_gain.copy(), data.co2.copy()
    for method in METHODS:
        changed, _ = fill_missing(data, method)
        if method != "complete_case":
            assert changed.nd_gain.notna().all() and changed.co2.notna().all()
            for original, new in ((original_nd, changed.nd_gain), (original_co, changed.co2)):
                assert np.allclose(original.dropna(), new.loc[original.dropna().index])
        assert data.nd_gain.equals(original_nd) and data.co2.equals(original_co), \
            "A method mutated original observed data"


def make_report(data, coverage, validation, uncertainty, experiments, target: Path):
    missing_nd = data.nd_gain.index[data.nd_gain.isna()].tolist()
    missing_co = data.co2.index[data.co2.isna()].tolist()
    nd = validation.query("variable == 'ND-GAIN'").set_index("method")
    rows = [
        "# GOS: Missing Environmental Data — Research Report",
        "",
        "## Sample and documented gaps",
        f"- Original country universe in this loader: {len(coverage)} codes",
        f"- Eligible baseline sample: {len(data.economy)} countries",
        f"- Missing ND-GAIN in baseline sample: {missing_nd}",
        f"- Missing CO2 in baseline sample: {missing_co}",
        "- Kosovo is not in the current baseline country universe; do not mistake this for a repaired CO2 or ND-GAIN observation.",
        "",
        "## Prediction accuracy from leave-one-country-out masking",
        "Mean and median are tested as simple, unconditional predictions on normalized source scores.",
        f"- ND-GAIN mean MAE: {nd.loc['mean', 'mae']:.6f}; RMSE: {nd.loc['mean', 'rmse']:.6f}",
        f"- ND-GAIN median MAE: {nd.loc['median', 'mae']:.6f}; RMSE: {nd.loc['median', 'rmse']:.6f}",
    ]
    ci = uncertainty.set_index("variable").loc["ND-GAIN"]
    rows += [
        "- Paired bootstrap 95% CI for (mean MAE minus median MAE): "
        f"[{ci.bootstrap_95_low:.6f}, {ci.bootstrap_95_high:.6f}]",
        "- Small differences in cross-validation scores do not establish which method recovers Kiribati accurately.",
        "",
        "## Model output sensitivity",
        "All seven strategies use the uploaded legacy climate equation unchanged.",
        "A different sample size under complete-case exclusion makes total-flow comparisons non-equivalent.",
        "The scenario CSVs document absolute pairwise and country net-migration changes.",
        "A very small migration response may indicate a scaling/formula issue, not robustness of the missing value estimate.",
        "",
        "## Interpretation and decision",
        "1. First seek an ACTUAL year-matched Kiribati ND-GAIN score from the official ND-GAIN historical data.",
        "2. Until its vintage is established, retain both mean and median as provisional retained-country scenarios.",
        "3. Do NOT treat zero/one/minimum/maximum as accurate; they are deliberately conservative/extreme sensitivity bounds.",
        "4. Treat complete-case as a sample-selection scenario, not a predictor of missing scores.",
        "5. Obtain faculty agreement before setting a permanent default or altering the original workbook.",
        "6. Compare the current loader sample against the canonical notebook's country coverage, documenting every addition and exclusion.",
        "7. Independently validate the reconstructed GOS output against canonical notebook results.",
        "",
        "Official ND-GAIN data: https://gain.nd.edu/our-work/country-index/download-data/",
        "Official Kiribati country page: https://gain-new.crc.nd.edu/country/kiribati",
        "",
        "NOTE: The current Kiribati web profile is NOT necessarily from the same year as the project's ND_gain.xlsx. Do not substitute it without checking dataset vintage and units.",
    ]
    (target / "FINDINGS_AND_DECISION.md").write_text("\n".join(rows) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Local GOS mean/median/min/max/0/1/drop evaluation")
    parser.add_argument("--data", default="data", help="Existing read-only input spreadsheet folder")
    parser.add_argument("--output", default="outputs/missing_data_study", help="New local output folder")
    args = parser.parse_args()
    target = Path(args.output)
    target.mkdir(parents=True, exist_ok=True)
    data, coverage, _ = load_model_inputs(args.data)
    run_checks(data)
    validation, detail = cross_validation(data)
    ci = bootstrap_mean_vs_median(detail)
    scenarios, countries, audit = compare_scenarios(data)
    for name, df in (
        ("cross_validation_accuracy", validation),
        ("cross_validation_held_out_predictions", detail),
        ("mean_median_bootstrap_uncertainty", ci),
        ("seven_strategy_model_results", scenarios),
        ("country_net_migration_by_strategy", countries),
        ("missing_value_replacement_audit", audit),
        ("country_coverage", coverage.reset_index()),
    ):
        df.to_csv(target / f"{name}.csv", index=False)
    make_report(data, coverage, validation, ci, scenarios, target)
    print("\nREAL-DATA MISSING-VALUE STUDY — NO SOURCE FILES MODIFIED")
    print(f"Baseline eligible countries: {len(data.economy)}")
    print("Missing ND-GAIN:", data.nd_gain.index[data.nd_gain.isna()].tolist())
    print("Missing CO2:", data.co2.index[data.co2.isna()].tolist())
    print("\nMASKING TESTS (lower error is better):")
    print(validation.to_string(index=False, float_format=lambda n: f"{n:.6f}"))
    print("\nPAIRED MEAN-VERSUS-MEDIAN UNCERTAINTY:")
    print(ci.to_string(index=False, float_format=lambda n: f"{n:.6f}"))
    print("\nMODEL SENSITIVITY:")
    selected = ["method", "countries", "total_predicted_migration", "difference_in_total_from_mean",
                "sum_absolute_pair_flow_difference_vs_mean_on_shared_countries",
                "max_absolute_country_net_difference_vs_mean"]
    print(scenarios[selected].to_string(index=False, float_format=lambda n: f"{n:.6f}"))
    print("\nReports saved in:", target.resolve())
    print("Read FINDINGS_AND_DECISION.md before selecting a permanent method.")


if __name__ == "__main__":
    main()
