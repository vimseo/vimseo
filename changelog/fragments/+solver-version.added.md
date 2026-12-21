<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The class attribute `SOLVER` of a model (`solver` in the YAML file of a declared model) names the
solver it runs, i.e. its key in the solvers of the configuration. It is the read-only input
`solver` of the model.

The solvers of the configuration have a field `version`. It is the read-only input
`solver_version` of the models running this solver, and can be used in the commands of the
solver as `{{solver_version}}`. So the simulations cached with another version of the solver are
not used, and the archived simulations can be filtered by solver and by version. The models
without `SOLVER` and the configurations without `version` are not affected.
