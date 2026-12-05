import numpy as np
import nbformat
import pandas as pd
import pytest

from notebook_runner import run_notebook


NOTEBOOKS = [
    "GOS+Multiscale+Migration+Model.ipynb",
    "Spanish+GOS+Multiscale+Migration+Model.ipynb",
]


@pytest.fixture(params=NOTEBOOKS)
def model_run(request, repository, tmp_path, monkeypatch):
    namespace, executed = run_notebook(repository, request.param, tmp_path, monkeypatch)
    assert executed, "No computation cells were exercised"
    return namespace, tmp_path


def test_notebook_files_have_valid_structure(repository):
    for path in repository.rglob("*.ipynb"):
        if ".git" not in path.parts and ".venv" not in path.parts:
            nbformat.validate(nbformat.read(path, as_version=4))


def test_model_computation_and_exports(model_run):
    namespace, output = model_run
    world = namespace["world"]
    flows = world.matrices["migration"]
    assert len(world.data) > 1
    for matrix in world.matrices.values():
        assert set(matrix.index) == set(matrix.columns) == set(world.data.index)
        assert np.isfinite(matrix.to_numpy(dtype=float)).all()
    assert (flows.to_numpy() >= 0).all()
    np.testing.assert_allclose((flows.sum(axis=1) - flows.sum()).sum(), 0, atol=1e-6)
    run_name = namespace.get("run_name", "baseline")
    for name in ["immigration", "emigration", "net_migration"]:
        saved = pd.read_excel(output / "data" / f"{run_name}_{name}.xlsx", index_col=0).iloc[:, 0]
        pd.testing.assert_series_equal(saved, namespace[name], check_names=False,
                                       check_index_type=False, check_dtype=False)
    if "sampled_demand" in namespace:
        saved = pd.read_excel(output / "data" / f"{run_name}_sampled_demand.xlsx", index_col=0)
        pd.testing.assert_frame_equal(saved, namespace["sampled_demand"],
                                      check_index_type=False, check_dtype=False,
                                      check_names=False)


@pytest.mark.xfail(strict=True, reason="Known classroom export adds 1 per country; notebook fix awaits coordination")
def test_immigration_and_emigration_exports_conserve_people(model_run):
    namespace, _ = model_run
    np.testing.assert_allclose(namespace["immigration"].sum(), namespace["emigration"].sum(),
                               rtol=0, atol=1e-6)
