"""Run the original student notebook through its editing, maps, and exports."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import sys
from types import ModuleType, SimpleNamespace

import numpy as np
import pandas as pd
import pytest


EXAMPLE = Path(__file__).resolve().parents[1]
NOTEBOOK = EXAMPLE / "GOS+Multiscale+Migration+Model.ipynb"
SPANISH_NOTEBOOK = EXAMPLE / "Spanish+GOS+Multiscale+Migration+Model.ipynb"
NOTEBOOKS = [NOTEBOOK, SPANISH_NOTEBOOK]


def run_student_notebook(tmp_path, monkeypatch, *, edit=False, notebook_path=NOTEBOOK):
    project = tmp_path / "multiscale-migration"
    project.mkdir(parents=True)
    shutil.copytree(EXAMPLE / "data", project / "data")
    monkeypatch.chdir(project)

    # The actual Colab setup and Cartopy map rendering are tested manually in
    # a fresh Colab runtime. Record map inputs while exercising all model cells.
    maps = []
    fake_gos = ModuleType("gos")
    fake_gos.World = lambda index: SimpleNamespace(
        data=pd.DataFrame(index=index), matrices={}
    )
    fake_vis = ModuleType("gos.visualization")
    fake_vis.map_plot = lambda frame, **kwargs: maps.append((frame.copy(), kwargs))
    fake_vis.MidPointNorm = object
    fake_gos.visualization = fake_vis
    monkeypatch.setitem(sys.modules, "gos", fake_gos)
    monkeypatch.setitem(sys.modules, "gos.visualization", fake_vis)

    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    namespace = {"__name__": "__main__"}
    with redirect_stdout(io.StringIO()):
        for position, cell in enumerate(notebook["cells"]):
            if cell["cell_type"] != "code":
                continue
            source = "".join(cell["source"])
            if "# One-time setup:" in source:
                continue
            if edit and "# world.data.loc[\"AUS\", \"Unemployment\"] = .058" in source:
                source = source.replace(
                    '# world.data.loc["AUS", "Unemployment"] = .058',
                    'world.data.loc["AUS", "Unemployment"] = .2',
                ).replace(
                    'run_name = "climate_default"', 'run_name = "edited_case"'
                )
            source = "\n".join(
                line for line in source.splitlines()
                if not line.lstrip().startswith(("%", "!"))
            )
            exec(compile(source, f"notebook cell {position}", "exec"), namespace)
    return project, namespace, maps


@pytest.mark.parametrize("notebook_path", NOTEBOOKS, ids=["English", "Spanish"])
def test_original_notebook_runs_all_and_preserves_student_outputs(tmp_path, monkeypatch, notebook_path):
    project, ns, maps = run_student_notebook(tmp_path, monkeypatch, notebook_path=notebook_path)
    demand = ns["climate_result"]
    assert len(demand.countries) == 137
    assert list(demand.cost.index) == list(demand.migration.index)
    assert np.isfinite(demand.cost.to_numpy()).all()
    assert np.isfinite(demand.migration.to_numpy()).all()
    assert ns["previous_result"].migration.to_numpy().sum() != demand.migration.to_numpy().sum()
    assert ns["climate_parameters"].beta_skill == 50
    assert ns["climate_parameters"].flow_formula == "paper"
    assert (demand.emigration / ns["model_inputs"].economy["Population"] <= .15 + 1e-12).all()
    # No weights or factor functions change in the previous/revised comparison.
    for name in ("alpha_distance", "alpha_history", "alpha_language", "alpha_political",
                 "alpha_climate", "delta1", "delta2", "gamma1", "gamma2", "rho1", "rho2"):
        assert getattr(ns["climate_parameters"], name) == getattr(ns["previous_parameters"], name)
    assert ns["climate_imputation"]["country"].tolist() == ["KIR"]
    assert len(maps) == 6
    np.testing.assert_array_equal(
        ns["sampled_demand"].sum(axis=0),
        np.rint(demand.emigration).astype(np.int64),
    )
    for label in ("immigration", "emigration", "net_migration", "sampled_demand"):
        assert (project / "data" / f"climate_default_{label}.xlsx").is_file()
    assert "ND-GAIN Difference" in ns["world"].matrices
    assert "CO2 Difference" in ns["world"].matrices
    assert "Climate Change" in ns["world"].matrices


@pytest.mark.parametrize("notebook_path", NOTEBOOKS, ids=["English", "Spanish"])
def test_student_edit_changes_results_and_export_name(tmp_path, monkeypatch, notebook_path):
    _, original, _ = run_student_notebook(tmp_path / "before", monkeypatch, notebook_path=notebook_path)
    _, edited, _ = run_student_notebook(tmp_path / "after", monkeypatch,
                                       edit=True, notebook_path=notebook_path)
    assert edited["world"].data.loc["AUS", "Unemployment"] == .2
    assert not original["climate_result"].migration.equals(
        edited["climate_result"].migration
    )
    assert (tmp_path / "after/multiscale-migration/data/edited_case_immigration.xlsx").is_file()


@pytest.mark.parametrize("notebook_path", NOTEBOOKS, ids=["English", "Spanish"])
def test_skill_choice_survives_run_all_in_same_runtime(notebook_path):
    from ipywidgets import IntSlider

    cells = json.loads(notebook_path.read_text(encoding="utf-8"))["cells"]
    source = next(
        "".join(cell["source"])
        for cell in cells
        if cell["cell_type"] == "code"
        and "selected_skill = skill.value" in "".join(cell["source"])
    )
    namespace = {"IntSlider": IntSlider, "display": lambda widget: None}
    exec(source, namespace)
    namespace["skill"].value = 75
    exec(source, namespace)
    assert namespace["skill"].value == 75


def assert_matching_code_cells(english, spanish):
    english_code = [cell["source"] for cell in english["cells"] if cell["cell_type"] == "code"]
    spanish_code = [cell["source"] for cell in spanish["cells"] if cell["cell_type"] == "code"]
    assert spanish_code == english_code, "The language versions must use identical computation cells"


def test_language_versions_share_code_cells():
    assert_matching_code_cells(json.loads(NOTEBOOK.read_text(encoding="utf-8")),
                               json.loads(SPANISH_NOTEBOOK.read_text(encoding="utf-8")))


@pytest.mark.parametrize("edit", [False, True], ids=["default", "edited"])
def test_language_versions_produce_identical_results(tmp_path, monkeypatch, edit):
    _, english, _ = run_student_notebook(tmp_path / "english", monkeypatch,
                                         edit=edit, notebook_path=NOTEBOOK)
    _, spanish, _ = run_student_notebook(tmp_path / "spanish", monkeypatch,
                                         edit=edit, notebook_path=SPANISH_NOTEBOOK)
    for result_name in ("climate_result", "previous_result"):
        for name in ("migration", "cost"):
            pd.testing.assert_frame_equal(getattr(english[result_name], name),
                                           getattr(spanish[result_name], name), check_exact=True)
        for name in ("immigration", "emigration", "net_migration"):
            pd.testing.assert_series_equal(getattr(english[result_name], name),
                                            getattr(spanish[result_name], name), check_exact=True)
    pd.testing.assert_frame_equal(english["sampled_demand"], spanish["sampled_demand"],
                                   check_exact=True)
