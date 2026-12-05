"""Clearly labeled artificial data solely to test that our software runs."""
import pandas as pd
import numpy as np
from model_core import ModelInputs


def synthetic_inputs():
    countries = pd.Index(["ALB", "AUS", "KIR", "KOS", "USA"], name="country")
    economics = pd.DataFrame({
        "A": [8, 22, 3, 4, 35], "B": [.012, .018, .014, .011, .017],
        "Freedom Index": [68, 96, 81, 55, 83],
        "Passport Index": [52, 19, 85, 62, 28],
        "Population": [2_800_000, 26_000_000, 130_000, 1_800_000, 320_000_000],
        "Unemployment": [.11, .04, .09, .17, .05]}, index=countries)
    distance = pd.DataFrame([
        [0, .72, .62, .08, .65], [.72, 0, .18, .70, .68],
        [.62, .18, 0, .60, .62], [.08, .70, .60, 0, .66],
        [.65, .68, .62, .66, 0]], index=countries, columns=countries, dtype=float)
    language = pd.DataFrame([[0 if i == j else 1 for j in range(5)] for i in range(5)],
                            index=countries, columns=countries, dtype=float)
    language.loc["ALB", "KOS"] = language.loc["KOS", "ALB"] = 0
    migrant_stock = pd.DataFrame(np.array([
        [100, 600, 15, 800, 1100], [1100, 300, 80, 150, 15000],
        [10, 20, 100, 5, 80], [850, 120, 3, 100, 1500],
        [2000, 6500, 50, 650, 25000]], dtype=float), index=countries, columns=countries)
    # Artificial omissions mirror the *pattern* discussed in the project notes,
    # not real ND-GAIN or World Bank values.
    nd = pd.Series([.55, .88, np.nan, np.nan, .79], index=countries)
    co2 = pd.Series([.15, .75, .12, np.nan, .82], index=countries)
    return ModelInputs(economics, distance, language, migrant_stock, nd, co2)
