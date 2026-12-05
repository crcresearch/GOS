"""Tests for missing_data_study.py; original tests and data remain unchanged."""
import numpy as np
import pandas as pd
import pytest

from demo_data import synthetic_inputs
from missing_data_study import (
    METHODS, bootstrap_mean_vs_median, candidate_prediction,
    compare_scenarios, cross_validation, fill_missing,
)


def test_zero_and_one_fill_only_missing_positions():
    data = synthetic_inputs()
    original_gain, original_co2 = data.nd_gain.copy(), data.co2.copy()
    for method, value in (("zero", 0.0), ("one", 1.0)):
        result, log = fill_missing(data, method)
        assert result.nd_gain.notna().all() and result.co2.notna().all()
        assert (result.nd_gain.loc[original_gain.isna()] == value).all()
        assert (result.co2.loc[original_co2.isna()] == value).all()
        assert np.allclose(result.nd_gain.loc[original_gain.notna()], original_gain.dropna())
        assert np.allclose(result.co2.loc[original_co2.notna()], original_co2.dropna())
        assert len(log) == int(original_gain.isna().sum() + original_co2.isna().sum())
    assert data.nd_gain.equals(original_gain)
    assert data.co2.equals(original_co2)


def test_all_seven_strategies_keep_expected_country_counts():
    data = synthetic_inputs()
    for method in METHODS:
        result, log = fill_missing(data, method)
        expected = len(data.economy) - int((data.nd_gain.isna() | data.co2.isna()).sum()) \
            if method == "complete_case" else len(data.economy)
        assert len(result.economy) == expected
        assert result.economy.index.equals(result.migrant_stock.columns)
        assert result.economy.index.equals(result.migrant_stock.index)


def test_masked_country_is_excluded_from_training_estimate():
    assert candidate_prediction(np.array([0.2, 0.4]), "mean") == pytest.approx(0.3)
    assert candidate_prediction(np.array([0.2, 0.4]), "median") == pytest.approx(0.3)
    assert candidate_prediction(np.array([0.2, 0.4]), "minimum") == pytest.approx(0.2)
    assert candidate_prediction(np.array([0.2, 0.4]), "maximum") == pytest.approx(0.4)
    assert candidate_prediction(np.array([0.2, 0.4]), "zero") == 0
    assert candidate_prediction(np.array([0.2, 0.4]), "one") == 1


def test_cross_validation_has_no_missing_country_in_holdouts():
    data = synthetic_inputs()
    accuracy, detail = cross_validation(data)
    assert len(accuracy) == 12  # 2 variables x 6 prediction rules
    for variable, scores in (("ND-GAIN", data.nd_gain), ("CO2", data.co2)):
        d = detail.query("variable == @variable")
        assert set(d.held_out_country) == set(scores.dropna().index)
        assert (d.groupby("method").size() == len(scores.dropna())).all()
        assert np.isfinite(d.squared_error).all()


def test_uncertainty_reproducible_with_fixed_seed():
    _, detail = cross_validation(synthetic_inputs())
    first = bootstrap_mean_vs_median(detail)
    second = bootstrap_mean_vs_median(detail)
    pd.testing.assert_frame_equal(first, second)


def test_scenarios_preserve_existing_components_and_source_observations():
    data = synthetic_inputs()
    before_nd, before_co2 = data.nd_gain.copy(), data.co2.copy()
    scenarios, country_results, log = compare_scenarios(data)
    assert set(scenarios.method) == set(METHODS)
    assert (scenarios.preexisting_component_max_difference <= 1e-10).all()
    assert scenarios.loc[scenarios.method == "complete_case", "countries"].iloc[0] < len(data.economy)
    assert (country_results.groupby("method").size() > 0).all()
    assert data.nd_gain.equals(before_nd)
    assert data.co2.equals(before_co2)
