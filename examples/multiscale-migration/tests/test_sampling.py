"""Sampling checks from Nathaniel's exploratory notebook, with edge cases."""

import numpy as np
import pandas as pd
import pytest

from sampling import sample_migration


@pytest.fixture
def toy_flows():
    labels = ["AAA", "BBB", "CCC"]
    expected = pd.DataFrame(
        [[0, 0, 0], [2000, 0, 0], [1000, 0, 0]],
        index=labels, columns=labels,
    )
    population = pd.Series([10000, 10000, 10000], index=labels)
    return expected, population


def test_sampled_flows_preserve_origin_totals_and_zero_routes(toy_flows):
    expected, population = toy_flows
    sampled = sample_migration(expected, population, seed=2026)

    assert sampled.index.equals(expected.index)
    assert sampled.columns.equals(expected.columns)
    assert all(np.issubdtype(dtype, np.integer) for dtype in sampled.dtypes)
    assert (sampled.to_numpy() >= 0).all()
    assert (sampled.to_numpy()[expected.to_numpy() == 0] == 0).all()
    assert sampled["AAA"].sum() == 3000
    assert sampled["BBB"].sum() == sampled["CCC"].sum() == 0


def test_seeded_draw_is_reproducible_even_if_input_order_changes(toy_flows):
    expected, population = toy_flows
    first = sample_migration(expected, population, seed=27)
    reordered = list(reversed(expected.index))
    second = sample_migration(
        expected.loc[reordered, reordered], population.loc[reordered], seed=27
    )
    pd.testing.assert_frame_equal(first, second.loc[expected.index, expected.columns])


def test_destination_frequencies_follow_existing_two_to_one_shares(toy_flows):
    expected, population = toy_flows
    b_total = sum(
        sample_migration(expected, population, seed=seed).loc["BBB", "AAA"]
        for seed in range(100)
    )
    assert b_total / (100 * 3000) == pytest.approx(2 / 3, abs=.01)


def test_sampler_rejects_more_emigrants_than_origin_population(toy_flows):
    expected, population = toy_flows
    population.loc["AAA"] = 2999
    with pytest.raises(ValueError, match="AAA"):
        sample_migration(expected, population)


def test_sampler_rejects_missing_population_and_bad_flows(toy_flows):
    expected, population = toy_flows
    with pytest.raises(ValueError, match="valid population"):
        sample_migration(expected, population.drop("AAA"))
    expected.loc["BBB", "AAA"] = np.nan
    with pytest.raises(ValueError, match="finite and nonnegative"):
        sample_migration(expected, population)
