import os
from pathlib import Path

import pytest

os.environ.setdefault("MPLBACKEND", "Agg")


@pytest.fixture(autouse=True)
def isolated_neighborhoods():
    """The current API keeps its country registry at class scope."""
    from gos import Neighborhood

    names, namemap = Neighborhood._names, Neighborhood._namemap
    Neighborhood._names, Neighborhood._namemap = {}, {}
    yield
    Neighborhood._names, Neighborhood._namemap = names, namemap


@pytest.fixture
def repository():
    return Path(__file__).resolve().parents[1]
