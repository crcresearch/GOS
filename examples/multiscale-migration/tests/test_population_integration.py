"""Regression check for the opt-in origin-population scenario on real inputs."""
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from data_loader import load_model_inputs
from model_core import Parameters, legacy_parameters, impute_climate, run_model
from sampling import sample_migration


def test_origin_population_mode_preserves_cost_and_feasible_emigration():
    data_dir = Path(__file__).resolve().parents[1] / "data"
    source, _, _ = load_model_inputs(data_dir)
    inputs, _ = impute_climate(source, "mean")
    historical_params = replace(legacy_parameters(), alpha_distance=.2, alpha_climate=.1)

    historical = run_model(inputs, historical_params)
    origin_mode = run_model(
        inputs, replace(historical_params, population_axis="origin")
    )

    assert historical.countries.equals(origin_mode.countries)
    pd.testing.assert_frame_equal(historical.cost, origin_mode.cost)
    for name in historical.components:
        if isinstance(historical.components[name], pd.DataFrame):
            pd.testing.assert_frame_equal(
                historical.components[name], origin_mode.components[name]
            )
        else:
            pd.testing.assert_series_equal(
                historical.components[name], origin_mode.components[name]
            )
    assert np.isfinite(origin_mode.migration.to_numpy()).all()
    assert (origin_mode.migration.to_numpy() >= 0).all()
    assert (origin_mode.emigration <= inputs.economy["Population"]).all()
    assert np.isclose(origin_mode.net_migration.sum(), 0, atol=1e-7)

    sampled = sample_migration(
        origin_mode.migration, inputs.economy["Population"], seed=2026
    )
    assert (sampled.to_numpy()[origin_mode.migration.to_numpy() == 0] == 0).all()
    np.testing.assert_array_equal(
        sampled.sum(axis=0).to_numpy(),
        np.rint(origin_mode.emigration.to_numpy()).astype(np.int64),
    )
    assert (sampled.sum(axis=0) <= inputs.economy["Population"]).all()
