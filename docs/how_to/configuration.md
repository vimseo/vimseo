<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

## How to configure VIMSEO with a `.env` file

**VIMSEO**'s global configuration can be overridden with environment variables, or
with a `.env` file placed in the directory from which **VIMSEO** is run. Every
setting is exposed as an environment variable prefixed with `VIMSEO_`; nested
settings are reached with a double underscore (`__`) as separator. Process
environment variables take precedence over the `.env` file.

Here is a full example, covering every available setting:

```dotenv
--8<-- "docs/user_guide/vimseo.env"
```

**Parameters:**

| Environment variable | Description | Default |
|---|---|---|
| `VIMSEO_LOGGING` | Logging verbosity (e.g. `"info"`, `"debug"`) | `"info"` |
| `VIMSEO_SOLVERS__<name>__JOB_EXECUTOR` | The job executor used by the solver `<name>` (must be a registered job executor class, e.g. `"InteractiveAbaqus"`) | `None` |
| `VIMSEO_SOLVERS__<name>__VERSION` | The version of the solver `<name>`, which is an input of the models using it, see [Version of a solver](#version-of-a-solver) | `""` |
| `VIMSEO_SOLVERS__<name>__COMMAND_RUN` | The command used by the solver `<name>` to run a job | `""` |
| `VIMSEO_SOLVERS__<name>__COMMAND_PRE` | The command used by the solver `<name>` for its pre-processing step | `""` |
| `VIMSEO_SOLVERS__<name>__COMMAND_POST` | The command used by the solver `<name>` for its post-processing step | `""` |
| `VIMSEO_ROOT_DIRECTORY` | The root directory where analysis node results are written | `""` |
| `VIMSEO_WORKING_DIRECTORY` | The working directory where analysis node results are written. If empty, results are exported to unique directories created under the root directory; if set, results are exported under this path | `""` |
| `VIMSEO_RUN_ARCHIVE_MANAGER` | The archive manager backend of the simulations (e.g. `"DirectoryArchive"`, `"MlflowArchive"`) | `"DirectoryArchive"` |
| `VIMSEO_MODELS_PATH` | The directories of the YAML files declaring models that wrap a GEMSEO discipline, separated by `;` on Windows and `:` otherwise | `""` |
| `VIMSEO_DATABASE__MODE` | The database mode, `"Local"` or `"Team"` | `"Local"` |
| `VIMSEO_DATABASE__LOCAL_URI` | The URI of the local MLflow tracking server | `""` |
| `VIMSEO_DATABASE__TEAM_URI` | The URI of the team's shared MLflow tracking server | `"https://mlflow.irt-aese.local/"` |
| `VIMSEO_DATABASE__USERNAME` | The username used to authenticate against the MLflow tracking server | `""` |
| `VIMSEO_DATABASE__PASSWORD` | The password used to authenticate against the MLflow tracking server | `""` |
| `VIMSEO_STUDY_NAME` | The study in which the simulations and the analysis node runs are archived | `"default_study"` |
| `VIMSEO_DATABASE__USE_INSECURE_TLS` | Whether to skip TLS certificate verification | `False` |
| `VIMSEO_DATABASE__SSL_CERTIFICATE_FILE` | Path to a custom SSL certificate file | `""` |

> **Note:** `solvers` is a mapping from solver name to its configuration, so
> `<name>` above can be any key you choose (e.g. `dummy`, `abaqus`). The default
> configuration already defines a `dummy` and an `abaqus` solver; setting
> `VIMSEO_SOLVERS__<name>__...` for a new name adds a new solver entry.

## Version of a solver

Write the version of a solver once, in its field `version`, and use it in the commands as
`{{solver_version}}`:

```dotenv
VIMSEO_SOLVERS__abaqus__JOB_EXECUTOR="InteractiveAbaqus"
VIMSEO_SOLVERS__abaqus__VERSION="2023-FD06"
VIMSEO_SOLVERS__abaqus__COMMAND_PRE="abaqus --version={{solver_version}} cae noGUI={{abaqus_script}}"
VIMSEO_SOLVERS__abaqus__COMMAND_RUN="abaqus --version={{solver_version}} job={{job_name}} cpus={{n_cpus}} inter"
```

Write all the fields of the solver: once one of them is set, the default values of the
others are not used.

The version is then the input `solver_version` of the models which declare this solver, see
[Solver of a model](model_integration.md#solver-of-a-model). So changing it runs the
simulations again, instead of returning the ones of the former version, and the archived
simulations can be compared by version.

The field `version` is optional. Without it, the models do not have this input and a change
of version is not detected. VIMSEO does not check that the commands run the version written
in this field: use `{{solver_version}}` in the commands to be sure of it.

The version is read when a model is created: after changing it, create the model again.
