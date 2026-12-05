
"""Load historical GOS inputs from a local data/ folder; never downloads anything.

The source spreadsheets are read from this example's existing data/ directory.
This loader logs unmatched names and country exclusions instead of fabricating
missing economic or environmental observations.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
import numpy as np
import pandas as pd

from model_core import ModelInputs

FILES = [
    "Country_List_ISO_3166_Codes_Latitude_Longitude.csv", "other.csv",
    "Freedom_index.xlsx", "ND_gain.xlsx", "A&B values for RTS.xlsx",
    "PassportIndex.xlsx", "CO2.xlsx", "CIA_Unemployment.csv",
    "newPOP.csv", "languages.csv", "UN_MigrantStockByOriginAndDestination_2015.xlsx",
]

# Country-name and historical-code aliases.
# Each alias is applied only if the target ISO code exists in the country universe.
KNOWN_ALIASES = {
    "czechia": "CZE", "czech republic": "CZE",
    "eswatini": "SWZ", "swaziland": "SWZ",
    "north macedonia": "MKD", "macedonia": "MKD",
    "republic of north macedonia": "MKD",
    "turkiye": "TUR", "turkey": "TUR",
    "venezuela": "VEN", "venezuela rb": "VEN",
    "venezuela bolivarian republic of": "VEN",
    "venezuela bolivarian republic o": "VEN",
    "kiribati": "KIR",

    # Recovered from original data files (November 2026).
    "rom": "ROU",  # Historical Romania code in languages.csv
    "tmp": "TLS",  # Historical Timor-Leste code in languages.csv
    "federated states of microstesa": "FSM",  # Typo in newPOP.csv
}


def normalize_name(value) -> str:
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(c for c in value if not unicodedata.combining(c))
    value = value.replace("&", "and").lower().strip()
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def require_files(data_dir: Path) -> None:
    missing = [name for name in FILES if not (data_dir / name).is_file()]
    if missing:
        raise FileNotFoundError(
            "Missing LOCAL source data files under " + str(data_dir) + ":\n  - "
            + "\n  - ".join(missing)
            + "\nRequest the input data directory from the project team. No data are downloaded automatically."
        )


def make_code_lookup(data_dir: Path) -> tuple[dict[str, str], list[str]]:
    raw = pd.read_csv(data_dir / FILES[0], keep_default_na=False)
    if raw.shape[1] < 6:
        raise ValueError("Country master has fewer than 6 columns; expected name, ISO3, latitude, longitude")
    master_names = raw.iloc[:, 0].astype(str).str.strip()
    master_codes = raw.iloc[:, 2].astype(str).str.strip().str.upper()
    lookup: dict[str, str] = {}
    codes = []
    for name, code in zip(master_names, master_codes):
        if not re.fullmatch(r"[A-Z]{3}", code):
            continue
        lookup[normalize_name(name)] = code
        lookup[normalize_name(code)] = code
        codes.append(code)
    other = pd.read_csv(data_dir / "other.csv", index_col=1)
    for code, row in other.iterrows():
        code = str(code).strip().upper()
        if not code or code == "NAN":
            continue
        codes.append(code)
        lookup[normalize_name(code)] = code
        if not row.empty:
            lookup[normalize_name(row.iloc[0])] = code
    codes = list(dict.fromkeys(codes))
    for alias, code in KNOWN_ALIASES.items():
        if code in codes:
            lookup[normalize_name(alias)] = code
    return lookup, codes


def convert_labels(labels, lookup: dict[str, str], source: str, unmatched: list[dict]) -> list[str | None]:
    out = []
    for name in labels:
        code = lookup.get(normalize_name(name))
        if code is None and str(name).strip():
            unmatched.append({"source": source, "unmatched_label": str(name)})
        out.append(code)
    return out


def map_series(series: pd.Series, lookup: dict, source: str, unmatched: list[dict]) -> pd.Series:
    """Map country rows and reject contradictory duplicate country observations."""
    series = series.copy()
    mapped = convert_labels(series.index, lookup, source, unmatched)
    frame = pd.DataFrame({"code": mapped, "value": pd.to_numeric(series, errors="coerce").to_numpy()})
    frame = frame.dropna(subset=["code"])
    for code, grp in frame.groupby("code"):
        observed = grp["value"].dropna().unique()
        if len(observed) > 1 and not np.allclose(observed, observed[0], rtol=0, atol=1e-10):
            raise ValueError(f"Conflicting {source} values after country matching: {code}: {observed}")
    values = frame.groupby("code", sort=False)["value"].first()
    values.name = source
    return values


def read_single_column_excel(path: Path, *, sheet=0, country_col="Country") -> pd.Series:
    raw = pd.read_excel(path, sheet_name=sheet)
    if country_col not in raw:
        raise ValueError(f"{path.name} missing expected '{country_col}' field; columns: {list(raw)}")
    columns = [c for c in raw if c != country_col and not str(c).startswith("Unnamed")]
    if len(columns) != 1:
        raise ValueError(f"{path.name}: expected 1 value column, found {columns}")
    return pd.Series(raw[columns[0]].values, index=raw[country_col], name=columns[0])


def read_environment(path: Path, lookup: dict, unmatched: list[dict]) -> pd.Series:
    raw = pd.read_excel(path, index_col=0, na_values=["..", "…", "N/A"])
    nonempty = [c for c in raw.columns if not str(c).startswith("Unnamed") and not raw[c].isna().all()]
    score_cols = [c for c in nonempty if str(c).strip().lower() in ("score", "score_co2")]
    if len(score_cols) == 1:
        source_col = score_cols[0]
    elif len(nonempty) == 1:
        source_col = nonempty[0]
    else:
        raise ValueError(f"{path.name}: cannot identify score column from {list(raw.columns)}")
    numeric = pd.to_numeric(raw[source_col], errors="coerce")
    # Match uploaded normalization using ALL source rows before ISO matching.
    max_value = numeric.max(skipna=True)
    values = map_series(numeric, lookup, path.name, unmatched)
    if not np.isfinite(max_value) or max_value <= 0:
        raise ValueError(f"No positive observed scores in {path.name}")
    return values / max_value


def read_stock(path: Path, lookup: dict, unmatched: list[dict]) -> pd.DataFrame:
    # Reproduce original sheet offset before doing explicit country matching.
    raw = pd.read_excel(path, skiprows=15)
    if "Unnamed: 1" not in raw:
        raise ValueError("UN migration workbook layout changed: missing 'Unnamed: 1'")
    raw = raw.set_index("Unnamed: 1").iloc[0:275, 7:250]
    # Ignore geographic aggregate; retain the Federated States of Micronesia.
    raw = raw.drop(index="Micronesia", errors="ignore")
    row_codes = convert_labels(raw.index, lookup, "UN migrant stock rows", unmatched)
    col_codes = convert_labels(raw.columns, lookup, "UN migrant stock columns", unmatched)
    rows = [(i, code) for i, code in enumerate(row_codes) if code is not None]
    cols = [(i, code) for i, code in enumerate(col_codes) if code is not None]
    raw = raw.iloc[[i for i, _ in rows], [i for i, _ in cols]].copy()
    raw.index = [code for _, code in rows]
    raw.columns = [code for _, code in cols]
    if raw.index.has_duplicates or raw.columns.has_duplicates:
        raise ValueError("Duplicate country codes in UN stock matrix after crosswalk; inspect source")
    raw = raw.apply(pd.to_numeric, errors="coerce").fillna(1.0)
    return raw


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance; no external haversine/Numba dependency."""
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = phi2 - phi1
    dlambda = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(dlambda / 2) ** 2
    return 6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def load_model_inputs(data_dir: str | Path = "data") -> tuple[ModelInputs, pd.DataFrame, pd.DataFrame]:
    """Read local inputs; return (model_inputs, country_coverage, unresolved_labels).

    All country exclusions are listed in country_coverage. No model-country
    climate observations are imputed at load time. No silent inner alignment.
    """
    folder = Path(data_dir)
    require_files(folder)
    lookup, master_codes = make_code_lookup(folder)
    unmatched = []
    ab_raw = pd.read_excel(folder / "A&B values for RTS.xlsx")
    if not {"Country", "A", "B"}.issubset(ab_raw.columns):
        raise ValueError("A&B workbook must contain Country, A and B")
    ab = {col: map_series(pd.Series(ab_raw[col].to_numpy(), index=ab_raw["Country"]), lookup,
                          f"AB_{col}", unmatched) for col in ("A", "B")}
    fi = map_series(read_single_column_excel(folder / "Freedom_index.xlsx", sheet=1),
                    lookup, "Freedom Index", unmatched)
    pi = map_series(read_single_column_excel(folder / "PassportIndex.xlsx"),
                    lookup, "Passport Index", unmatched)
    pop_raw = pd.read_csv(folder / "newPOP.csv")
    if "Country" not in pop_raw:
        raise ValueError("newPOP.csv must contain Country")
    pop_cols = [c for c in pop_raw.columns if c != "Country"]
    if len(pop_cols) != 1:
        raise ValueError(f"newPOP.csv: expected one population column, got {pop_cols}")
    pop = map_series(pd.Series(pop_raw[pop_cols[0]].to_numpy(), index=pop_raw["Country"]),
                     lookup, "Population", unmatched)
    unemp_raw = pd.read_csv(folder / "CIA_Unemployment.csv", usecols=[1, 2], index_col=0)
    if len(unemp_raw.columns) != 1:
        raise ValueError("CIA unemployment workbook: expected one data column")
    unemp = map_series(unemp_raw.iloc[:, 0], lookup, "Unemployment", unmatched) / 100.0
    ng = read_environment(folder / "ND_gain.xlsx", lookup, unmatched)
    co2 = read_environment(folder / "CO2.xlsx", lookup, unmatched)
    stock = read_stock(folder / "UN_MigrantStockByOriginAndDestination_2015.xlsx", lookup, unmatched)
    lang_csv = pd.read_csv(folder / "languages.csv", index_col=0)
    lang_codes = convert_labels(lang_csv.index, lookup, "languages.csv", unmatched)
    languages = {}
    for i, country in enumerate(lang_codes):
        if country is None:
            continue
        if country in languages:
            raise ValueError(f"Duplicate language code {country}")
        # Preserve the historical notebook's cell-as-language behavior, except
        # blank/NaN cells are dropped (an explicitly documented correction).
        langs = set()
        for value in lang_csv.iloc[i].values:
            if pd.notna(value) and str(value).strip() not in ("", "nan", " "):
                langs.add(str(value).strip())
        languages[country] = langs
    master = pd.read_csv(folder / FILES[0], keep_default_na=False)
    lat, lon = (pd.to_numeric(master.iloc[:, i], errors="coerce") for i in (4, 5))
    coords = pd.DataFrame({"lat": lat.to_numpy(), "lon": lon.to_numpy()},
                          index=master.iloc[:, 2].astype(str).str.upper())
    coords = coords.loc[~coords.index.duplicated(keep="first")]
    cols = {"A": ab["A"], "B": ab["B"], "Freedom Index": fi,
            "Passport Index": pi, "Population": pop, "Unemployment": unemp}
    coverage = pd.DataFrame(index=pd.Index(master_codes, name="country"))
    for name, vec in cols.items():
        coverage[name] = vec.reindex(coverage.index).notna()
    for name, ix in [("coords", coords.dropna().index), ("languages", list(languages)),
                     ("UN_row", stock.index), ("UN_col", stock.columns)]:
        coverage[name] = coverage.index.isin(ix)
    coverage["nd_gain_available"] = ng.reindex(coverage.index).notna()
    coverage["co2_available"] = co2.reindex(coverage.index).notna()
    required = list(cols) + ["coords", "languages", "UN_row", "UN_col"]
    coverage["in_baseline"] = coverage[required].all(axis=1)
    # Universe intentionally built from baseline features only; climate missingness
    # becomes an explicit study variable, not a reason to drop without disclosure.
    ix = pd.Index(sorted(coverage.index[coverage["in_baseline"]]), name="country")
    if len(ix) < 2:
        raise ValueError("Fewer than two baseline countries after matching; check coverage report and input layouts")
    economy = pd.DataFrame({name: vec.reindex(ix) for name, vec in cols.items()}, index=ix)
    if (economy["Population"] <= 0).any():
        raise ValueError("Baseline-country population includes nonpositive values")
    places = coords.loc[ix]
    latitude, longitude = places["lat"].to_numpy(), places["lon"].to_numpy()
    d = haversine_km(latitude[:, None], longitude[:, None], latitude[None, :], longitude[None, :])
    distance = pd.DataFrame(d / d.max(), index=ix, columns=ix)
    language = pd.DataFrame([[0 if languages[d].intersection(languages[o]) else 1 for o in ix]
                             for d in ix], index=ix, columns=ix, dtype=float)
    migrant_stock = stock.loc[ix, ix].astype(float)
    inputs = ModelInputs(economy, distance, language, migrant_stock, ng.reindex(ix), co2.reindex(ix))
    coverage["exclusion_reasons"] = coverage.apply(
        lambda row: ", ".join(name for name in required if not bool(row[name])) if not row["in_baseline"] else "", axis=1)
    return inputs, coverage, pd.DataFrame(unmatched, columns=["source", "unmatched_label"]).drop_duplicates()
