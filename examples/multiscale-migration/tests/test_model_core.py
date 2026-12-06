"""Hand-specified unit tests, regression checks, and deliberately failing mutations."""
from dataclasses import replace
import numpy as np
import pandas as pd
import pytest

from demo_data import synthetic_inputs
from model_core import (Parameters, legacy_parameters, ModelInputs, ModelResult, difference_matrix, political_barriers,
                        migration_history, climate_components, validate_inputs, run_model,
                        impute_climate, assert_unchanged_components)


def test_difference_matrix_has_destination_rows_and_origin_columns():
    v = pd.Series([10, 30], index=["AAA", "BBB"])
    got = difference_matrix(v, scale=100)
    assert got.loc["BBB", "AAA"] == pytest.approx(.20)
    assert got.loc["AAA", "BBB"] == pytest.approx(-.20)


def test_difference_matrix_is_antisymmetric_and_zero_diagonal():
    v = pd.Series([.1, .5, .8], index=["AAA", "BBB", "CCC"])
    values = difference_matrix(v).to_numpy()
    np.testing.assert_allclose(values, -values.T)
    np.testing.assert_allclose(np.diag(values), 0)


def test_political_barriers_preserves_legacy_origin_passport_alignment():
    p = legacy_parameters()
    freedom = pd.Series([70, 90], index=["AAA", "BBB"])
    passport = pd.Series([20, 80], index=["AAA", "BBB"])
    pb = political_barriers(freedom, passport, p)
    # Row BBB (destination) minus column AAA (origin) freedom diff 20.
    # Historical pandas addition broadcasts passport by origin COLUMN.
    assert pb.loc["BBB", "AAA"] == pytest.approx(.1*.2 + .9*(1-.2))
    assert pb.loc["AAA", "BBB"] == pytest.approx(.1*.8 + .9*(1+.2))


def test_migration_history_matches_hand_calculated_2_country_result():
    idx = pd.Index(["AAA", "BBB"])
    stock = pd.DataFrame([[10, 20], [30, 40]], index=idx, columns=idx)
    pop = pd.Series([100, 200], index=idx)
    result = migration_history(stock, pop, legacy_parameters(gamma1=.5, gamma2=.5))
    raw = pd.DataFrame([[.10, .15], [.225, .20]], index=idx, columns=idx)
    top_mean = raw.max().nlargest(10).mean()  # .225
    np.testing.assert_allclose(result, (1-raw/top_mean).clip(lower=0))


def test_legacy_climate_has_rho2_diagonal_even_after_missingness_resolved():
    inp, _ = impute_climate(synthetic_inputs(), "mean")
    term = climate_components(inp.nd_gain, inp.co2, legacy_parameters())
    np.testing.assert_allclose(np.diag(term["nd_diff"]), 0)
    np.testing.assert_allclose(np.diag(term["co_diff"]), 0)
    np.testing.assert_allclose(np.diag(term["climate"]), .7)


def test_legacy_differences_divide_normalized_inputs_by_100():
    idx = pd.Index(["AAA", "BBB"])
    nd = pd.Series([.2, .8], index=idx)
    co = pd.Series([.1, .9], index=idx)
    term = climate_components(nd, co, legacy_parameters())
    assert term["nd_diff"].loc["BBB", "AAA"] == pytest.approx(.006)
    assert term["co_diff"].loc["BBB", "AAA"] == pytest.approx(.008)
    assert term["climate"].loc["BBB", "AAA"] == pytest.approx(.3*.008+.7*(1-.006))


def test_directional_diagnostic_has_zero_diagonal_and_nonnegative_cost():
    inp, _ = impute_climate(synthetic_inputs(), "median")
    term = climate_components(inp.nd_gain, inp.co2,
                              legacy_parameters(climate_formula="directional_diagnostic"))["climate"]
    np.testing.assert_allclose(np.diag(term), 0)
    assert term.min().min() >= 0
    assert term.max().max() <= 1


def test_unapproved_formula_is_rejected():
    inp, _ = impute_climate(synthetic_inputs(), "mean")
    with pytest.raises(ValueError, match="Unrecognized"):
        climate_components(inp.nd_gain, inp.co2, legacy_parameters(climate_formula="invented"))


