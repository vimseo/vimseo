<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The `SensitivityAnalysisNode` performs the Sobol' analysis. The settings of each
sensitivity analysis are exposed as Pydantic models of
`vimseo.analysis_nodes.sensitivity.sensitivity_settings`, passed as the new setting
`sensitivity_settings` of `SensitivityAnalysisNodeSettings`, whose class selects the
analysis (Morris by default): `MorrisAnalysisSettings` (`n_replicates`, `step`,
`normalize`), `HSICAnalysisSettings` (`analysis_type`, `output_bounds`,
`statistic_estimator`, the covariance models, `seed`, `n_permutations`) and
`SobolAnalysisSettings` (`compute_second_order`, `algo`, `confidence_level`,
`use_asymptotic_distributions`, `n_replicates`). Given as a mapping, e.g. in a workflow
JSON file, the settings name their analysis by their key `sensitivity_algo`: `"Morris"`,
`"HSIC"` or `"Sobol"`. The model is sampled by the sensitivity analysis of GEMSEO
(`compute_samples`), whose samples are the result of the DOE sub-analysis node; the
simulations remain linked to the run of the analysis node. A new example estimates the
Sobol' indices of the `TanOpenHole` model on a Gaussian process surrogate.
