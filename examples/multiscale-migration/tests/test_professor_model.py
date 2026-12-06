"""Checks for the professor-guided comparison and demand interpretation."""
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from model_core import Parameters, climate_components, political_barriers
from professor_model import review_parameters, run_professor_review
from sampling import sample_migration


def test_welcoming_destination_has_lower_passport_cost_with_equal_freedom():
    codes = ["WEL", "RES"]
    freedom = pd.Series([50.0, 50.0], index=codes)
    rank = pd.Series([1.0, 98.0], index=codes)
    p = replace(Parameters(), passport_axis="destination")
    costs = political_barriers(freedom, rank, p)
    assert costs.loc["WEL", "RES"] == pytest.approx(.901)
    assert costs.loc["RES", "WEL"] == pytest.approx(.998)
    assert costs.loc["WEL", "RES"] < costs.loc["RES", "WEL"]


def test_maximum_difference_scales_small_spread_without_changing_diagonal():
    ix = ["AAA", "BBB", "CCC"]
    nd = pd.Series([99.7, 99.8, 99.9], index=ix)
    co2 = pd.Series([1.0, 1.0, 1.0], index=ix)
    r = climate_components(nd, co2, replace(Parameters(), climate_formula="max_difference"))
    assert r["nd_diff"].loc["BBB", "AAA"] == pytest.approx(.5)
    assert r["nd_diff"].loc["CCC", "AAA"] == pytest.approx(1.0)
    np.testing.assert_allclose(np.diag(r["climate"]), .7)
    np.testing.assert_allclose(r["co_diff"], 0)


def test_sampling_can_label_over_population_demand_without_changing_it():
    ix = ["AAA", "BBB"]
    demand = pd.DataFrame([[0.0, 0.0], [150.0, 0.0]], index=ix, columns=ix)
    population = pd.Series([100.0, 1000.0], index=ix)
    before = demand.copy()
    with pytest.raises(ValueError, match="AAA"):
        sample_migration(demand, population)
    sampled = sample_migration(demand, population, allow_demand_over_population=True)
    assert sampled.loc["BBB", "AAA"] == 150
    pd.testing.assert_frame_equal(demand, before)


def test_real_data_preserves_comparison_and_bounds_revised_emigration():
    data_dir = Path(__file__).resolve().parents[1] / "data"
    r = run_professor_review(data_dir)
    assert len(r.demand.countries) == 137
    assert r.parameters == review_parameters()
    assert r.parameters.population_axis == "origin"
    assert r.parameters.flow_formula == "paper"
    assert r.parameters.beta_skill == 50
    assert r.imputation_log[["country", "variable", "strategy"]].to_dict("records") == [
        {"country": "KIR", "variable": "ND-GAIN", "strategy": "mean"}
    ]
    assert r.scenario_summary.loc["Historical climate", "origins_demand_above_population"] == 6
    assert r.scenario_summary.loc["Destination passport + max-difference", "origins_demand_above_population"] == 6
    assert r.scenario_summary.loc["Published flows + median beta", "origins_demand_above_population"] == 0
    assert r.component_ranges.loc["Political barriers", "outside_0_to_1"] > 0
    np.testing.assert_array_equal(
        r.sampled_demand.sum(axis=0).to_numpy(),
        np.rint(r.demand.emigration.to_numpy()).astype(np.int64),
    )
    assert (r.demand.emigration / r.inputs.economy["Population"] <= .15 + 1e-12).all()
