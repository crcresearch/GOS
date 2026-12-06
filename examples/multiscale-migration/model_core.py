"""Migration calculations with explicit published-flow and legacy modes.

Rows are destinations; columns are origins. Parameters() and run_model() select
the classroom model. Historical calculations require explicit legacy_parameters().
Neither calculation modifies source inputs or accesses external services.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Dict
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Parameters:
    skill: int = 100
    beta_skill: int = 50
    delta1: float = 0.1
    delta2: float = 0.9
    gamma1: float = 0.5
    gamma2: float = 0.5
    rho1: float = 0.3
    rho2: float = 0.7
    # Current classroom weights; historical settings live in legacy_parameters().
    alpha_distance: float = 0.2
    alpha_history: float = 0.5
    alpha_language: float = 0.1
    alpha_political: float = 0.1
    alpha_climate: float = 0.1
    climate_formula: str = "max_difference"
    population_axis: str = "origin"
    passport_axis: str = "destination"
    flow_formula: str = "paper"  # 2023 Eqs. 21-23; 'legacy' for explicit comparisons


def classroom_parameters() -> Parameters:
    """Published flow equations and median RTS beta; existing factor weights.

    Skill is a percentile index on 0-100, so the median of the monotonic RTS
    curve over that index is RTS(50). This is not an average over skill cohorts.
    The migration multiplier remains 0.15, as in the previous implementation.
    """
    # Compatibility name: the only definition of classroom defaults is Parameters.
    return Parameters()


def legacy_parameters(**overrides) -> Parameters:
    """Explicit historical no-climate settings for frozen-reference comparisons."""
    return replace(Parameters(beta_skill=82, alpha_distance=.3, alpha_climate=0,
                              climate_formula="legacy", population_axis="destination",
                              passport_axis="origin", flow_formula="legacy"), **overrides)


def _validate_classroom_weights(params: Parameters) -> None:
    """Apply the same weight constraints previously enforced by notebook cells."""
    groups = {
        "alpha": (params.alpha_distance, params.alpha_history, params.alpha_language,
                  params.alpha_political, params.alpha_climate),
        "delta": (params.delta1, params.delta2),
        "gamma": (params.gamma1, params.gamma2),
        "rho": (params.rho1, params.rho2),
    }
    for label, values in groups.items():
        if any(value < 0 for value in values) or not np.isclose(sum(values), 1.0):
            raise ValueError(f"{label} weights must be nonnegative and sum to 1.")


@dataclass
class ModelInputs:
    # Economy columns: A, B, Freedom Index, Passport Index, Population, Unemployment
    economy: pd.DataFrame
    distance: pd.DataFrame  # normalized to 0-1
    language: pd.DataFrame  # 0 if language shared, else 1
    migrant_stock: pd.DataFrame  # UN 2015 destination x origin
    nd_gain: pd.Series  # normalized 0-1; can be NaN prior to imputation
    co2: pd.Series  # normalized 0-1; can be NaN prior to imputation


@dataclass
class ModelResult:
    countries: pd.Index
    components: Dict[str, pd.DataFrame | pd.Series]
    cost: pd.DataFrame
    migration: pd.DataFrame
    immigration: pd.Series  # destination totals (WITHOUT historical plot-only +1)
    emigration: pd.Series  # origin totals
    net_migration: pd.Series


def _unique_codes(index, where: str) -> pd.Index:
    ix = pd.Index(index).map(lambda x: str(x).strip().upper())
    if ix.has_duplicates:
        raise ValueError(f"Duplicate country codes in {where}: {ix[ix.duplicated()].tolist()}")
    return ix


def validate_inputs(data: ModelInputs, *, require_climate: bool = True) -> None:
    """Fail loudly on inconsistent labels, missing values, or invalid inputs."""
    ix = _unique_codes(data.economy.index, "economy")
    if len(ix) < 2:
        raise ValueError("At least two countries are required")
    required = {"A", "B", "Freedom Index", "Passport Index", "Population", "Unemployment"}
    if not required.issubset(data.economy.columns):
        raise ValueError(f"Missing economic fields: {sorted(required - set(data.economy.columns))}")
    if ix.tolist() != list(data.economy.index):
        raise ValueError("Economy labels must be uppercase ISO-style codes without whitespace")
    for name, frame in [("distance", data.distance), ("language", data.language), ("migrant_stock", data.migrant_stock)]:
        _unique_codes(frame.index, name + " rows")
        _unique_codes(frame.columns, name + " columns")
        if list(frame.index) != list(ix) or list(frame.columns) != list(ix):
            raise ValueError(f"{name} row/column labels or order do not match economy; explicit alignment required")
        if not np.isfinite(frame.to_numpy(dtype=float)).all():
            raise ValueError(f"{name} contains NaN or infinite values")
    economic = data.economy.loc[:, sorted(required)].to_numpy(dtype=float)
    if not np.isfinite(economic).all():
        raise ValueError("Economy contains NaN or infinite values")
    if (data.economy["Population"] <= 0).any():
        raise ValueError("Population must be strictly positive")
    if ((data.economy["Unemployment"] < 0) | (data.economy["Unemployment"] > 1)).any():
        raise ValueError("Unemployment must be a fraction between 0 and 1")
    if (data.distance.to_numpy(dtype=float) < 0).any():
        raise ValueError("Distance must be nonnegative")
    if (data.migrant_stock.to_numpy(dtype=float) < 0).any():
        raise ValueError("Migrant stocks must be nonnegative")
    for name, series in [("nd_gain", data.nd_gain), ("co2", data.co2)]:
        _unique_codes(series.index, name)
        if list(series.index) != list(ix):
            raise ValueError(f"{name} country labels/order must match economy")
        if require_climate and not np.isfinite(series.to_numpy(dtype=float)).all():
            raise ValueError(f"Missing {name} values. Select an explicit missing-data strategy first.")


def difference_matrix(series: pd.Series, scale: float = 1.0) -> pd.DataFrame:
    """Destination minus origin; rows = destinations, columns = origins."""
    values = series.to_numpy(dtype=float)
    return pd.DataFrame((values[:, None] - values[None, :]) / scale, index=series.index, columns=series.index)


def political_barriers(freedom: pd.Series, passport: pd.Series, params: Parameters) -> pd.DataFrame:
    """Retain the historical origin broadcast, with an explicit destination option.

    The source calls rank 1 most welcoming, consistent with destination entry
    barriers. This option changes alignment only; the original scale is kept.
    """
    return _political_barriers_from_difference(difference_matrix(freedom, scale=100.0),
                                              passport, params)


def _political_barriers_from_difference(fi_diff, passport, params):
    """Reuse the exact freedom difference returned for classroom display."""
    if params.passport_axis == "origin":
        return (params.delta1 * passport / 100.0 + params.delta2 * (1.0 - fi_diff)).astype(float)
    if params.passport_axis != "destination":
        raise ValueError("passport_axis must be 'origin' or 'destination'")
    destination_rank = pd.DataFrame(
        np.broadcast_to((passport / 100.0).to_numpy(dtype=float)[:, None], fi_diff.shape),
        index=fi_diff.index, columns=fi_diff.columns,
    )
    return (params.delta1 * destination_rank + params.delta2 * (1.0 - fi_diff)).astype(float)


def migration_history(stock: pd.DataFrame, population: pd.Series, params: Parameters) -> pd.DataFrame:
    """Mirror original OM, EE, top-ten normalization, and negative-value clip."""
    out_migration = stock.div(population, axis="columns")
    enclave = stock.div(population, axis="index")
    raw = params.gamma1 * out_migration + params.gamma2 * enclave
    denominator = raw.max().nlargest(10).mean()
    if not np.isfinite(denominator) or denominator <= 0:
        raise ValueError("Cannot normalize migration history: maximum is nonpositive")
    return (1 - raw / denominator).clip(lower=0)


def climate_components(nd: pd.Series, co2: pd.Series, params: Parameters) -> dict[str, pd.DataFrame]:
    """Return two country-difference matrices and the selected climate term.

    'legacy': exact equation from uploaded climate script, including /100 on
    already normalized indices and rho2 diagonal. For comparison, not endorsement.

    'max_difference': normalize each index difference by the maximum observed
    pairwise difference, as suggested in the professor's scaling example.
    Retain the historical combination and rho2 diagonal pending clarification.

    'directional_diagnostic': unapproved candidate for research discussion;
    zero diagonal and 0-1 worse-than-origin exposure, not an approved replacement.
    """
    if params.climate_formula == "legacy":
        nd_diff = difference_matrix(nd, scale=100.0)
        co_diff = difference_matrix(co2, scale=100.0)
        climate = params.rho1 * co_diff + params.rho2 * (1 - nd_diff)
    elif params.climate_formula == "max_difference":
        nd_range = float(nd.max() - nd.min())
        co_range = float(co2.max() - co2.min())
        nd_diff = difference_matrix(nd, scale=nd_range if nd_range > 0 else 1.0)
        co_diff = difference_matrix(co2, scale=co_range if co_range > 0 else 1.0)
        climate = params.rho1 * co_diff + params.rho2 * (1 - nd_diff)
    elif params.climate_formula == "directional_diagnostic":
        nd_diff = difference_matrix(nd)
        co_diff = difference_matrix(co2)
        climate = params.rho1 * co_diff.clip(lower=0) + params.rho2 * (-nd_diff).clip(lower=0)
    else:
        raise ValueError(f"Unrecognized climate formula: {params.climate_formula}")
    return {"nd_diff": nd_diff, "co_diff": co_diff, "climate": climate}


def _migration_from_benefit(benefit: pd.DataFrame, population: pd.Series,
                            params: Parameters) -> pd.DataFrame:
    """Convert nonnegative net benefit to flows, retaining labels and zero origins."""
    if params.flow_formula == "paper":
        if params.population_axis != "origin":
            raise ValueError("The paper flow formula requires population_axis='origin'")
        # S_O = sum_D benefit_DO, rho_DO = benefit_DO / S_O, mu_O = S_O / max(S).
        # Eqs. 21-23: M_DO = .15 * P_O * mu_O * rho_DO. No +1 regularizer.
        origin_totals = benefit.sum(axis=0)
        largest_total = float(origin_totals.max())
        if largest_total == 0:
            return benefit * 0.0
        rho = benefit.div(origin_totals.where(origin_totals > 0, 1.0), axis="columns")
        mu = origin_totals / largest_total
        return rho.mul(mu, axis="columns").mul(population, axis="columns") * .15
    if params.flow_formula != "legacy":
        raise ValueError("flow_formula must be 'paper' or 'legacy'")
    propensity = benefit.div(benefit.sum(axis=0) + 1.0, axis="columns")
    denominator = float(propensity.sum(axis=1).max())
    if denominator > 0:
        propensity = propensity / denominator
    axis = "index" if params.population_axis == "destination" else "columns"
    return propensity.mul(population, axis=axis) * .15


def run_model(data: ModelInputs, params: Parameters = Parameters(), *,
              include_inactive_climate: bool = False) -> ModelResult:
    """Compute a fixed-skill scenario on aligned country labels.

    The published flow mode caps each origin's expected emigration at 15% of
    its population; it does not impose destination admission capacities.
    Legacy mode requires explicit settings. include_inactive_climate exposes the
    climate factor for teaching when its weight is zero; it does not alter cost
    or flow. Callers requesting that display must supply complete climate inputs.
    """
    need_climate = params.alpha_climate != 0
    validate_inputs(data, require_climate=need_climate or include_inactive_climate)
    if params.flow_formula == "paper":
        _validate_classroom_weights(params)
    if params.population_axis not in ("destination", "origin"):
        raise ValueError("population_axis must be 'destination' or 'origin'")
    economy = data.economy
    codes = economy.index
    rts = economy["A"] * np.exp(economy["B"] * params.skill)
    beta = economy["A"] * np.exp(economy["B"] * params.beta_skill)
    wages = (1 - economy["Unemployment"]) * rts
    fi_diff = difference_matrix(economy["Freedom Index"], scale=100.0)
    pb = _political_barriers_from_difference(fi_diff, economy["Passport Index"], params)
    mh = migration_history(data.migrant_stock, economy["Population"], params)
    components: dict[str, pd.DataFrame | pd.Series] = {
        "distance": data.distance.copy(), "language": data.language.copy(),
        "political_barriers": pb, "migration_history": mh,
        "rts": rts, "beta": beta, "wages": wages, "freedom_difference": fi_diff,
    }
    weighted = (params.alpha_distance * data.distance + params.alpha_history * mh
                + params.alpha_language * data.language + params.alpha_political * pb)
    if need_climate or include_inactive_climate:
        clim = climate_components(data.nd_gain, data.co2, params)
        components.update(clim)
    if need_climate:
        weighted = weighted + params.alpha_climate * clim["climate"]
    # pandas DataFrame * Series multiplies columns by ORIGIN beta.
    # Keep the existing factor functions and weights. Some
    # components and the weighted score exceed 1; beta scales Cost into the
    # wage comparison. Do not silently clip or renormalize these values.
    cost = weighted.mul(beta, axis="columns")
    # Each destination wage (row) minus the origin wage (column).
    wage_diff = difference_matrix(wages)
    benefit = (wage_diff - cost).clip(lower=0)
    migration = _migration_from_benefit(benefit, economy["Population"], params)
    if not np.isfinite(migration.to_numpy(dtype=float)).all():
        raise ValueError("Non-finite migration predictions")
    immigration = migration.sum(axis=1)
    emigration = migration.sum(axis=0)
    net = immigration - emigration
    return ModelResult(codes.copy(), components, cost, migration, immigration, emigration, net)


def select_countries(data: ModelInputs, countries: list[str]) -> ModelInputs:
    """Select a complete, identically ordered origin/destination population."""
    ix = pd.Index(countries)
    return ModelInputs(
        data.economy.loc[ix].copy(), data.distance.loc[ix, ix].copy(),
        data.language.loc[ix, ix].copy(), data.migrant_stock.loc[ix, ix].copy(),
        data.nd_gain.loc[ix].copy(), data.co2.loc[ix].copy()
    )


def impute_climate(data: ModelInputs, strategy: str) -> tuple[ModelInputs, pd.DataFrame]:
    """Apply a visibly logged rule using observed model-sample values only.

    'complete_case' removes missing-climate countries from both matrix dimensions.
    Other rules retain the sample and log every substituted value; no hidden zeros.
    """
    if strategy not in ("complete_case", "mean", "median", "minimum", "maximum"):
        raise ValueError("Use complete_case, mean, median, minimum, or maximum")
    record = []
    codes = data.economy.index
    both_missing = data.nd_gain.isna() | data.co2.isna()
    if strategy == "complete_case":
        for code in codes[both_missing]:
            for variable, vec in [("ND-GAIN", data.nd_gain), ("CO2", data.co2)]:
                if pd.isna(vec[code]):
                    record.append({"country": code, "variable": variable, "strategy": strategy,
                                   "replacement": np.nan, "action": "country excluded"})
        keep = codes[~both_missing]
        if len(keep) < 2:
            raise ValueError("Complete-case strategy leaves fewer than two countries")
        return select_countries(data, list(keep)), pd.DataFrame(record,
                        columns=["country", "variable", "strategy", "replacement", "action"])
    nd, co2 = data.nd_gain.copy(), data.co2.copy()
    for variable, values in [("ND-GAIN", nd), ("CO2", co2)]:
        observed = values.dropna()
        if observed.empty:
            raise ValueError(f"No observed {variable} scores for imputation")
        replacement = {"mean": observed.mean, "median": observed.median,
                       "minimum": observed.min, "maximum": observed.max}[strategy]()
        for code in values.index[values.isna()]:
            record.append({"country": code, "variable": variable, "strategy": strategy,
                           "replacement": float(replacement), "action": "imputed"})
        values.fillna(float(replacement), inplace=True)
    return ModelInputs(data.economy.copy(), data.distance.copy(), data.language.copy(),
                       data.migrant_stock.copy(), nd, co2), pd.DataFrame(record,
                       columns=["country", "variable", "strategy", "replacement", "action"])


def assert_unchanged_components(baseline: ModelResult, candidate: ModelResult, atol=1e-10) -> dict[str, float]:
    """Strict label/NaN-aware regression test; do not silently inner-join matrices."""
    outputs = {}
    for key in ("distance", "language", "political_barriers", "migration_history", "rts", "beta", "wages"):
        left, right = baseline.components[key], candidate.components[key]
        if not left.index.equals(right.index) or (isinstance(left, pd.DataFrame)
                                                   and not left.columns.equals(right.columns)):
            raise AssertionError(f"{key}: countries/order differ; never compare by inner join")
        a, b = left.to_numpy(dtype=float), right.to_numpy(dtype=float)
        if not np.array_equal(np.isnan(a), np.isnan(b)):
            raise AssertionError(f"{key}: NaN patterns changed")
        diff = np.abs(a - b)
        max_err = float(np.nanmax(diff)) if diff.size else 0.0
        if not np.allclose(a, b, rtol=0, atol=atol, equal_nan=True):
            raise AssertionError(f"{key}: max absolute change {max_err} exceeds {atol}")
        outputs[key] = max_err
    return outputs
