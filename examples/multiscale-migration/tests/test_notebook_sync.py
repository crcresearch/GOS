from copy import deepcopy
import json

import pytest

from sync_notebooks import ENGLISH, SPANISH, check_synchronized, synchronized_notebook


def test_checked_in_notebooks_match_canonical_code():
    check_synchronized(json.loads(ENGLISH.read_text()), json.loads(SPANISH.read_text()))


def test_sync_detects_and_repairs_code_drift_without_changing_translation():
    en = json.loads(ENGLISH.read_text())
    es = json.loads(SPANISH.read_text())
    before = deepcopy(es)
    code_cell = next(cell for cell in es["cells"] if cell["cell_type"] == "code")
    code_cell["source"] = ["raise RuntimeError('deliberate drift')"]
    with pytest.raises(ValueError, match="out of sync"):
        check_synchronized(en, es)
    repaired = synchronized_notebook(en, es)
    assert repaired == before
    assert code_cell["source"] == ["raise RuntimeError('deliberate drift')"]  # no mutation
    assert synchronized_notebook(en, repaired) == repaired  # idempotent


def test_sync_rejects_misaligned_cell_structure():
    en = json.loads(ENGLISH.read_text())
    es = json.loads(SPANISH.read_text())
    es["cells"].pop(0)
    with pytest.raises(ValueError, match="cell structures"):
        synchronized_notebook(en, es)
