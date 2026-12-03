<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

# Command line interface

The following commands can be run in a terminal:

| command line | what it does|
| --- | --- |
| ``dashboard_results``    | Opens a dashboard to explore the results of the models and analysis nodes, and to edit a parameter space |
| ``dashboard_workflow``    | Opens a dashboard to prepare a workflow |
| ``workflow_executor``    |  Runs a workflow (exported as a ``JSON`` file) |
| ``dashboard_mlflow``    | Opens the ``MLflow`` interface to explore the stored experiments |
| ``vimseo_wrap``    | Writes the JSON input grammar of a model declared in a YAML file from its GEMSEO discipline (``write-grammar``), and checks the declaration (``check``) |
| ``visualize_analysis_node_result``    | Writes the figures, the tables and the metadata of analysis node results in a directory, from their URIs (result file, analysis node run directory, ``analysis-node-run:{analysis_node_run_id}`` or ``runs:/{mlflow_run_id}``) |

The dashboards require the ``dashboard`` extra (``pip install "vimseo[dashboard]"``).
``dashboard_results`` explores any analysis node result loaded from a file, an archive
or a URI (with a specific view for a validation case), edits a parameter space, and
explores the model results of an archive (``DirectoryArchive`` or ``MlflowArchive``):
every result is listed, then refined by study, model, load case, status or query.
