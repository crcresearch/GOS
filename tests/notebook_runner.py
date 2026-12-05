"""Execute model cells in a scratch directory, without Colab setup or source writes.

This checks computation only. It does not exercise Drive permissions, notebook
widgets, pip commands, or the Colab runtime. Setup changes must be reviewed here
explicitly rather than silently skipped by a broad substring match.
"""

import json
import shutil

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


def run_notebook(repository, filename, temporary_directory, monkeypatch):
    example = repository / "examples" / "multiscale-migration"
    cells = json.loads((example / filename).read_text(encoding="utf-8"))["cells"]
    for index, expected in SETUP_CELLS.items():
        assert "".join(cells[index]["source"]).strip() == expected.strip(), (
            f"{filename}: setup cell {index} changed; review the local harness adapter"
        )
    shutil.copytree(example / "data", temporary_directory / "data")
    monkeypatch.chdir(temporary_directory)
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
