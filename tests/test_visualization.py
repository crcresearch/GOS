import importlib

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from cartopy.feature import NaturalEarthFeature

from gos.visualization import MidPointNorm, map_plot, matrix_plot


def test_midpoint_normalization_round_trip():
    norm = MidPointNorm(vmin=-4, midpoint=0, vmax=8)
    values = np.array([-4., 0., 8.])
    np.testing.assert_allclose(norm(values), [0, .5, 1])
    np.testing.assert_allclose(norm.inverse(norm(values)), values)


def test_country_shapes_and_colorbar_render_without_network(tmp_path, monkeypatch):
    # Render bundled country geometry; omit only external Natural Earth backgrounds.
    # A real Colab acceptance run must also check those backgrounds and interaction.
    monkeypatch.setattr(NaturalEarthFeature, "geometries", lambda self: iter(()))
    module = importlib.import_module("gos.visualization.dfplot")
    assert len(module.dfplot) == len(module.isos) > 1
    assert {"USA", "CAN", "MEX"}.issubset(module.isos)
    result = map_plot(pd.Series({"USA": 4., "CAN": 2., "MEX": -1.}), title="Smoke test")
    figure = result.gcf()
    try:
        assert len(figure.axes) == 2, "Expected only a map axis and its colorbar"
        assert any(ax.get_label() == "<colorbar>" for ax in figure.axes)
        figure.canvas.draw()
        figure.savefig(tmp_path / "map.png")
        assert (tmp_path / "map.png").stat().st_size > 1000
    finally:
        plt.close("all")


def test_connection_map_has_only_a_geographic_axis(monkeypatch):
    monkeypatch.setattr(NaturalEarthFeature, "geometries", lambda self: iter(()))
    flows = pd.DataFrame([[0, 2], [3, 0]], index=["USA", "CAN"], columns=["USA", "CAN"])
    result = matrix_plot(flows)
    try:
        assert len(result.gcf().axes) == 1
        result.gcf().canvas.draw()
    finally:
        plt.close("all")