def test_missing_climate_is_not_silently_filled():
    with pytest.raises(ValueError, match="Missing nd_gain"):
        run_model(synthetic_inputs(), replace(legacy_parameters(), alpha_climate=.1))


def test_imputation_is_logged_and_does_not_mutate_source():
    source = synthetic_inputs()
    completed, log = impute_climate(source, "mean")
    assert len(log) == 3
    assert set(log.country) == {"KIR", "KOS"}
    assert completed.nd_gain.notna().all() and completed.co2.notna().all()
    assert pd.isna(source.nd_gain.loc["KIR"])
    assert pd.isna(source.co2.loc["KOS"])


def test_mean_and_median_are_distinct_in_demo_data():
    source = synthetic_inputs()
    mean, _ = impute_climate(source, "mean")
    median, _ = impute_climate(source, "median")
    assert mean.nd_gain["KIR"] != median.nd_gain["KIR"]


def test_complete_case_removes_both_matrix_dimensions():
    inp, log = impute_climate(synthetic_inputs(), "complete_case")
    assert set(inp.economy.index) == {"ALB", "AUS", "USA"}
    for x in (inp.distance, inp.language, inp.migrant_stock):
        assert x.index.equals(inp.economy.index)
        assert x.columns.equals(inp.economy.index)
    assert set(log.country) == {"KIR", "KOS"}


def test_baseline_components_are_unchanged_by_climate_weight():
    inp, _ = impute_climate(synthetic_inputs(), "mean")
    original = run_model(inp, legacy_parameters())
    climate = run_model(inp, replace(legacy_parameters(), alpha_distance=.2, alpha_climate=.1))
    report = assert_unchanged_components(original, climate)
    assert len(report) == 7
    assert all(v == 0 for v in report.values())


def test_strict_comparison_catches_label_disappearance():
    inp, _ = impute_climate(synthetic_inputs(), "mean")
    left = run_model(inp)
    right = run_model(inp)
    right.components["distance"] = right.components["distance"].iloc[:-1, :-1]
    with pytest.raises(AssertionError, match="countries/order differ"):
        assert_unchanged_components(left, right)


def test_strict_comparison_catches_actual_numerical_regression():
    inp, _ = impute_climate(synthetic_inputs(), "mean")
    left = run_model(inp)
    right = run_model(inp)
    broken = right.components["language"].copy()
    broken.iloc[0, 1] += .1
    right.components["language"] = broken
    with pytest.raises(AssertionError, match="language: max absolute change"):
        assert_unchanged_components(left, right)


def test_migration_matrices_are_finite_nonnegative_and_balance():
    inp, _ = impute_climate(synthetic_inputs(), "median")
    result = run_model(inp, replace(legacy_parameters(), alpha_distance=.2, alpha_climate=.1))
    assert (result.migration.to_numpy() >= 0).all()
    assert np.isfinite(result.migration.to_numpy()).all()
    assert result.net_migration.sum() == pytest.approx(0, abs=1e-7)
    assert float(result.immigration.sum()) == pytest.approx(float(result.emigration.sum()))


def test_cost_multiplier_is_origin_beta_and_population_is_destination():
    inp, _ = impute_climate(synthetic_inputs(), "mean")
    p = legacy_parameters()
    result = run_model(inp, p)
    base = (.3*inp.distance+.5*result.components["migration_history"]+
            .1*inp.language+.1*result.components["political_barriers"])
    for dest in inp.economy.index:
        for origin in inp.economy.index:
            assert result.cost.loc[dest, origin] == pytest.approx(
                base.loc[dest, origin] * result.components["beta"].loc[origin])
    # Verify that the original's final population multiplication uses rows.
    wage = result.components["wages"]
    raw = (difference_matrix(wage)-result.cost).clip(lower=0)
    raw = raw.div(raw.sum(axis=0)+1, axis=1)
    raw = raw / raw.sum(axis=1).max()
    expected = raw.mul(inp.economy["Population"], axis=0)*.15
    np.testing.assert_allclose(result.migration, expected)


