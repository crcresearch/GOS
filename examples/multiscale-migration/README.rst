Multiscale migration student notebooks
--------------------------------------

The English notebook, GOS+Multiscale+Migration+Model.ipynb, and the Spanish
notebook, Spanish+GOS+Multiscale+Migration+Model.ipynb, run the same
137-country climate model by default. Both retain the skill slider, editable
scenario values, world maps, country-pair comparison, and four Excel exports.
See COLAB_CLIMATE_GUIDE.md for the Colab workflow and CLIMATE_REVIEW.md for
the documented model settings. The Spanish notebook includes Spanish
explanations; computation cells and export formats are identical.

The original Spanish guide describes the previous historical model:

https://docs.google.com/document/d/1I8UxXTvOOmtXZJbSE91E6V1halNUiL59fVe0rFHsdeU/edit?usp=sharing

The original English Google Doc also describes the previous no-climate model:

https://docs.google.com/document/d/1tEVegcXoUq_Lt0dlx5NijjBfmc9HqvdD4zeBCWHTXW0/edit?usp=sharing

Those externally maintained guides need a separate review before classroom
distribution. The frozen historical notebooks remain available under reference/
for equation reconciliation; they are not the current classroom entry points.

Developer validation from this directory::

   python -m pytest -q tests
   python reconcile_notebook_equations.py
