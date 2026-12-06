
"""Compare historical GOS notebook equations with model_core.py.

Run from examples/multiscale-migration:
    python reconcile_notebook_equations.py

Read-only with respect to original model files and datasets.
No GitHub connection or GOS library installation required.

Scope:
- Verify original notebook formulas and parameter weights.
- Recalculate equations independently on identical cleaned inputs.
- Compare with the reconstructed model_core implementation.
- Save detailed numerical discrepancies.

Limitation:
This checks equation-level consistency on aligned inputs.
It does not establish end-to-end equivalence with historical GOS.World
data loading, country filtering, or visualizations.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from data_loader import load_model_inputs
from model_core import Parameters, legacy_parameters, impute_climate, run_model


HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
REFERENCE = HERE / "reference"
OUTPUT = HERE / "outputs/notebook_reconciliation"

NOTEBOOKS = {
    "english": (
        REFERENCE / "GOS+Multiscale+Migration+Model_original_EN.ipynb"
    ),
    "spanish": (
        REFERENCE / "GOS+Multiscale+Migration+Model_original_ES.ipynb"
    ),
    "climate": (
        REFERENCE / "GOS+MMM_climate_August2024 (1).ipynb"
    ),
}


def notebook_code(path: Path) -> tuple[list[str], str]:
    """Read notebook code cells and calculate its source fingerprint."""
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing reference notebook: {path}\n"
            "Copy the original .ipynb files into the reference folder."
        )

    raw = path.read_bytes()
    notebook = json.loads(raw)

    if not isinstance(notebook.get("cells"), list):
        raise ValueError(f"Not a valid notebook: {path}")

    codes = [
        "".join(cell["source"])
        for cell in notebook["cells"]
        if cell["cell_type"] == "code"
    ]

    return codes, hashlib.sha256(raw).hexdigest()


def source_number(code_cells: list[str], name: str) -> float:
    """Extract a numerical parameter from the original notebook."""
    pattern = re.compile(
        rf"^\s*{re.escape(name)}\s*=\s*(\d*\.?\d+)"
        rf"\s*(?:#.*)?$",
        re.M,
    )

    found = [
        float(match.group(1))
        for cell in code_cells
        for match in pattern.finditer(cell)
    ]

    if len(found) != 1:
        raise ValueError(
            f"Expected one assignment for {name}; found {found}"
        )

    return found[0]


def check_notebook_sources(
    codes: dict[str, list[str]]
) -> dict:
    """Confirm the expected historical notebook equations are present."""
    if codes["english"] != codes["spanish"]:
        raise AssertionError(
            "English and Spanish baseline code cells differ. "
            "Review before assuming the same calculations."
        )

    compact = {
        key: re.sub(r"\s+", "", "\n".join(cells))
        for key, cells in codes.items()
    }

    required = {
        "english": [
            'delta1*world.data["PassportIndex"]/100.0'
            '+delta2*(1-fi_diff)',
            'world.add_matrix("cost",c*world.data[\'beta\'])',
            'world.matrices["migration"]/'
            '(world.matrices["migration"].sum()+1)',
            '(0.15*world.matrices["migration"].transpose()'
            '*world.data["Population"]).transpose()',
        ],
        "climate": [
            "climate_change=rho1*(co_diff)+rho2*(1-nd_diff)",
            'world.add_matrix("cost",c*world.data[\'beta\'])',
            'alpha5*world.matrices["ClimateChange"]',
        ],
    }

    for label, anchors in required.items():
        for anchor in anchors:
            if anchor not in compact[label]:
                raise AssertionError(
                    f"{label} notebook calculation changed: {anchor}"
                )

    baseline_names = (
        "delta1", "delta2", "gamma1", "gamma2",
        "alpha1", "alpha2", "alpha3", "alpha4",
    )

    climate_names = (
        "delta1", "delta2", "gamma1", "gamma2",
        "rho1", "rho2",
        "alpha1", "alpha2", "alpha3", "alpha4", "alpha5",
    )

    baseline = {
        name: source_number(codes["english"], name)
        for name in baseline_names
    }

    climate = {
        name: source_number(codes["climate"], name)
        for name in climate_names
    }

    expected_baseline = [
        0.1, 0.9, 0.5, 0.5, 0.3, 0.5, 0.1, 0.1
    ]

    expected_climate = [
        0.1, 0.9, 0.5, 0.5, 0.3, 0.7,
        0.2, 0.5, 0.1, 0.1, 0.1
    ]

    if not np.allclose(
        list(baseline.values()),
        expected_baseline,
        rtol=0,
        atol=1e-12,
    ):
        raise AssertionError(
            f"Unexpected baseline source weights: {baseline}"
        )

    if not np.allclose(
        list(climate.values()),
        expected_climate,
        rtol=0,
        atol=1e-12,
    ):
        raise AssertionError(
            f"Unexpected climate source weights: {climate}"
        )

    return {
        "baseline_parameters": baseline,
        "climate_parameters": climate,
    }


def notebook_equations_on_aligned_inputs(
    inputs,
    weights: dict,
    *,
    climate: bool,
):
    """Independently reproduce the historical notebook calculation cells.

    Uses Pandas expressions corresponding to the original notebooks.
    Does not call model_core's mathematical helper functions.
    """
    economy = inputs.economy
    countries = economy.index
    n = len(countries)

    # Return to skill and beta.
    rts = (
        economy["A"]
        * np.e ** (economy["B"] * 100)
    )

    beta = (
        economy["A"]
        * np.e ** (economy["B"] * 82)
    )

    # Freedom Index difference and political barriers.
    freedom = economy["Freedom Index"]

    fi_diff = pd.DataFrame(
        [
            [
                (freedom.iloc[i] - f) / 100.0
                for f in freedom
            ]
            for i in range(n)
        ],
        index=countries,
        columns=countries,
    )

    political_barriers = (
        weights["delta1"]
        * economy["Passport Index"] / 100.0
        + weights["delta2"] * (1 - fi_diff)
    )

    # Migration history: historical Pandas operations.
    stock = (
        inputs.migrant_stock
        .sort_index(axis=1)
        .sort_index(axis=0)
    )

    om = stock / economy["Population"]

    ee = (
        stock.T / economy["Population"]
    ).T

    mh = (
        weights["gamma1"] * om
        + weights["gamma2"] * ee
    )

    max_mh = mh.max().nlargest(10).mean()

    if not np.isfinite(max_mh) or max_mh <= 0:
        raise ValueError(
            "Historical migration-history normalization undefined"
        )

    mh = 1 - mh / max_mh
    mh[mh < 0] = 0
    mh = mh.loc[countries, countries]

    # Weighted migration cost before beta.
    cost_before_beta = (
        weights["alpha1"] * inputs.distance
        + weights["alpha2"] * mh
        + weights["alpha3"] * inputs.language
        + weights["alpha4"] * political_barriers
    )

    pieces = {
        "distance": inputs.distance,
        "language": inputs.language,
        "political_barriers": political_barriers,
        "migration_history": mh,
        "rts": rts,
        "beta": beta,
    }

    if climate:
        nd = inputs.nd_gain
        co = inputs.co2

        # Historical climate differences, including /100.
        nd_diff = pd.DataFrame(
            [
                [
                    (nd.iloc[i] - value) / 100.0
                    for value in nd
                ]
                for i in range(n)
            ],
            index=countries,
            columns=countries,
        )

        co_diff = pd.DataFrame(
            [
                [
                    (co.iloc[i] - value) / 100.0
                    for value in co
                ]
                for i in range(n)
            ],
            index=countries,
            columns=countries,
        )

        climate_change = (
            weights["rho1"] * co_diff
            + weights["rho2"] * (1 - nd_diff)
        )

        cost_before_beta = (
            cost_before_beta
            + weights["alpha5"] * climate_change
        )

        pieces.update({
            "nd_diff": nd_diff,
            "co_diff": co_diff,
            "climate": climate_change,
        })

    # Original Pandas multiplication aligns beta with columns.
    cost = cost_before_beta * beta

    wages = (
        (1 - economy["Unemployment"]) * rts
    )

    pieces["wages"] = wages

    # Original notebook: destination wage minus origin wage.
    wage_difference = pd.DataFrame(
        np.array(
            [[x] * n for x in wages.values]
        )
        - np.array(
            [list(wages.values)] * n
        ),
        index=countries,
        columns=countries,
    )

    migration = (
        wage_difference - cost
    ).clip(lower=0)

    # Historical migration normalization.
    migration = (
        migration / (migration.sum() + 1)
    )

    denominator = migration.sum(axis=1).max()

    if not np.isfinite(denominator) or denominator <= 0:
        raise ValueError(
            "Historical migration normalization undefined"
        )

    migration = migration / denominator

    # Original transpose operation applies population to rows.
    migration = (
        0.15
        * migration.T
        * economy["Population"]
    ).T

    pieces["cost"] = cost
    pieces["migration"] = migration

    pieces["immigration"] = migration.sum(axis=1)
    pieces["emigration"] = migration.sum(axis=0)

    pieces["net_migration"] = (
        migration.sum(axis=1)
        - migration.sum(axis=0)
    )

    # Historical notebook adds one for immigration plots/exports.
    pieces["immigration_export_plus_one"] = (
        migration.sum(axis=1) + 1
    )

    return pieces


def compare(
    name: str,
    original,
    reconstructed,
    *,
    atol: float = 1e-7,
) -> dict:
    """Compare labels, dimensions, finiteness, and numerical values."""
    if not original.index.equals(reconstructed.index):
        raise AssertionError(
            f"{name}: row labels/order mismatch"
        )

    if isinstance(original, pd.DataFrame):
        if (
            not isinstance(reconstructed, pd.DataFrame)
            or not original.columns.equals(reconstructed.columns)
        ):
            raise AssertionError(
                f"{name}: column labels/order mismatch"
            )

    left = original.to_numpy(dtype=float)
    right = reconstructed.to_numpy(dtype=float)

    if (
        not np.isfinite(left).all()
        or not np.isfinite(right).all()
    ):
        raise AssertionError(
            f"{name}: NaNs or infinities found"
        )

    maximum = float(
        np.max(np.abs(left - right))
    )

    passing = bool(
        np.allclose(
            left,
            right,
            rtol=1e-12,
            atol=atol,
        )
    )

    return {
        "component": name,
        "shape": str(left.shape),
        "max_absolute_difference": maximum,
        "pass": passing,
    }


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)

    codes = {}
    fingerprints = {}

    # Inspect frozen historical English and Spanish notebooks, not the live
    # classroom versions that now share the climate model.
    for label, path in NOTEBOOKS.items():
        codes[label], fingerprints[label] = notebook_code(path)

    source = check_notebook_sources(codes)

    # Load the current real-data model sample.
    inputs, coverage, unmatched = load_model_inputs(DATA)

    # Use mean imputation for this comparison only.
    # Both variants must have identical country coverage.
    prepared, missing_log = impute_climate(inputs, "mean")

    missing_log.to_csv(
        OUTPUT / "temporary_climate_imputation.csv",
        index=False,
    )

    rows = []

    for label, key in [
        ("baseline", "baseline_parameters"),
        ("climate", "climate_parameters"),
    ]:
        weights = source[key]
        has_climate = label == "climate"

        params = legacy_parameters(
            delta1=weights["delta1"],
            delta2=weights["delta2"],
            gamma1=weights["gamma1"],
            gamma2=weights["gamma2"],
            alpha_distance=weights["alpha1"],
            alpha_history=weights["alpha2"],
            alpha_language=weights["alpha3"],
            alpha_political=weights["alpha4"],
            alpha_climate=weights.get("alpha5", 0.0),
            rho1=weights.get("rho1", 0.3),
            rho2=weights.get("rho2", 0.7),
            climate_formula="legacy",
        )

        # Independent calculation from historical notebook equations.
        original = notebook_equations_on_aligned_inputs(
            prepared,
            weights,
            climate=has_climate,
        )

        # Current reconstructed model.
        reconstructed = run_model(
            prepared,
            params,
        )

        current = {
            **reconstructed.components,
            "cost": reconstructed.cost,
            "migration": reconstructed.migration,
            "immigration": reconstructed.immigration,
            "emigration": reconstructed.emigration,
            "net_migration": reconstructed.net_migration,
            "immigration_export_plus_one": (
                reconstructed.immigration + 1
            ),
        }

        for name in original:
            record = compare(
                name,
                original[name],
                current[name],
            )
            record["variant"] = label
            rows.append(record)

    table = pd.DataFrame(rows)

    table.to_csv(
        OUTPUT / "component_reconciliation.csv",
        index=False,
    )

    details = {
        "reference_notebook_sha256": fingerprints,
        "source_weights": source,
        "countries": len(prepared.economy),
        "climate_gap_countries": (
            missing_log["country"].drop_duplicates().tolist()
            if not missing_log.empty else []
        ),
    }

    (OUTPUT / "reference_manifest.json").write_text(
        json.dumps(details, indent=2),
        encoding="utf-8",
    )

    print(
        "NOTEBOOK EQUATION RECONCILIATION — READ-ONLY"
    )

    print(
        "English and Spanish baseline: "
        "identical Python code cells"
    )

    print(
        f"Aligned country sample: {len(prepared.economy)}"
    )

    print(
        "Climate imputation: temporary mean "
        "for comparison only"
    )

    print("\nMAX ABSOLUTE DIFFERENCES:")

    print(
        table.to_string(
            index=False,
            float_format=lambda x: f"{x:.10g}",
        )
    )

    passed = int(table["pass"].sum())

    print(
        f"\nResult: {passed}/{len(table)} "
        "component comparisons PASS"
    )

    print(
        f"Reports: {OUTPUT.resolve()}"
    )

    print(
        "\nLIMITATION: This proves equation-level consistency "
        "on cleaned data, NOT end-to-end original GOS.World "
        "equivalence."
    )

    if not table["pass"].all():
        raise SystemExit(
            "FAIL: A component differs. "
            "Investigate before notebook integration."
        )


if __name__ == "__main__":
    main()
