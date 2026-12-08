

<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

<!--
Changelog titles are:
- Added: for new features.
- Changed: for changes in existing functionality.
- Deprecated: for soon-to-be removed features.
- Removed: for now removed features.
- Fixed: for any bug fixes.
- Security: in case of vulnerabilities.
-->

# Changelog

All notable changes of this project will be documented here.

The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.0.0)
and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

<!-- towncrier release notes start -->

# Version 0.2.0 (12/08/2026)

## Added

- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->


  `JobExecutor.update_options(**options)` changes some user job options of an executor, keeping the others, and validates them with the user job options model of the executor.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  A `BaseDisciplineModel` bounds its inputs with a JSON grammar file, declared by
  `_INPUT_GRAMMAR_FILE`, which replaces the input grammar of the discipline: it declares
  all the inputs of the discipline and can only restrict them. The component wrapping
  the discipline gets the JSON grammar of the file, from which the model input bounds
  are read; the input grammar of the model remains a `SimplerGrammar`, and the
  discipline keeps its own grammar. An input out of the bounds makes the simulation
  fail. The new helpers of `vimseo.utilities.json_grammar_utils` are `read_json_grammar`,
  `to_json_grammar`, `check_grammar_restriction` and `check_material_bounds`.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  A `BaseDisciplineModel` takes a material, declared by `MATERIAL_FILE` or passed to its
  constructor (`material=...`, also through `create_model`). The material values are
  the default values of the discipline inputs of the same names. A `ValueError` is
  raised when a material property is not an input of the discipline.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  A model wrapping a GEMSEO discipline can be declared in a YAML file, without writing
  Python nor installing code. The models declared in the directories of
  `VIMSEO_MODELS_PATH` are created by name, as any model. The command `vimseo_wrap`
  writes the JSON input grammar of a declared model from its discipline
  (`write-grammar`), to be completed with bounds, and checks a declaration (`check`),
  telling whether `create_model` finds the model. The discipline of a declared model
  is created when the model is first instantiated, and the model factory logs a
  warning for a declared model named like another model. See the example
  `02_integrated_models/plot_06_declarative_model.py`.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  Each GitHub release publishes a `constraints.txt` holding the dependency versions the
  tests of the release pass with, for every OS and every supported Python:
  `pip install "vimseo==X.Y.Z" -c <release URL>/constraints.txt` gives a reproducible
  environment (see the Tested dependency versions page of the user guide). `tools/offline_bundle/build_offline_bundle.py` builds a bundle installing
  VIMSEO, its plugins and their dependencies on a machine without internet access, at
  the tested versions of the release by default, and `install.py` installs it there (see
  the Offline installation page of the user guide).
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  The command `dashboard_results` takes `--plugin-path`, a directory searched for the models of the results (prepended to `GEMSEO_PATH`), and passes its other arguments on to `streamlit run`. The Model Results page explains how to declare a model which cannot be reloaded, instead of failing.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  The command `dashboard_results`, formerly provided by the plugin `vimseo-dashboards`, is now part of VIMSEO and requires the `dashboard` extra (`pip install "vimseo[dashboard]"`, plus the `mlflow` extra to explore an MLflow archive). Its pages are **Analysis Node Results** (any analysis node result, loaded from a file, an archive or a URI, with a specific view for a validation case), **Parameter Space** (the edition of a parameter space) and **Model Results** (the model results of an archive, refined by study, model, load case, status or query). The package `vimseo_dashboards` becomes `vimseo.dashboards`: its modules `analysis_node_result`, `model_results`, `space`, `validation` and `main_dashboard` keep their names, while `vimseo_dashboards.lib.result_loader`, `result_view`, `sidebar` and `utils` move to `vimseo.dashboards.visualisation`, and `vimseo_dashboards.lib.generic_layout` and `identity` are replaced by those of `vimseo.dashboards.visualisation`. Uninstall `vimseo-dashboards` (`pip uninstall vimseo-dashboards`) so that two commands `dashboard_results` do not conflict.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  `BaseComponent.is_run_component` tells whether a component runs the external software of its model: `PreRunPostModel` sets it on its run-processor, and `IntegratedModel.run` is the component having it, else the first component, instead of the component at a position given by the private `_RUN_COMPONENT_INDEX`, which is removed. `IntegratedModel.run` raises a `ValueError` when several components have it.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  `Curve.compute(x, interpolate=False)` computes the ordinate of a curve at an abscissa, as a float, or its ordinates at abscissas, as an array: the ordinates of the closest points by default, or interpolated linearly with `interpolate=True`, which raises a `ValueError` when the abscissas of the curve are not strictly monotonic or outside them.

