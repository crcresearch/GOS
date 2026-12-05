"""Review scenario reflecting Dr. Brenner's November 19 model feedback.

The original demand and cost functions remain the default. Passport alignment
and maximum-difference climate scaling are explicit options for comparison.
Sampled demand is an illustrative allocation, not realized migration.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

from data_loader import load_model_inputs
from model_core import ModelInputs, ModelResult, Parameters, impute_climate, run_model
from sampling import sample_migration


@dataclass
class ProfessorReview:
    parameters: Parameters
    inputs: ModelInputs
    demand: ModelResult
    sampled_demand: pd.DataFrame
    component_ranges: pd.DataFrame
    scenario_summary: pd.DataFrame
    imputation_log: pd.DataFrame
    country_coverage: pd.DataFrame
    unmatched_labels: pd.DataFrame


def review_parameters() -> Parameters:
    """Use preserved demand/cost equations with two visible research options."""
    return replace(
        Parameters(),
        alpha_distance=0.2,
        alpha_climate=0.1,
        climate_formula="max_difference",
        passport_axis="destination",
    )


def run_professor_review(
    data_dir: str | Path = Path(__file__).resolve().parent / "data",
    seed: int = 2026,
) -> ProfessorReview:
    """Run staged comparisons and an unconstrained sample of demand units."""
    source, coverage, unmatched = load_model_inputs(data_dir)
    inputs, log = impute_climate(source, "mean")
    historical = Parameters()
    reweighted = replace(historical, alpha_distance=0.2)
    historical_climate = replace(reweighted, alpha_climate=0.1)
    max_difference = replace(historical_climate, climate_formula="max_difference")
    params = review_parameters()
    scenarios = [
        ("Historical no climate", historical),
        ("Reweighted no climate", reweighted),
        ("Historical climate", historical_climate),
        ("Maximum-difference climate", max_difference),
        ("Destination passport + max-difference", params),
    ]
    results = [(name, run_model(inputs, choice)) for name, choice in scenarios]
    demand = results[-1][1]
    population = inputs.economy["Population"]
    summary = pd.DataFrame(
        [
            {
                "scenario": name,
                "expected_demand": float(result.migration.to_numpy().sum()),
                "origins_demand_above_population": int((result.emigration > population).sum()),
                "destinations_demand_above_population": int((result.immigration > population).sum()),
                "cost_min": float(result.cost.min().min()),
                "cost_max": float(result.cost.max().max()),
            }
            for name, result in results
        ]
    ).set_index("scenario")

    factors = {
        "Distance": demand.components["distance"],
        "Migration history": demand.components["migration_history"],
        "Shared language": demand.components["language"],
        "Political barriers": demand.components["political_barriers"],
        "Climate": demand.components["climate"],
    }
    ranges = pd.DataFrame(
        [
            {
                "factor": name,
                "minimum": float(frame.min().min()),
                "maximum": float(frame.max().max()),
                "outside_0_to_1": int(((frame.to_numpy() < 0) | (frame.to_numpy() > 1)).sum()),
            }
            for name, frame in factors.items()
        ]
    ).set_index("factor")

    # Dr. Brenner asked to preserve the demand function. With no country-level
    # admission capacities, this draw is demand allocation, not realized people.
    sampled = sample_migration(
        demand.migration, population, seed=seed, allow_demand_over_population=True
    )
    return ProfessorReview(
        params, inputs, demand, sampled, ranges, summary, log, coverage, unmatched,
    )
