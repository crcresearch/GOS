Multiscale migration student notebooks
--------------------------------------

The original English student notebook,
GOS+Multiscale+Migration+Model.ipynb, now runs the 137-country climate
model by default. It retains the skill slider, editable scenario values,
world maps, country-pair comparison, and Excel exports. See
COLAB_CLIMATE_GUIDE.md for the current English Colab instructions and
CLIMATE_REVIEW.md for the documented model settings.

The Spanish notebook has not yet been updated and continues to use the
historical model. Its original guide is here:

https://docs.google.com/document/d/1I8UxXTvOOmtXZJbSE91E6V1halNUiL59fVe0rFHsdeU/edit?usp=sharing

The original English Google Doc describes the previous no-climate notebook;
it should be revised before distributing the climate notebook to students:

https://docs.google.com/document/d/1tEVegcXoUq_Lt0dlx5NijjBfmc9HqvdD4zeBCWHTXW0/edit?usp=sharing

Developer validation from this directory::

   python -m pytest -q tests
   python reconcile_notebook_equations.py