- Archive of the results of the tools. Each time a tool is executed, its result is
  written under `{directory_archive_root}/tools/{tool_name}/{tool_run_id}/`
  (`{tool_name}_result.hdf5`, named as by `save_results()`, and
  `{tool_name}_result_metadata.json`, a readable summary with the status of the run,
  its settings and the identifiers of its simulations and of its parent and child
  tool runs). The
  archive is searched with `DirectoryToolArchive.search_tool_runs()`, a result is read
  back with `get_tool_result()`, and `find_tool_runs_of_simulation()` gives the tool
  runs which used a simulation. It is enabled by default with the archive manager of
  the simulations (`DirectoryArchive`), in `default_archive/`. It is configured
  by the `archive_manager` and `directory_archive_root` arguments of any tool (the
  settings of `ArchiveLocationSettings`, shared with the models), or by
  `tool_archive_manager` in the configuration (`none` disables it). The subtools of
  a composite tool use its archive settings, unless they were given their own. A
  tool run which raised is archived with the status `FAILED`, and an error of the
  archive is logged without losing the result.
- Unique identifiers linking the simulations and the tool results. A simulation
  really run has a `run_id` metadata, and a `tool_run_id` metadata which is the
  run of the tool that executed it (empty otherwise). A tool result has
  `metadata.tool_run_id`, `metadata.parent_tool_run_id`, `metadata.child_tool_run_ids` and
  `metadata.simulation_run_ids`, the latter including the simulations retrieved from
  the model cache. A simulation retrieved from the cache keeps the identifiers of the
  run which created it. The simulations executed by a thread or a process pool
  started during a tool run are not recorded.
- `PostProcessor.POSTPROCESS_DESPITE_FAULTY_RUN`: a post-processor can opt in to
  postprocess a faulty run, provided that `_can_postprocess()` finds what it needs
  in the job directory.
- `solver_utilities.evaluate_modulus_10_50()` (strain- or stress-based interval)
  and `solver_utilities.evaluate_modulus_e005_e025()`.

## Changed

- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  **Breaking change.** The inputs and outputs of `BendingTestAnalytical` are renamed, together with those of `BendingBeamFem` in vimseo-abaqus, so that both models are still compared by name: the vectors along the beam axis are suffixed by `_profile`, and their positions are named `position_profile_for_<quantity>`. Rename `imposed_dplt` into `imposed_displacement`, `relative_dplt_location` into `relative_load_location`, `dplt` into `deflection_profile`, `dplt_grid` into `position_profile_for_deflection`, `moment` into `moment_profile`, `moment_grid` into `position_profile_for_moment`, `maximum_dplt` into `maximum_deflection`, `location_max_dplt` into `location_max_deflection`, `dplt_at_force_location` into `deflection_at_load_point`, and the outputs of the pre-processors `quadratic_moment` into `second_moment_of_area` and `imposed_dplt_location` into `load_location`. The boundary condition variables of the `Beam_*` load cases are renamed accordingly. The plots are named after the new names, e.g. `deflection_profile_vs_position_profile_for_deflection`. The results archived before this change keep the former names.

  `maximum_deflection` is zero, no longer NaN, when the deflection is zero everywhere.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  **Breaking change:** a `Material` whose property names are not unique, in a material
  relation or over several ones, now raises a `ValueError` naming the duplicated
  properties. A duplicate used to silently override the value of the first property in
  `Material.get_values_as_dict()`, and thus the default input of the model.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  **Breaking change:** the "tool" concept is renamed "analysis node", without
  deprecation aliases:

  - The package `vimseo.tools` is now `vimseo.analysis_nodes`, and its modules follow
    (`base_tool` → `base_analysis_node`, `post_tools` → `post_analysis_nodes`,
    `tools_factory` → `analysis_nodes_factory`, ...).
    `vimseo.storage_management.tool_archive` is now
    `vimseo.storage_management.analysis_node_archive`.
  - The classes ending with `Tool` now end with `AnalysisNode` (`BaseTool` →
    `BaseAnalysisNode`, `DOETool` → `DOEAnalysisNode`, `SpaceToolResult` →
    `SpaceAnalysisNodeResult`, `DirectoryToolArchive` → `DirectoryAnalysisNodeArchive`,
    ...). `BaseAnalysisTool` is removed: the analyses derive from
    `BaseCompositeAnalysisNode`. `ToolsFactory` is now `AnalysisNodesFactory` and
    `AnalysisToolsFactory` is now `CompositeAnalysisNodesFactory`.
  - The functions, methods, arguments and settings containing `tool` now contain
    `analysis_node`, e.g. `load_tool_results` → `load_analysis_node_results`,
    `search_tool_runs` → `search_analysis_node_runs`, `subtools` →
    `sub_analysis_nodes`, `tool_run_id` → `analysis_node_run_id`, and the setting
    `tool_archive_manager` (`VIMSEO_TOOL_ARCHIVE_MANAGER`) →
    `analysis_node_archive_manager` (`VIMSEO_ANALYSIS_NODE_ARCHIVE_MANAGER`).
  - The command `visualize_tool_result` is now `visualize_analysis_node_result`.
  - The archives use the new names: the directory `{study}/tools/` is now
    `{study}/analysis_nodes/`, the MLflow run kind `tool_run` is now
    `analysis_node_run`, the tags `vimseo.tool_*` are now `vimseo.analysis_node_*`, the
    URI scheme `tool-run:` is now `analysis-node-run:` and the metadata field
    `tool_run_id` is now `analysis_node_run_id`. The archives of tool runs written by a
    previous version can no longer be read.

  To adapt, replace `tool` by `analysis_node` and `Tool` by `AnalysisNode` in the
  imports and the names, and archive the analyses again.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  **Breaking change:** the bounds of the material of a model shall be within the
  bounds of the JSON input grammars of its components, so that an uncertain space
  built from the material only yields valid inputs. Otherwise, the construction of
  the model raises a `ValueError` naming the properties concerned. A material
  property without bounds (±1e12 by default) is thus rejected when the grammar
  bounds the input. Only the properties that are inputs bounded by such a grammar
  (`minimum` or `maximum` of `items`) are checked. To fix a material file, set the
  `lower_bound` and `upper_bound` of these properties within the bounds of the
  grammar, and their `value` between them.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  **Breaking change:** the value of a `MaterialProperty` shall be within its bounds;
  otherwise, a `ValueError` is raised.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  A `BaseComponent` given a `material_grammar_file` raises a `TypeError` explaining that a material grammar requires a `JSONGrammar` when its input grammar is of another type, instead of an `AttributeError` about `update_from_file`.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  Continued the public-API restriction pass on `analysis_nodes/io/` and `workflow/`:

  - Fixed the stale `results` class annotations on the file readers of
    `vimseo.analysis_nodes.io` (`ReaderFileDataFrame`, `ReaderFileGemseoDataset`, `ReaderFileTecplot`,
    `MaterialReader`, `ParameterSpaceReader`): the real attribute is singular, `result`,
    and in one case (`ReaderFileGemseoDataset`) the annotated type itself was wrong
    (`IODataset` instead of `DatasetResult`).
  - `vimseo.workflow.workflow_step`: renamed `deserialize_pydantic_settings`,
    `serialize_pydantic_settings` and `create_pydantic_model` to `_protected`, as they
    are only used within this module. `get_pydantic_model_item`, used directly by
    `vimseo.dashboards.workflow.dashboard_workflow_model`, stays public, as does
    everything else on `Workflow`/`WorkflowStep` (all exercised directly by
    `tests/workflow/`).

  `storage_management/` (archive and scratch managers, excluding `analysis_node_archive/`
  already audited) was also reviewed: its public surface is a cross-module contract
  between `IntegratedModel` and the `DirectoryArchive`/`MlflowArchive`/`DirectoryScratch`
  backends, and every member is either an abstract interface method or directly tested
  -- no change needed there.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  Renamed several `BaseAnalysisNode` members that had no real usage outside the analysis node framework
  itself (verified against `vimseo-abaqus`, `vimseo-airframe`, `vimseo-composites`,
  `vimseo-dashboards`, and the VTT GUI adapter) to be `_protected`:
  `validate` (and `BaseCompositeAnalysisNode.validate`), `report_name`, `time`, `option_names`,
  `grammar`, `settings_names`, `settings`. Also renamed the `BaseAnalysisNode.results` class
  annotation, which never matched a real attribute (the actual one is `result`,
  singular), to `result`.

  Renamed four module-level helpers of `vimseo.analysis_nodes.result_visualization` that are
  only used within that module to be `_protected`: `is_scalar`, `value_to_dataframe`,
  `get_number`, `is_matplotlib_figure`.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  Restricted to `_protected` several members of the verification and surrogate analysis node
  families, and of `PostProcessor`, that had no usage outside the analysis node itself (verified
  against `vimseo-abaqus`, `vimseo-airframe`, `vimseo-composites`, `vimseo-dashboards`,
  and the VTT GUI adapter):

  - `BaseVerification`: `get_extended_output_names`, and the module functions
    `comparison_renaming`, `prepare_overall_dataset` of
    `vimseo.analysis_nodes.verification.base_verification`. The dead module function
    `convergence_renaming` was removed, as was the stale `metric_names` class
    annotation (the real storage is `self.options["metric_names"]`).
  - `SurrogateAnalysisNode`: `quality`, `compute_selection_qualities`.
  - `SensitivityAnalysisNode`: removed the dead `sensitivity_plot_factory` attribute and the
    dead `get_available_sensitivity_analyses` passthrough.
  - `PostProcessor.plot_output_data` (the `evaluate_modulus_10_50` and
    `evaluate_modulus_e005_e025` methods of the same class were also considered, but
    are genuinely used by `vimseo-abaqus` and stay public).
  - Fixed the stale `results` class annotations of `SensitivityAnalysisNode`, `SurrogateAnalysisNode`
    and `BaseVerification` (the real attribute is singular, `result`).

  Also aligned `PreRunPostModel.set_n_cpus`, already treated as dead by its own
  docstring, with the formal `DeprecationWarning` used by `BaseAnalysisNode.plot_results`,
  instead of only a log warning.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  Restricted to `_protected` several more members with no usage outside the analysis node
  itself (verified against `vimseo-abaqus`, `vimseo-airframe`, `vimseo-composites`,
  `vimseo-dashboards`, and the VTT GUI adapter):

  - `StatisticsAnalysisNode`: `build_distributions`, `get_criteria`, `get_fitting_matrix`,
    `get_available_distributions`, `get_available_criteria`, `get_significance_tests`,
    `compute_all_statistics` (these were thin static passthroughs to
    `ParametricStatistics`, or an internal helper, never called on a `StatisticsAnalysisNode`
    instance from outside the class -- `compute_ecdf`, directly used by the tests,
    stays public).
  - `BayesAnalysisNode`: `log_posterior`, `sampling`. Also removed the stale `data` class
    annotation, which never matched a real attribute (the real one is `_data`).
    `cropping`, `build_posterior_predictive`, `marginal_likelihood`, `lppd` and `post`
    were also considered, but are each directly exercised standalone by the test suite
    and/or the documentation gallery, so they stay public.
  - `CalibrationStep`: `get_metric_curve_names`, `get_metric_scalar_names` (thin
    wrappers of the module functions of the same name in `calibration_step_result.py`,
    which stay public).
  - `SpaceBuilder` (`vimseo.analysis_nodes.lib.space_builders`): removed the dead
    `get_builder_options`, and renamed `filter_options` (already marked for removal by
    a `# TODO` in its own file) to `_filter_options`. `get_available_distributions`,
    `grammar_names`, `build` and `SpaceAnalysisNode.get_available_space_builders` were also
    considered, but are genuinely used by the documentation gallery, the tests, and/or
    `vimseo-dashboards`/the VTT GUI adapter, so they stay public.
  - `ValidationPointResult.get_output_names` and `ValidationCaseResult.get_common_values`
    / `add_averaged_point`: each only called from another method of the same result
    class (`_create_figures` or `set_from_point_results`, both of which stay public).

  The `doe`, `design_value`, and `validation`/`validation_case` analysis node classes themselves
  were also audited, but had no candidate beyond the stale `results` class annotations
  already covered by the base `BaseAnalysisNode` fix.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  The `vims_git_version` metadata of a model stores the version of VIMSEO when it is a tagged release, and the git commit otherwise. When the commit cannot be determined (no git repository, no git), it stores the installed version instead of an empty string, and an information message is logged once per process instead of a warning at each execution.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  The factories of models, load cases and components explain why a class is not available: how it must be declared and named, e.g. `{Family}_{LoadCase}` for a component, the available classes of the same family, and the modules that could not be imported, whose classes are hidden. A component or a model whose constructor does not accept its arguments raises a `TypeError` naming the class and the arguments; `ComponentFactory.create` no longer returns `None` in that case.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  `BaseAnalysisNode.execute(inputs=...)`, without `settings`, keeps the settings set before, e.g. with `update_options` or `options[...]`, instead of resetting them to their default values; only the missing settings take their default values. Any other argument passed with `inputs`, e.g. a misspelled `settings`, raises a `ValueError` instead of being ignored, and inputs of a wrong type raise a `TypeError`.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  `IntegratedModel.set_n_cpus(n_cpus)` sets the number of CPUs of the job executor of the `run` component with `JobExecutor.update_options`, keeping its other options, instead of `model.run.job_executor.set_options(...)` with the settings class of the executor. It is no longer deprecated, and no longer a no-op on a `PreRunPostModel`. It raises a `ValueError` when the run component has no job executor. `IntegratedModel.n_cpus` is the number of CPUs of this job executor, else 1.