def test_origin_population_mode_uses_people_from_the_origin():
    codes = pd.Index(["AAA", "BBB"])
    economy = pd.DataFrame({
        "A": [1.0, 2.0], "B": [0.0, 0.0],
        "Freedom Index": [70.0, 80.0], "Passport Index": [20.0, 80.0],
        "Population": [100.0, 1000.0], "Unemployment": [0.0, 0.0],
    }, index=codes)
    zeros = pd.DataFrame(0.0, index=codes, columns=codes)
    inputs = ModelInputs(
        economy=economy, distance=zeros.copy(), language=zeros.copy(),
        migrant_stock=pd.DataFrame(1.0, index=codes, columns=codes),
        nd_gain=pd.Series([.4, .6], index=codes),
        co2=pd.Series([.2, .8], index=codes),
    )
    params = legacy_parameters(skill=0, beta_skill=0, alpha_distance=0,
                        alpha_history=0, alpha_language=0, alpha_political=0)

    historical = run_model(inputs, params)
    origin_mode = run_model(inputs, replace(params, population_axis="origin"))

    # BBB has the higher wage, so all positive propensity goes from AAA to BBB.
    # The 0.15 migration share must use AAA's 100 people, not BBB's 1000.
    assert historical.migration.loc["BBB", "AAA"] == pytest.approx(150)
    assert origin_mode.migration.loc["BBB", "AAA"] == pytest.approx(15)
    assert origin_mode.emigration.loc["AAA"] == pytest.approx(15)
    assert origin_mode.immigration.loc["BBB"] == pytest.approx(15)
    assert origin_mode.migration.to_numpy().sum() == pytest.approx(15)
    pd.testing.assert_frame_equal(historical.cost, origin_mode.cost)


def test_unknown_population_axis_is_rejected():
    with pytest.raises(ValueError, match="population_axis"):
        run_model(synthetic_inputs(), legacy_parameters(population_axis="neither"))


def test_no_climate_weight_does_not_require_environmental_imputation():
    source = synthetic_inputs()
    result = run_model(source, legacy_parameters())
    assert len(result.countries) == 5


def test_negative_population_is_rejected():
    inp, _ = impute_climate(synthetic_inputs(), "mean")
    inp.economy.loc["ALB", "Population"] = 0
    with pytest.raises(ValueError, match="strictly positive"):
        validate_inputs(inp)


def test_bad_2d_axis_order_is_rejected_before_model():
    inp, _ = impute_climate(synthetic_inputs(), "mean")
    inp.distance = inp.distance.loc[list(reversed(inp.distance.index))]
    with pytest.raises(ValueError, match="row/column labels"):
        run_model(inp)


def test_unemployment_out_of_range_is_rejected():
    inp, _ = impute_climate(synthetic_inputs(), "mean")
    inp.economy.loc["ALB", "Unemployment"] = 18
    with pytest.raises(ValueError, match="between 0 and 1"):
        run_model(inp)


def test_parameter_sweep_records_ten_reproducible_named_scenarios(tmp_path):
    from experiment_tools import parameter_sweep
    inputs = synthetic_inputs()
    result = parameter_sweep(inputs, output_dir=tmp_path)
    assert len(result) == 10
    assert (tmp_path / "01_default__migration.csv").exists()
    assert (tmp_path / "10_co2_dominant__net_migration.csv").exists()
    assert np.isfinite(result.total_model_flow).all()


def test_strategy_comparison_detects_changed_sample_and_magnitude(tmp_path):
    from experiment_tools import run_scenarios
    _ = run_scenarios(synthetic_inputs(), output_dir=tmp_path, write_full_matrices=False)
    comp = pd.read_csv(tmp_path / "strategy_vs_mean_diagnostics.csv")
    assert len(comp) == 5
    assert comp.loc[comp.strategy == "mean", "sum_absolute_flow_difference_on_shared_pairs"].iloc[0] == 0
    assert comp.loc[comp.strategy == "complete_case", "same_country_sample"].iloc[0] == False
    assert comp.loc[comp.strategy == "median", "max_absolute_flow_difference_on_shared_pairs"].iloc[0] > 0
