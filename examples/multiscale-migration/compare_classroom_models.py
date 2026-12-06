"""Compare the pre-revision classroom model with the approved flow/beta changes.

Run: python compare_classroom_models.py --output-dir outputs/faculty_comparison
No inputs or notebooks are changed. All totals exclude the historical +1 export
offset. These are model comparisons, not validation against observed migration.
"""
from dataclasses import asdict, replace
from pathlib import Path
import argparse
import hashlib
import json

import numpy as np
import pandas as pd

from data_loader import load_model_inputs
from model_core import classroom_parameters, impute_climate, run_model


BASELINE_COMMIT = "c019df07a9dacf5c610170c8609323abf76da83d"
WEIGHTS = ("alpha_distance", "alpha_history", "alpha_language", "alpha_political",
           "alpha_climate", "delta1", "delta2", "gamma1", "gamma2", "rho1", "rho2")
FACTORS = ("distance", "language", "migration_history", "political_barriers", "climate")


def comparison_parameters(skill=100):
    revised = replace(classroom_parameters(), skill=skill)
    return {
        "previous": replace(revised, beta_skill=82, flow_formula="legacy", population_axis="destination"),
        "flow_only": replace(revised, beta_skill=82),
        "beta_only": replace(revised, flow_formula="legacy", population_axis="destination"),
        "revised": revised,
    }


def compare_models(data_dir, output_dir):
    source, coverage, unmatched = load_model_inputs(data_dir)
    inputs, imputation = impute_climate(source, "mean")
    rows, country_rows, bilateral_rows = [], [], []
    for skill in (20, 50, 75, 80, 90, 100):
        choices = comparison_parameters(skill)
        outputs = {name: run_model(inputs, params) for name, params in choices.items()}
        previous = outputs["previous"]
        for variant, result in outputs.items():
            assert all(getattr(choices[variant], key) == getattr(choices["previous"], key) for key in WEIGHTS)
            for key in FACTORS:
                pd.testing.assert_frame_equal(result.components[key], previous.components[key], check_exact=True)
            population = inputs.economy["Population"]
            emigration_share = result.emigration / population
            immigration_share = result.immigration / population
            rows.append({"skill": skill, "variant": variant,
                         "total_expected_flow": float(result.migration.to_numpy().sum()),
                         "origins_above_population": int((emigration_share > 1 + 1e-12).sum()),
                         "origins_above_15_percent": int((emigration_share > .15 + 1e-12).sum()),
                         "destinations_above_population": int((immigration_share > 1 + 1e-12).sum()),
                         "max_emigration_share": float(emigration_share.max()),
                         "max_immigration_share": float(immigration_share.max()),
                         "sum_net_migration": float(result.net_migration.sum())})
            for code in result.countries:
                country_rows.append({"skill": skill, "variant": variant, "country": code,
                    "population": float(population[code]), "beta": float(result.components["beta"][code]),
                    "immigration": float(result.immigration[code]), "emigration": float(result.emigration[code]),
                    "net_migration": float(result.net_migration[code]),
                    "net_change_from_previous": float(result.net_migration[code] - previous.net_migration[code]),
                    "emigration_share": float(emigration_share[code]),
                    "immigration_share": float(immigration_share[code])})
            bilateral_rows.append({"skill": skill, "variant": variant,
                "Mexico_to_US": float(result.migration.loc["USA", "MEX"]),
                "US_to_Mexico": float(result.migration.loc["MEX", "USA"])})
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    summary = pd.DataFrame(rows)
    countries = pd.DataFrame(country_rows)
    bilateral = pd.DataFrame(bilateral_rows)
    for name, frame in [("global_comparison", summary), ("country_comparison", countries),
                        ("Mexico_US_comparison", countries[countries.country.isin(["MEX", "USA"])]),
                        ("Mexico_US_bilateral", bilateral), ("imputation", imputation)]:
        frame.to_csv(output / f"{name}.csv", index=False)
    (output / "manifest.json").write_text(json.dumps({
        "previous_classroom_commit": BASELINE_COMMIT,
        "scope": "Controlled fixed-skill model comparison; not observed-migration validation or annual forecasts.",
        "source_data_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in sorted(Path(data_dir).iterdir()) if p.is_file()},
        "parameters_at_skill_100": {k: asdict(v) for k, v in comparison_parameters().items()},
        "unchanged_weights": {k: getattr(classroom_parameters(), k) for k in WEIGHTS},
        "migration_multiplier": .15, "countries": len(inputs.economy),
        "imputation": imputation.to_dict("records"),
        "factor_matrices_identical_in_all_comparisons": True,
        "immigration_export_offset_excluded": True,
        "limitations": ["No destination admissions limits", "Current data and factor functions retained",
                        "Skill is a scenario index, not a cumulative population total",
                        "Median RTS uses percentile 50; all results require economic validation"],
    }, indent=2) + "\n")
    return summary, countries, bilateral


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path(__file__).resolve().parent / "data")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent / "outputs/faculty_comparison")
    args = parser.parse_args()
    summary, countries, bilateral = compare_models(args.data_dir, args.output_dir)
    print(summary[summary.skill == 100].to_string(index=False))
    print(countries[(countries.skill == 100) & countries.country.isin(["MEX", "USA"])].to_string(index=False))
    print(bilateral[bilateral.skill == 100].to_string(index=False))