- The results are loaded by `vimseo.api.load_model_results(refs)` and
  `load_tool_results(refs)`, which take one reference or many (an identifier,
  `run:{run_id}` / `tool-run:{tool_run_id}`, a path, `runs:/{mlflow_run_id}`) and always
  return a collection, `ModelResults` or `ToolResults`. `load_simulation_results` is
  and `vimseo.api.load_tool_result` are removed, use `load_tool_results(ref)[0]`.
  `search_model_results` and
  `search_tool_runs` list the runs from their summaries, and accept a `query` written
  as for `pandas.DataFrame.query`, with `or`. `open_model_results` and
  `open_tool_results` open a whole archive as a collection, explored with `filter`,
  `ignoring`, `varying_inputs`, `families(along=...)`, `duplicates`, `to_dataframe`,
  `to_dataset` and `visualize`. The collection of the results of a single tool keeps
  only the inputs and outputs of this tool, and `to_dataframe` keeps the prefixes
  `inputs.` / `outputs.` of an input and an output with the same name, e.g. the
  setting and the key value `n_samples` of a DOE. The resolvers of
  `storage_management.tool_archive.uri` take their archive settings as keyword
  arguments only.
- `ModelResult` is structured: `scalars` and `vectors` are mappings which can be called
  to select variables by name, type and group (`scalars(group="inputs")`); `curves` and
  `plots` are lists which can also be indexed by name (`curves["dplt_vs_dplt_grid"]`);
  `run_id`, `study_name`, `model_name`, `load_case`, `status` and `tool_run_id` are
  properties; `from_dict()` and `to_dict()` convert from and to the raw data, and it is
  plotted without its model by `plot()`. Breaking: `from_data`, `get_curve` and
  `get_numeric_scalars` are removed, use `from_dict()`, `curves["{y}_vs_{x}"]` and
  `scalars(variable_names)`. A `Plot` may have a `name`.
