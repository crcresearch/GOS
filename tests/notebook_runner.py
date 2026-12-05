"""Execute model cells in a scratch directory, without Colab setup or source writes.

This checks computation only. It does not exercise Drive permissions, notebook
widgets, pip commands, or the Colab runtime. Setup changes must be reviewed here
explicitly rather than silently skipped by a broad substring match.
"""

import json
import shutil
from hashlib import sha256

import matplotlib.pyplot as plt


SETUP_CELLS = {
    1: """# When prompted, allow Google Colab to access your Google Drive. It will
# clone a copy of the GOS GitHub repository into your Google Drive.

from google.colab import drive
drive.mount('/content/gdrive')
%cd /content/gdrive/My Drive
!git clone https://github.com/crcresearch/GOS
%cd GOS
!pip install -r requirements.txt
!pip install shapely==1.8.0
!pre-commit install
%cd examples/multiscale-migration""",
    2: """import os
import sys
working_directory = os.path.abspath('')
sys.path.append(os.path.normpath(os.path.join(working_directory, "..", "..")))""",
    3: """# This library should be used to disable warnings during student use.  Turn on warnings when developing.
import warnings
warnings.filterwarnings('ignore')
#warnings.filterwarnings(action='once')""",
}

# The English climate notebook has a separate Colab/Drive setup. These hashes
# make any future setup edit fail until its local test adapter is reviewed.
# They are SHA-256 values of each cell's stripped source text.
CLIMATE_SETUP_DIGESTS = {
    1: "17286efd80814ed953a1fd70d61b9b929fe88799974c09881bb99cf01e4959d9",
    2: "d83648a224c0de38631747a324487ba067ab7e2495dfa5cb086a747e01318e2b",
}


def run_notebook(repository, filename, temporary_directory, monkeypatch):
    example = repository / "examples" / "multiscale-migration"
    cells = json.loads((example / filename).read_text(encoding="utf-8"))["cells"]
    climate_english = filename == "GOS+Multiscale+Migration+Model.ipynb"
    for index, expected in SETUP_CELLS.items():
        source = "".join(cells[index]["source"]).strip()
        if climate_english and index in CLIMATE_SETUP_DIGESTS:
            assert sha256(source.encode("utf-8")).hexdigest() == CLIMATE_SETUP_DIGESTS[index], (
                f"{filename}: setup cell {index} changed; review the local harness adapter"
            )
        else:
            assert source == expected.strip(), (
                f"{filename}: setup cell {index} changed; review the local harness adapter"
            )
    shutil.copytree(example / "data", temporary_directory / "data")
    monkeypatch.chdir(temporary_directory)
    if climate_english:
        # The skipped Colab cells normally put both module directories on the
        # path. Keep the computation and exported files in the scratch folder.
        monkeypatch.syspath_prepend(str(repository))
        monkeypatch.syspath_prepend(str(example))
    # The omitted path cell also imports these names for later notebook cells.
    namespace = {"__name__": "__main__", "os": __import__("os"), "sys": __import__("sys")}
    executed = []
    try:
        for index, cell in enumerate(cells):
            if cell["cell_type"] != "code" or index in SETUP_CELLS:
                continue
            source = "".join(cell["source"]).replace("%matplotlib inline", "")
            exec(compile(source, f"{filename}:cell-{index}", "exec"), namespace)
            executed.append(index)
    finally:
        plt.close("all")
    return namespace, executed
