<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

**Breaking change:** the settings `sensitivity_algo` and `n_replicates` of
`SensitivityAnalysisNodeSettings` are removed. The sensitivity analysis is selected by
the class of the new setting `sensitivity_settings` (see the added features), e.g.
`SensitivityAnalysisNodeSettings(sensitivity_settings=MorrisAnalysisSettings(n_replicates=5))`,
or by its key `sensitivity_algo` in a workflow JSON file:
`"sensitivity_settings": {"sensitivity_algo": "Morris", "n_replicates": 5}`. The
relative step of the Morris DOE, formerly fixed to 0.05, is the setting `step`.

**Breaking change:** the Morris analysis of the `SensitivityAnalysisNode` no longer
accepts a DOE prepared in advance (`doe_result` or `dataset`): it always samples the
model, like the Sobol' analysis, since its indices depend on the structure of its DOE.
Only the HSIC analysis uses samples prepared in advance.