- The default scatter matrix of a DOE leaves out the variables which do not vary.
- The parametric study of a DOE is drawn per family of samples differing by the
  abscissa only: when several inputs vary, the scalar outputs are drawn with a line
  per family (or in a figure per family, `family_layout="one_figure_per_family"`) and
  the curves in a figure per family, suffixed by the values of the other inputs, e.g.
  `[width=20.0]`. The samples belonging to no family, e.g. all the samples of a LHS,
  are left out with a warning, and `get_plot_choices()` proposes as abscissa only the
  inputs forming families. Without abscissa, the curves of the samples are labelled
  by their varying inputs.
- The examples of `02_integrated_models/plot_03_model_result_management.py` and
  `13_tool_result_management/` are replaced by the gallery `14_data_management`.
- The simulations and the tool runs are grouped by **study**, `study_name`, a setting
  of the models and of the tools (default `default_study`, `VIMSEO_STUDY_NAME`). A
  `DirectoryArchive` stores a simulation in `{root}/{study}/{model}/{load_case}/{run_id}/`
  and a tool run in `{root}/{study}/tools/{tool_name}/{tool_run_id}/`; an
  `MlflowArchive` stores both in the experiment `{study}`, told apart by the tag
  `vimseo.kind`. The searches by identifier look into every study. Breaking:
  `set_experiment()`, `experiment_name` and `VIMSEO_DATABASE__EXPERIMENT_NAME` are
  removed, use `set_study_name()` and `VIMSEO_STUDY_NAME`; the archives written with
  the former layout are no longer read by `get_archived_results()` and
  `search_tool_runs()` (they stay readable by path and by `run_id`).
