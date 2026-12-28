<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The surrogate model built by `SurrogateAnalysisNode` with a transformer (e.g. `RBFRegressor`, `GaussianProcessRegressor`) no longer predicts wrong values after its quality is evaluated with a resampling method (`KFOLDS`, `LOO`, `BOOTSTRAP`), and its `LEARN` quality is now correct. GEMSEO re-fitted the scalers of the surrogate on the last sub-sample of the resampling; the surrogate models built with an earlier version and a transformer should be built again.
