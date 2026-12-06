"""Full-matrix preservation against the independently frozen pre-refactor model."""
from dataclasses import asdict, replace
import importlib.util
from pathlib import Path
import sys

import pandas as pd
import pytest

from data_loader import load_model_inputs
from model_core import Parameters, classroom_parameters, legacy_parameters, impute_climate, run_model

EXAMPLE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pre_refactor_core", EXAMPLE / "reference/model_core_a042102.py")
baseline = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = baseline
spec.loader.exec_module(baseline)


@pytest.fixture(scope="module")
def source():
    return impute_climate(load_model_inputs(EXAMPLE / "data")[0], "mean")[0]


def assert_preserved(actual, expected):
    for name in ("cost", "migration"):
        pd.testing.assert_frame_equal(getattr(actual, name), getattr(expected, name), check_exact=True)
    for name in ("immigration", "emigration", "net_migration"):
        pd.testing.assert_series_equal(getattr(actual, name), getattr(expected, name), check_exact=True)
    for name, value in expected.components.items():
        if isinstance(value, pd.DataFrame):
            pd.testing.assert_frame_equal(actual.components[name], value, check_exact=True)
        else:
            pd.testing.assert_series_equal(actual.components[name], value, check_exact=True)


def test_bare_entry_and_parameter_defaults_are_the_classroom_model(source):
    assert Parameters() == classroom_parameters()
    assert asdict(Parameters()) == asdict(baseline.classroom_parameters())
    assert_preserved(run_model(source), baseline.run_model(source, baseline.classroom_parameters()))
    assert_preserved(run_model(source, Parameters()), run_model(source))


@pytest.mark.parametrize("skill", [0, 20, 50, 75, 80, 90, 100])
def test_skill_scenarios_preserve_every_result_and_factor(source, skill):
    old = replace(baseline.classroom_parameters(), skill=skill)
    assert_preserved(run_model(source, Parameters(**asdict(old))), baseline.run_model(source, old))


@pytest.mark.parametrize("case", ["country_edits", "weight_edits", "climate_off", "previous_classroom"])
def test_edited_scenarios_preserve_every_result_and_factor(source, case):
    data = replace(source, economy=source.economy.copy(), nd_gain=source.nd_gain.copy(),
                   co2=source.co2.copy(), migrant_stock=source.migrant_stock.copy())
    old = baseline.classroom_parameters()
    if case == "country_edits":
        data.economy.loc["AUS", "Unemployment"] = .2
        data.economy.loc["AUS", "Population"] = 8_000_000
        data.nd_gain.loc["AUS"] = .65
        data.co2.loc["AUS"] = .4
        data.migrant_stock.loc["USA", "AUS"] = 77845
        old = replace(old, skill=75)
    elif case == "weight_edits":
        old = replace(old, alpha_distance=.25, alpha_history=.45,
                      delta1=.3, delta2=.7, gamma1=.8, gamma2=.2, rho1=.5, rho2=.5)
    elif case == "climate_off":
        old = replace(old, alpha_distance=.3, alpha_climate=0)
    else:
        old = replace(old, beta_skill=82, flow_formula="legacy", population_axis="destination")
    assert_preserved(run_model(data, Parameters(**asdict(old))), baseline.run_model(data, old))


def test_explicit_legacy_settings_preserve_frozen_research_defaults(source):
    assert asdict(legacy_parameters()) == asdict(baseline.Parameters())
    assert_preserved(run_model(source, legacy_parameters()), baseline.run_model(source))


def test_inactive_climate_display_does_not_change_model_outputs(source):
    params = replace(Parameters(), alpha_distance=.3, alpha_climate=0)
    without_display = run_model(source, params)
    with_display = run_model(source, params, include_inactive_climate=True)
    assert_preserved(with_display, without_display)
    assert "climate" in with_display.components
    assert "climate" not in without_display.components


def test_preservation_check_rejects_a_changed_weight(source):
    expected = baseline.run_model(source, baseline.classroom_parameters())
    changed = run_model(source, replace(Parameters(), alpha_distance=.25, alpha_history=.45))
    with pytest.raises(AssertionError):
        assert_preserved(changed, expected)


def test_paper_weight_validation_is_shared_by_notebook_and_direct_calls(source):
    with pytest.raises(ValueError, match="alpha weights"):
        run_model(source, replace(Parameters(), alpha_distance=.9))
    with pytest.raises(ValueError, match="rho weights"):
        run_model(source, replace(Parameters(), rho1=-.3, rho2=1.3))
