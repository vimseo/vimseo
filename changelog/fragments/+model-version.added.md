<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The class attribute `VERSION` of a model (`version` in the YAML file of a declared model)
declares its version, to be changed when its results change. It is the read-only input
`model_version` of the model, so the simulations cached with another version are not used, and
the archived simulations can be filtered by version. The models without version are not
affected.

`IntegratedModel.context_variable_names` gives the names of the read-only inputs, and
`ModelDescription.version` the version.
