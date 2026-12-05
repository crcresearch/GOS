"""Draw whole-number destinations from the model's expected migration flows."""

import numpy as np
import pandas as pd


def sample_migration(
    expected: pd.DataFrame, population: pd.Series, seed: int = 2026,
    *, allow_demand_over_population: bool = False,
) -> pd.DataFrame:
    """Sample destinations separately for each origin.

    Rows are destinations and columns are origins. Each origin sends the
    rounded total implied by ``expected``; only its destination allocation is
    random. The original expected-flow matrix is not changed. With
    ``allow_demand_over_population=True``, counts are demand units, not a
    feasible realization of individual migrants.
    """
    if not expected.index.is_unique or not expected.columns.is_unique:
        raise ValueError("Country labels must be unique")
    if set(expected.index) != set(expected.columns):
        raise ValueError("Origin and destination country sets must match")
    if not population.index.is_unique:
        raise ValueError("Population country labels must be unique")

    # Sort before drawing so reordering the inputs does not change a seeded run.
    destinations = sorted(expected.index)
    origins = sorted(expected.columns)
    values = expected.reindex(index=destinations, columns=origins).to_numpy(
        dtype=float
    )
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Expected migration must be finite and nonnegative")

    populations = population.reindex(origins).to_numpy(dtype=float)
    if not np.isfinite(populations).all() or (populations < 0).any():
        raise ValueError("Every origin needs a valid population")

    draws = np.zeros(values.shape, dtype=np.int64)
    rng = np.random.default_rng(seed)
    for origin_position in range(len(origins)):
        destination_flows = values[:, origin_position]
        expected_migrants = float(destination_flows.sum())
        number_to_draw = int(np.rint(expected_migrants))
        if number_to_draw > populations[origin_position] and not allow_demand_over_population:
            raise ValueError(
                f"Expected emigrants exceed origin population: {origins[origin_position]}"
            )
        if number_to_draw == 0:
            continue
        probabilities = destination_flows / expected_migrants
        probabilities /= probabilities.sum()
        draws[:, origin_position] = rng.multinomial(number_to_draw, probabilities)

    sampled = pd.DataFrame(draws, index=destinations, columns=origins)
    return sampled.reindex(index=expected.index, columns=expected.columns)
