<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The `SensitivityAnalysisNode` performs the Sobol' analysis (`sensitivity_algo="Sobol"`
or `"SobolAnalysis"`), either sampling the model with the DOE algorithm
`OT_SOBOL_INDICES` (`n_samples` is then required) or from the result of such a DOE
prepared in advance (`doe_result`). The settings of each sensitivity analysis are
exposed as Pydantic models of `vimseo.analysis_nodes.sensitivity.sensitivity_settings`,
passed as the new setting `sensitivity_settings` of `SensitivityAnalysisNodeSettings`,
like the `optimizer_settings` of `CalibrationStepSettings`: `MorrisAnalysisSettings`
(`n_replicates`, `step`, `normalize`), `HSICAnalysisSettings` (`analysis_type`,
`output_bounds`, `statistic_estimator`, the covariance models, `seed`,
`n_permutations`) and `SobolAnalysisSettings` (`compute_second_order`, `algo`,
`confidence_level`, `use_asymptotic_distributions`, `n_replicates`). If `None`, the
default settings of the analysis are used; the settings actually used are recorded in
the metadata of the result. A new example estimates the Sobol' indices of the
`TanOpenHole` model on a Gaussian process surrogate.
