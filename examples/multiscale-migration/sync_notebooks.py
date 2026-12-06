"""Synchronize classroom code from English to Spanish, retaining translated text.

English is the canonical source for shared code. Change explanations in each
language directly; maintain matching cell types/order in both notebooks.
Use --write to synchronize, or --check (the default) to detect drift without edits.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGLISH = HERE / "GOS+Multiscale+Migration+Model.ipynb"
SPANISH = HERE / "Spanish+GOS+Multiscale+Migration+Model.ipynb"


def synchronized_notebook(english, spanish):
    """Return a copy; never silently realign incompatible notebook structures."""
    en_types = [cell["cell_type"] for cell in english["cells"]]
    es_types = [cell["cell_type"] for cell in spanish["cells"]]
    if en_types != es_types:
        raise ValueError("Notebook cell structures differ; align translated sections before synchronizing")
    result = deepcopy(spanish)
    for en_cell, es_cell in zip(english["cells"], result["cells"]):
        if en_cell["cell_type"] == "code":
            es_cell["source"] = deepcopy(en_cell["source"])
            # Generated classroom sources must not ship stale execution results.
            es_cell["execution_count"] = None
            es_cell["outputs"] = []
    return result


def check_synchronized(english, spanish):
    generated = synchronized_notebook(english, spanish)
    if generated != spanish:
        raise ValueError("Spanish code is out of sync; run python sync_notebooks.py --write")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args()
    english = json.loads(ENGLISH.read_text(encoding="utf-8"))
    spanish = json.loads(SPANISH.read_text(encoding="utf-8"))
    if args.write:
        generated = synchronized_notebook(english, spanish)
        if generated != spanish:
            SPANISH.write_text(json.dumps(generated, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("Spanish code synchronized; translated text preserved.")
    else:
        check_synchronized(english, spanish)
        print("English and Spanish code cells are synchronized.")


if __name__ == "__main__":
    main()
