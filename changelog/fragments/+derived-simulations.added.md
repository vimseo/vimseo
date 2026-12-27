<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The derivatives of a simulation can be archived and linked to it. `IntegratedModel.archive_derived_simulation()` archives them as a simulation of `derivative_order` 1, with the `run_id` of the simulation differentiated (`parent_run_id`) and the input component of the derivatives (`derivative_wrt`); `ModelResult` has these three properties. `ModelResults.derivatives(run_id)` finds the derivatives of a simulation. `search_model_results()` and `open_model_results()` return the simulations of the models only by default; their new argument `derivative_order` selects the derivatives (1) or both (`None`). The derivatives are never put in a cache by `create_cache_from_archive()` nor `ModelResults.to_cache()`.
