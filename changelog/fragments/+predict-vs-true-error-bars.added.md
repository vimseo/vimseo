<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The predict-versus-true plot of a validation case shows the uncertainties of the reference
and of the simulation by error bars, distinguishes the points whose gap is larger than the
95% uncertainty, and has a second panel with the ratio of the simulated and reference
values. For stochastic points, the uncertainties come from the samples and from the
settings `typeb_uncertainties` and `simulated_uncertainties` of the points. For a
deterministic validation case, the new setting `typeb_uncertainties` of
`DeterministicValidationCaseSettings` gives the uncertainty of the measurements.
`PredictVsTrue.execute` has the new arguments `reference_uncertainties` and
`simulated_uncertainties`.
