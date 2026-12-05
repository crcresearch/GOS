import pickle

import pandas as pd

from gos import Neighborhood, World


def test_public_imports():
    namespace = {}
    exec("from gos import *", namespace)
    assert namespace["World"] is World
    assert namespace["Neighborhood"] is Neighborhood


def test_default_world_can_be_serialized():
    original = World(index=["AAA"])
    restored = pickle.loads(pickle.dumps(original))
    pd.testing.assert_frame_equal(restored.data, original.data)
    assert restored.processes == 1


def test_serialization_excludes_live_pool_without_mutating_world():
    world = World()
    world.pool = object()
    assert "pool" not in world.__getstate__()
    assert hasattr(world, "pool")


def test_country_translation_and_unknown_country():
    Neighborhood.update({"AAA": ["Country A", 1], "BBB": ["Country B", 2]})
    assert Neighborhood.translate(["Country A", 2, "AAA", "Unknown"]) == [
        "AAA", "BBB", "AAA", None
    ]


def test_matrix_intersection_uses_both_axes_and_updates_other_matrices():
    Neighborhood.update({"AAA": ["Country A"], "BBB": ["Country B"]})
    world = World(index=["AAA", "BBB"])
    world.update_neighborhoods(pd.DataFrame({"population": [10, 20]}, index=["AAA", "BBB"]))
    world.add_matrix("complete", pd.DataFrame([[0, 2], [3, 0]],
                                             index=["AAA", "BBB"], columns=["AAA", "BBB"]))
    world.add_matrix("incomplete", pd.DataFrame([[4], [5]],
                                               index=["Country A", "Country B"],
                                               columns=["Country A"]))
    assert list(world.data.index) == ["AAA"]
    for matrix in world.matrices.values():
        assert list(matrix.index) == ["AAA"]
        assert list(matrix.columns) == ["AAA"]
    assert world.matrices["incomplete"].loc["AAA", "AAA"] == 4


def test_known_countries_keep_values_after_unknown_labels_are_removed():
    Neighborhood.update({"AAA": ["Country A"], "BBB": ["Country B"]})
    world = World(index=["AAA", "BBB"])
    frame = pd.DataFrame([[0, 7, 8], [9, 0, 10], [11, 12, 0]],
                         index=["Country B", "Country A", "Unknown"],
                         columns=["Country B", "Country A", "Unknown"])
    matrix = world.add_matrix("flows", frame)
    assert set(matrix.index) == set(matrix.columns) == {"AAA", "BBB"}
    assert matrix.loc["BBB", "AAA"] == 7
    assert matrix.loc["AAA", "BBB"] == 9
