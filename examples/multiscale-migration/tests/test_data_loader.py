import pandas as pd
import numpy as np
import pytest
from pathlib import Path
from data_loader import normalize_name, require_files, map_series, KNOWN_ALIASES, haversine_km


def test_country_name_normalization():
    assert normalize_name("Türkiye") == "turkiye"
    assert normalize_name("Venezuela (Bolivarian Republic of)") == "venezuela bolivarian republic of"


def test_missing_local_data_lists_exact_files(tmp_path):
    with pytest.raises(FileNotFoundError, match="ND_gain.xlsx"):
        require_files(tmp_path)


def test_alias_matches_known_country_labels():
    lookup = {**KNOWN_ALIASES, "alb": "ALB"}
    bad = []
    s = pd.Series([.4, .5, .7], index=["Czechia", "Türkiye", "Albania"])
    lookup["albania"] = "ALB"
    result = map_series(s, lookup, "test", bad)
    assert result["CZE"] == pytest.approx(.4)
    assert result["TUR"] == pytest.approx(.5)
    assert result["ALB"] == pytest.approx(.7)
    assert bad == []


def test_duplicate_inconsistent_scores_raise_error():
    raw = pd.Series([.1, .7], index=["Czech Republic", "Czechia"])
    with pytest.raises(ValueError, match="Conflicting"):
        map_series(raw, KNOWN_ALIASES, "co2", [])


def test_haversine_identical_is_zero_and_known_one_degree_distance():
    assert haversine_km(0, 0, 0, 0) == pytest.approx(0)
    assert haversine_km(0, 0, 0, 1) == pytest.approx(111.195, rel=.001)


def test_loader_end_to_end_with_small_local_excel_and_csv_fixtures(tmp_path):
    """Test true file parsers, not just in-memory demo models."""
    from data_loader import load_model_inputs
    codes = ["ALB", "AUS", "KIR", "KOS", "USA"]
    names = ["Albania", "Australia", "Kiribati", "Kosovo", "United States"]
    master = pd.DataFrame({
        "Name": names, "Alpha-2 code": ["AL", "AU", "KI", "XK", "US"],
        "Alpha-3 code": ["ALB", "AUS", "KIR", "KOS", "USA"], "Numeric code": [8, 36, 296, 0, 840],
        "Latitude": [41, -25, 1, 42, 37], "Longitude": [20, 133, 173, 21, -95]})
    master.to_csv(tmp_path / "Country_List_ISO_3166_Codes_Latitude_Longitude.csv", index=False)
    pd.DataFrame({"Name": ["Kosovo"], "ISO": ["KOS"]}).to_csv(tmp_path / "other.csv", index=False)
    ab = pd.DataFrame({"Country": names, "A": [8, 22, 3, 4, 35], "B": [.012, .018, .014, .011, .017]})
    ab.to_excel(tmp_path / "A&B values for RTS.xlsx", index=False)
    with pd.ExcelWriter(tmp_path / "Freedom_index.xlsx") as writer:
        pd.DataFrame({"placeholder": [0]}).to_excel(writer, sheet_name="meta", index=False)
        pd.DataFrame({"Country": names, "score": [68, 96, 81, 55, 83]}).to_excel(
            writer, sheet_name="data", index=False)
    pd.DataFrame({"Country": names, "score": [52, 19, 85, 62, 28]}).to_excel(
        tmp_path / "PassportIndex.xlsx", index=False)
    pd.DataFrame({"Country": names, "Population": [2_800_000, 26_000_000, 130_000, 1_800_000, 320_000_000]}).to_csv(
        tmp_path / "newPOP.csv", index=False)
    pd.DataFrame({"Metadata": list(range(5)), "Country": names, "Unemployment": [11, 4, 9, 17, 5]}).to_csv(
        tmp_path / "CIA_Unemployment.csv", index=False)
    pd.DataFrame({"Country": names, "score": [.55, .88, np.nan, np.nan, .79]}).to_excel(
        tmp_path / "ND_gain.xlsx", index=False)
    pd.DataFrame({"Country": names, "score": [.15, .75, .12, np.nan, .82]}).to_excel(
        tmp_path / "CO2.xlsx", index=False)
    pd.DataFrame({"Country": codes, "language1": ["Albanian", "English", "Gilbertese", "Albanian", "English"]}).to_csv(
        tmp_path / "languages.csv", index=False)
    # Follow original UN workbook shape: 15 preamble rows, index in second
    # column, origin country labels starting at column 9 (zero-based 8).
    headers = ["meta0", "Unnamed: 1", "meta2", "meta3", "meta4", "meta5", "meta6", "meta7"] + codes
    un = pd.DataFrame([[0, country, 0, 0, 0, 0, 0, 0] + [10]*5 for country in codes], columns=headers)
    with pd.ExcelWriter(tmp_path / "UN_MigrantStockByOriginAndDestination_2015.xlsx") as writer:
        un.to_excel(writer, index=False, startrow=15)
    inputs, coverage, unmatched = load_model_inputs(tmp_path)
    assert len(inputs.economy) == 5
    assert inputs.economy.index.equals(inputs.distance.index)
    assert inputs.migrant_stock.shape == (5, 5)
    assert inputs.nd_gain.isna().sum() == 2
    assert inputs.co2.isna().sum() == 1
    assert inputs.language.loc["ALB", "KOS"] == 0
    assert float(inputs.distance.loc["ALB", "ALB"]) == pytest.approx(0)
    assert coverage.in_baseline.sum() == 5
