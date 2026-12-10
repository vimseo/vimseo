<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

**Breaking change:** the setting `n_replicates` of `SensitivityAnalysisNodeSettings`
is removed; the number of trajectories of the Morris analysis is now the setting
`n_replicates` of `MorrisAnalysisSettings`, passed as `sensitivity_settings`:
`SensitivityAnalysisNodeSettings(sensitivity_algo="Morris",
sensitivity_settings=MorrisAnalysisSettings(n_replicates=5))`, or
`"sensitivity_settings": {"n_replicates": 5}` in a workflow JSON file. The relative
step of the Morris DOE, formerly fixed to 0.05, is the setting `step`.
