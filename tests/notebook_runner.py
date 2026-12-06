"""Execute model cells in a scratch directory, without Colab setup or source writes.

This checks computation only. It does not exercise Drive permissions, notebook
widgets, pip commands, or the Colab runtime. Setup changes must be reviewed here
explicitly rather than silently skipped by a broad substring match.
"""

import json
import shutil
from hashlib import sha256

import matplotlib.pyplot as plt


WARNING_CELL = """# This library should be used to disable warnings during student use.  Turn on warnings when developing.
import warnings
warnings.filterwarnings('ignore')
#warnings.filterwarnings(action='once')"""

# Both classroom notebooks share the same Colab/Drive setup. These hashes
# make any future setup edit fail until its local test adapter is reviewed.
# They are SHA-256 values of each cell's stripped source text.
CLIMATE_SETUP_DIGESTS = {
    1: "31875e70164a9a83158b8c16151b3000765215d6a4b3bb87dc4bd6359ca77fa5",
    2: "d83648a224c0de38631747a324487ba067ab7e2495dfa5cb086a747e01318e2b",
}


def run_notebook(repository, filename, temporary_directory, monkeypatch):
    example = repository / "examples" / "multiscale-migration"
    cells = json.loads((example / filename).read_text(encoding="utf-8"))["cells"]
    for index, expected in CLIMATE_SETUP_DIGESTS.items():
        source = "".join(cells[index]["source"]).strip()
        assert sha256(source.encode("utf-8")).hexdigest() == expected, (
            f"{filename}: setup cell {index} changed; review the local harness adapter"
        )
    assert "".join(cells[3]["source"]).strip() == WARNING_CELL.strip(), (
        f"{filename}: warning cell changed; review the local harness adapter"
    )
    shutil.copytree(example / "data", temporary_directory / "data")
    monkeypatch.chdir(temporary_directory)
    # The skipped Colab cells normally put both module directories on the
    # path. Keep the computation and exported files in the scratch folder.
    monkeypatch.syspath_prepend(str(repository))
    monkeypatch.syspath_prepend(str(example))
    # The omitted path cell also imports these names for later notebook cells.
    namespace = {"__name__": "__main__", "os": __import__("os"), "sys": __import__("sys")}
    executed = []
    try:
        for index, cell in enumerate(cells):
            if cell["cell_type"] != "code" or index in (*CLIMATE_SETUP_DIGESTS, 3):
                continue
            source = "".join(cell["source"]).replace("%matplotlib inline", "")
            exec(compile(source, f"{filename}:cell-{index}", "exec"), namespace)
            executed.append(index)
    finally:
        plt.close("all")
    return namespace, executed
