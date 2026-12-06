"""Independent hand examples and invariants for faculty-approved paper flow mode."""
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from demo_data import synthetic_inputs
from model_core import (_migration_from_benefit, classroom_parameters,
                        impute_climate, run_model)


def fixture():
    codes = pd.Index(["AAA", "BBB", "CCC"])
    benefit = pd.DataFrame([[0., 4., 0.], [9., 0., 0.], [1., 0., 0.]], index=codes, columns=codes)
    population = pd.Series([100., 1000., 2000.], index=codes)
    expected = pd.DataFrame([[0., 60., 0.], [13.5, 0., 0.], [1.5, 0., 0.]], index=codes, columns=codes)
    return benefit, population, expected


def test_published_flow_equations_match_hand_calculated_multi_destination_case():
    benefit, population, expected = fixture()
    actual = _migration_from_benefit(benefit, population, classroom_parameters())
    pd.testing.assert_frame_equal(actual, expected)
    assert actual["AAA"].sum() == 15
    assert actual["BBB"].sum() == 60
    assert actual["CCC"].sum() == 0  # no positive gain, no division by zero
    # Negative control: the previous algorithm cannot pass this reference fixture.
    previous = _migration_from_benefit(benefit, population,
        replace(classroom_parameters(), flow_formula="legacy", population_axis="destination"))
    with pytest.raises(AssertionError):
        pd.testing.assert_frame_equal(previous, expected)


def test_paper_zero_benefits_return_zero_without_nan():
    benefit, population, _ = fixture()
    actual = _migration_from_benefit(benefit * 0, population, classroom_parameters())
    assert np.isfinite(actual.to_numpy()).all()
    assert not actual.to_numpy().any()


def test_paper_flows_are_invariant_to_monetary_units_and_country_order():
    benefit, population, expected = fixture()
    pd.testing.assert_frame_equal(_migration_from_benefit(benefit * 100, population,
                                                         classroom_parameters()), expected)
    order = ["CCC", "AAA", "BBB"]
    reordered = _migration_from_benefit(benefit.loc[order, order], population.loc[order],
                                        classroom_parameters())
    pd.testing.assert_frame_equal(reordered.loc[expected.index, expected.columns], expected)


def test_paper_origin_cap_and_destination_shares_on_varied_benefits():
    rng = np.random.default_rng(2026)
    for count in (3, 11, 137):
        codes = pd.Index([f"C{i}" for i in range(count)])
        b = pd.DataFrame(rng.uniform(0, 100, (count, count)), index=codes, columns=codes)
        b.iloc[:, 0] = 0
        pop = pd.Series(rng.uniform(10, 1e8, count), index=codes)
        flows = _migration_from_benefit(b, pop, classroom_parameters())
        assert (flows.sum(axis=0) / pop <= .15 + 1e-12).all()
        # The destination distribution must be proportional to benefit, not population.
        np.testing.assert_allclose(flows.iloc[:, 1] / flows.iloc[:, 1].sum(),
                                   b.iloc[:, 1] / b.iloc[:, 1].sum())


def test_classroom_median_beta_uses_percentile_50_and_preserves_weights():
    data, _ = impute_climate(synthetic_inputs(), "mean")
    params = classroom_parameters()
    expected_weights = {"alpha_distance": .2, "alpha_history": .5, "alpha_language": .1,
                        "alpha_political": .1, "alpha_climate": .1,
                        "delta1": .1, "delta2": .9, "gamma1": .5, "gamma2": .5,
                        "rho1": .3, "rho2": .7}
    for name, value in expected_weights.items():
        assert getattr(params, name) == value
    revised = run_model(data, params)
    expected_beta = data.economy.A * np.exp(data.economy.B * 50)
    pd.testing.assert_series_equal(revised.components["beta"], expected_beta)
    previous = run_model(data, replace(params, beta_skill=82, flow_formula="legacy",
                                        population_axis="destination"))
    for name in ("distance", "language", "migration_history", "political_barriers", "climate"):
        pd.testing.assert_frame_equal(revised.components[name], previous.components[name])
    with pytest.raises(AssertionError):
        pd.testing.assert_series_equal(previous.components["beta"], expected_beta)
    # Selected skill changes earnings, not the median beta.
    other_skill = run_model(data, replace(params, skill=20))
    pd.testing.assert_series_equal(other_skill.components["beta"], expected_beta)
    assert not other_skill.components["wages"].equals(revised.components["wages"])


def test_paper_mode_rejects_destination_population_option():
    data, _ = impute_climate(synthetic_inputs(), "mean")
    with pytest.raises(ValueError, match="requires population_axis='origin'"):
        run_model(data, replace(classroom_parameters(), population_axis="destination"))
    with pytest.raises(ValueError, match="flow_formula"):
        run_model(data, replace(classroom_parameters(), flow_formula="typo"))