- The identifiers `run_id` and `tool_run_id` are time ordered,
  `{YYYYMMDDTHHMMSS}_{8 hexadecimal characters}` (UTC), and a job directory is named
  by the `run_id` of its simulation instead of `1`, `2`... A simulation has a `status`
  metadata, `RUNNING`, `FINISHED` or `FAILED`: its inputs are archived with
  `RUNNING` when it starts, so that a crashed simulation stays visible. The figures
  saved by `plot_results()` in the job directory are no longer prefixed by the names
  of the model and of the load case, to keep the paths short on Windows.
  The outputs of a model hold the new metadata `run_id`, `tool_run_id`, `study_name`
  and `status`: a cache file written by a former version lacks them, and an execution
  served by it fails with `Missing required names`; delete such cache files (or give
  the model a new `cache_file_path`).
- Breaking: the command `dashboard_database_viewer` is removed, as the dashboards
  exploring results live in the package
  [vimseo-dashboards](https://forge-is.pf.irt-saintexupery.com/vims/vimseo-dashboards): use the page
  **Model Results** of its command `dashboard_results`. It lists every model result of
  the archive, whatever its study, model and load case, and refines them by study,
  model, load case, status and query; it no longer instantiates the models.
- `ModelResults.visualize()` warns about the figures it does not draw because some results
  do not have them.
- With an `MlflowArchive` in `Team` mode, `directory_archive_root` is ignored, with a
  warning; in `Local` mode, it is the directory of the database and wins over
  `local_uri`.
- The figures and the tables of a result are obtained with `result.plot()` and
  `result.to_dataframes()`. Breaking: `visualize()`, `tabulate()`,
  `get_visualization_settings()`, `get_visualization_choices()` and
  `BaseVisualizationSettings` are renamed, without alias, `plot()`,
  `to_dataframes()`, `get_plot_settings()`, `get_plot_choices()` and
  `BasePlotSettings`; `BaseTool.plot_results()` is removed, use
  `tool.result.plot()`. Every tool result whose plot settings select names gives
  them by `get_plot_choices()`. A result class declares its settings in
  `_PLOT_SETTINGS` (formerly `_VISUALIZATION_SETTINGS`). The parametric study of a DOE is
  drawn by `plot_family`, shared with the families of results.
- `MlflowArchive` no longer calls `mlflow.set_tracking_uri()` and
  `mlflow.set_experiment()`: it queries the database with its own MLflow client,
  so that several archives with different uris can coexist in the same process.
  A script which uses the MLflow API directly (`mlflow.search_runs()`,
  `mlflow.delete_run()`...) must now call
  `mlflow.set_tracking_uri(model.archive_manager.uri)` first, otherwise it
  queries the default `./mlruns` database without any error.
- `MlflowArchive` creates the MLflow run when the job starts instead of when its
  results are published. Runs which are still running or failed are not returned
  by `get_archived_results()`.
- Renamed the `archive_manager` configuration setting (environment variable
  `VIMSEO_ARCHIVE_MANAGER`) to `run_archive_manager`
  (`VIMSEO_RUN_ARCHIVE_MANAGER`), to distinguish it from the new
  `tool_archive_manager`. No alias: `VIMSEO_ARCHIVE_MANAGER` left in a `.env`
  file now makes `VimseoSettings()` fail at startup with a
  `pydantic.ValidationError` naming the offending key (an unknown key set as a
  plain environment variable is still ignored, but a `.env` file is validated
  strictly). Update any `.env` file accordingly. This does not affect the
  `archive_manager` argument of a model or a tool, nor the `model.archive_manager`
  property, which are unrelated to this configuration setting.
- `SensitivityTool.plot_results()` and `OATSensitivityTool.plot_results()` are
  removed, like `BaseTool.plot_results()`: the figures of a sensitivity analysis
  are drawn by `SensitivityResult.plot()`, and the tornado diagrams of a star OAT
  analysis by `OATSensitivityResult.plot()`, which also gives its plot choices,
  its tables of indices and its key values.
- The documentation is versioned: each release is published under its version
  (`https://vimseo.github.io/vimseo/0.1.7/`), the last one also under `latest`, and
  `main` under `develop`. The links of the README to the documentation point to
  `latest`; the deep links to the unversioned documentation are broken.
- `PostProcessor._run` is now generic: it handles the faulty-run logic from the
  `_is_run_faulty()` and `_can_postprocess()` hooks, and delegates the actual
  postprocessing to `_postprocess()`, which subclasses implement instead of `_run`.
- `PostProcessor.evaluate_modulus_10_50()` and `evaluate_modulus_e005_e025()` are
  removed, use their `solver_utilities` counterparts. The `Modulus1050` and
  `ModulusE005E025` direct measures use them too.

## Removed

- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  Breaking: the script `vimseo.problems.beam_explicit.reference_dataset_builder` is removed, with the files `explicit_beam_cantilever.csv` and `explicit_beam_threepoints.csv` it generated. It could no longer be imported nor run, and nothing used it. The models `AnalyticBendingTestCantilever` and `AnalyticBendingTestThreePoints` of `vimseo.problems.beam_explicit.analytical_laws` are kept.

## Fixed

- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->


  Executing a job no longer changes the user job options of its executor: `JobExecutor.options["executable"]` stays the value given by the user, instead of being replaced by the default executable of the executor.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->


  Stopping an Abaqus job run by `InteractiveAbaqus`, e.g. on a timeout or a keyboard interrupt, no longer fails with an `AttributeError`: the job is terminated with the executable of its job options, else `abq2022`.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  The `FromCenterAndCov` space builder keeps a bound equal to `0.0` given in
  `lower_bounds` or `upper_bounds`; it used to drop it, so the distribution was not
  truncated to it (#167).
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  The cache of the discipline wrapped by a `BaseDisciplineModel` (GEMSEO sets a
  `SimpleCache` by default) is now disabled, the model managing the cache. With the
  model cache disabled, it still answered: the discipline was not executed but the
  model archived a new simulation.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  The convergence plot of a `SolutionVerificationCase` normalizes the reference and extrapolated lines when the trajectories are normalized by the first mesh (`normalize_index_output=0`): only the trajectories were normalized.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  The families of results along a string input, e.g. the name of a solver, are plotted, with the values of the input as categories; the Model Results page shows the varying inputs of different types.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  `BaseMetadata` keeps the `generic` values it is given: a `MaterialRelation` reloaded from JSON keeps its original `datetime` and `version` instead of getting the current ones.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  `MlflowArchive` builds a valid file uri for a local database on Linux: the uri had four slashes, which MLflow resolved to the root of the file system, raising a `PermissionError`.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  `MockExternalSoftware` is available again in an environment without pytest (e.g. the documentation build): `vimseo.utilities.test_utils` no longer imports pytest at module level.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  `SpaceAnalysisNode.update()` can be called directly, as in the examples of `SpaceAnalysisNode`, instead of raising `KeyError: 'statistics'`: its argument `statistics` is now explicit and defaults to `None`. The examples of `SpaceAnalysisNode` are fixed: the center expression uses the parameters `mini` and `maxi`, and the model-based examples use an existing input of `BendingTestAnalytical`.
- <!--
   Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

   This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
   International License. To view a copy of this license, visit
   http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
   Commons, PO Box 1866, Mountain View, CA 94042, USA.
  -->

  `assert_results_equal` no longer accepts two different values of the same type: strings, integers, booleans and tuples are now compared by value, whereas only their types were compared. Only the objects that cannot be compared, or that are compared by identity, are still checked by type.

- The scatter matrix of a code verification, against data or against a model,
  showed the inputs only: it now shows the scalar errors versus the inputs, also when
  a single input varies. Breaking: its figure `input_scatter_matrix_{metric}` is
  renamed `errors_vs_inputs_{metric}`.
- A solution verification executed from data, without model, was not archived.
- `DeterministicValidationCase` executed the model directly instead of its
  `CustomDOETool` subtool, whose result was therefore empty. The subtool now
  simulates the samples, once per cache file, and holds all of them.
- A `DataFrame` with a `RangeIndex` (a DOE dataset for instance) was read back from
  an HDF5 result with an `Index` of integers, which is a different type.
- The `directory_archive_job` metadata was empty in the outputs and in the cache of
  a model archived with `MlflowArchive`, and an invalid path on Windows.
- A persistency policy deleting the job with `MlflowArchive` deleted the previous
  run instead of the current one.
- A model whose job raised left its `MlflowArchive` run in the running state; it is
  now marked as failed.
- Two `MlflowArchive` with different uris in the same process disturbed each other.

# Version 0.1.7 (10/12/2026)

## Added

- Tools accept the data users already have: a mapping of variable names to values,
  a nested `{"inputs": ..., "outputs": ...}` mapping, a mono-index `DataFrame`, the
  legacy `name{group}[component]` `DataFrame` or a `Dataset`
  (`vimseo.utilities.datasets.to_dataset`, `resolve_io_groups`, `DatasetInput`).
  Input and output groups are resolved from explicit names or the model grammars.
  `StochasticValidationPointSettings.input_names` (#91).
- Models and load cases declare their figures with `PLOTS`: a tuple of variable names
  (abscissa then ordinates) or a `Plot` with several styled lines, a secondary
  ordinate axis, horizontal reference lines and an `x_label`. A load case `PLOTS`
  entry overrides the model one with the same abscissa and first ordinate, or adds
  a figure. Figures are rendered with Plotly. `ModelResult.plots` groups the curves
  per figure (`CurveSet`) (#107).
- `TanOpenHole`, an open-hole tension model (Tan), with utilities to extract lines
  from a field (#18).
- Optional extras `dashboard`, `mlflow`, `mesh`, `jax` and `all`: the mandatory
  dependencies only build, execute and serialize a model, so VIMSEO installs on a
  machine without graphical stack (HPC) (#18).
- `ReaderFileTecplot`, a reader of Tecplot ASCII files, with aliases of the
  coordinate variable names, and `FieldResult` (#64, #103).
- A model can be built with an alternative compatible material; material registry;
  `Ta6v_annealed` material.
- How-to page on configuring VIMSEO with `VIMSEO_*` environment variables or a
  `.env` file.

## Changed

- VIMSEO depends on the official `gemseo >= 6.3.3` and `gemseo-calibration >= 4.0.1`
  instead of the private forks `gemseo-vimseo` and `gemseo_calibration-vimseo`.
  Calibration follows the upstream renames: measures become metrics
  (`IntegratedMeasure` → `BaseIntegratedMetric`, `MeanMeasure` → `BaseMeanMetric`),
  settings `output`/`measure`/`mesh` → `output_name`/`metric_name`/`mesh_name`.
  The SBPISE curve-scaling settings move to `CalibrationMetricSettings`. The
  `ScatterMatrix` argument `coloring_variable` becomes `classifier` (#105).
- **Breaking:** the `CURVES` class attribute of the models is replaced by `PLOTS`; a
  model still declaring `CURVES` is rejected at import time. The per-load-case JSON
  file of `plot_parameters` is replaced by `LoadCase.PLOTS`; a stray JSON file next to
  a load case raises a `ValueError` (#107).
- **Breaking:** `plot_curves` is renamed `superpose_curves` (#107).
- The plots are no longer part of the load case and model descriptions; results
  saved with the former `plots` field still load (#107).
- Renamed the `TanOpenHole` model input `grid_size` to `grid_resolution` (number of
  grid points per direction), bounded to 5..1000 (#104).
- Mock models: `MockCurves` outputs `y_axis`/`y` → `x_history`/`y_history`;
  `MockMultiCurves` `critical_energy` → `critical_crack_position` (#107).
- The components are reorganized under `vimseo.core.components` (#58).
- The Streamlit dashboards move to `vimseo.dashboards`; the console scripts are
  updated (#56, #67).
- `api.create_model` merges `model_options` with keyword options (keyword wins)
  instead of rejecting the combination.

## Removed

- `vimseo.core.model_run_executor` and its unused entry point.
- The unfinished `MockModelLongRun` mock (#105).

## Fixed

- A model input silently rejected by the grammar and reverted to its default now
  raises a `ValueError` (#104).
- The `TanOpenHole` grid resolution was not applied (#104).
- The truncation bounds of the material properties are kept in the parameter space
  and its JSON serialization.
- The internal coupling variables of a `PreRunPostModel` are no longer archived, so
  `create_cache_from_archive` replays archived runs (#105).
- `JobExecutor` splits commands with `shlex`, keeping quoted arguments (#105).
- The external software subprocess is killed in every case (#52).
- `ReaderFileTecplot` reads every zone, not only the first one (#103).
- Conversion of a `DataFrame` to a `Dataset` in the database viewer (#67).
- Serialization roundtrip of pandas masked dtypes; Python 3.10 compatibility
  (`operator.call`); intermittent pydantic "not fully defined" errors (#105).
- Documentation: broken links, image paths, popups and crash of the doc build
  (#54, #62, #87).

# Version 0.1.6 (05/12/2026)

## Added

- Export to disk of analysis results (DOE, Sensitivity etc...) in hd5 format.

## Changed

- None

## Fixed

- None
