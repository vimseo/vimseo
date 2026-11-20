<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

<div align="center">
<a href="https://github.com/vimseo/vimseo/">
<img width="1800" alt="" src="/docs/images/vimseo_illustration.jpg" />
</a>

<div align="center">
<h3>
    <a href="https://vimseo.github.io/vimseo/">documentation</a> |
    <a href="https://vimseo.github.io/vimseo/latest/generated/runnable_examples/02_integrated_models">examples</a>
</h3>
</div>
</div>

<div align="center">
    <strong>VIMSEO is a framework for the demonstration of simulation credibility, enabling Qualification/Certification by Analysis supported by tests</strong><br>
    Integrate your models and build analysis workflows to assess credibility of simulations to support critical decision-making.
</div>

[![PyPI - License](https://img.shields.io/pypi/l/vimseo)](https://www.gnu.org/licenses/lgpl-3.0.en.html)
[![PyPI - Python Version](https://img.shields.io/pypi/pyversions/vimseo)](https://pypi.org/project/vimseo/)
[![PyPI](https://img.shields.io/pypi/v/vimseo)](https://pypi.org/project/vimseo/)
[![codecov](https://codecov.io/gh/vimseo/vimseo/branch/main/graph/badge.svg)](https://codecov.io/gh/vimseo/vimseo)

## Why VIMSEO?

Making decisions based on simulations is a key enabler for reducing product development lead-time and costs. However,
_Simulation-driven product development_ or [_Qualification/Certification by analysis_](https://ntrs.nasa.gov/api/citations/20210015404/downloads/NASA-CR-20210015404%20updated.pdf)
approaches require credible simulations, particularly in the context of critical applications.

Notably, the [ASME V&V 10-2019](https://www.asme.org/codes-standards/find-codes-standards/standard-for-verification-and-validation-in-computational-solid-mechanics)
guideline describes a framework for Verification, Validation and Uncertainty Quantification (VV&UQ)  that should be
considered for rigorous credibility assessment.

While these guidelines provide a foundation for the assessment of simulations credibility, their practical application
still requires significant effort and knowledge from engineers and experts, including the definition and implementation
of suitable organisation, methodologies, and infrastructure. Experts from industry or academia, engineers and also
decision makers should share knowledge, capabilities, information and evidences to build simulations credibility. They
need an operational and extensible VV&UQ framework.

This is where **VIMSEO** comes into play.

## Installation

Install the latest version with `pip install vimseo`.

See [pip](https://pip.pypa.io/en/stable/getting-started/) for more information.

This installs the mandatory dependencies only: everything needed to build a model,
execute it and store its results. **VIMSEO** therefore installs on a machine with no
graphical stack, typically an HPC compute node.

The rest is shipped by optional dependencies, the *extras*:

| Extra | Install with | Brings | Needed for |
| --- | --- | --- | --- |
| `dashboard` | `pip install "vimseo[dashboard]"` | `streamlit` | The dashboards `dashboard_results` and `dashboard_workflow` |
| `mlflow` | `pip install "vimseo[mlflow]"` | `mlflow` | The `MlflowArchive` storage backend. Without it, `DirectoryArchive` -- the default -- remains available |
| `mesh` | `pip install "vimseo[mesh]"` | `pyvista` | VTK field post-processing (`extract_line`, `vtu_to_png`) and **executing the `TanOpenHole` model**. Pulls `vtk` (~330 MB) and needs system OpenGL libraries |
| `jax` | `pip install "vimseo[jax]"` | `jax` | Necessary to obtain the jacobian of the `TanOpenHole` model |

Install them all at once with `pip install "vimseo[all]"`.

Asking for a feature whose extra is missing raises an error naming the extra to install.

### Dashboards

The `dashboard` extra provides the command `dashboard_results`, whose pages are:

- **Analysis Node Results**: the values and the figures of an analysis node result,
  loaded from a file, an archive of analysis node runs or a URI;
- **Parameter Space**: the edition of a parameter space;
- **Model Results**: the model results of an archive, refined by study, model,
  load case, status or query.

The results are reloaded with their models. A model defined in a directory which is
not an installed plugin is found by passing this directory, e.g.
`dashboard_results --plugin-path path/to/models`; the other arguments are options of
`streamlit run`, e.g. `--server.port 8502`.

Install the `mlflow` extra too to explore an MLflow archive:
`pip install "vimseo[dashboard,mlflow]"`.

### Plugins

The plugins of **VIMSEO** are:

| Plugin | Description |
|---|---|
| vimseo-abaqus | A wrapper for the models based on the *Abaqus* FEA software, on which the other *Abaqus* plugins build. |
| vimseo-composites | Advanced failure models of composite coupons. |
| vimseo-airframe | *Abaqus* models of debonding (DCB and ENF tests). |
| vimseo-lattice | Advanced failure models of lattice coupons and structures. |
| vimseo-ductile | Advanced failure models to study the ductility of light alloys. |
| vimseo-advanced-methods | Advanced VV&UQ methods, e.g. metrics accounting for the finite number of tests. |

`pip install vimseo` installs the latest release of **VIMSEO**. Its plugins are not
necessarily released for it.

The plugins are hosted on a private forge. To get access, ask
sebastien.bocquet@irt-saintexupery.com or ludovic.barriere@irt-saintexupery.com.

To benefit from the latest developments, install **VIMSEO** from its branch `main`
and the plugins from their branch `develop`:

```
pip install "vimseo @ git+https://github.com/vimseo/vimseo.git@main"
```

### Tested dependency versions

`pip install vimseo` takes the latest versions of the dependencies allowed by
**VIMSEO**, which may be more recent than the ones it was tested with. Each
[GitHub release](https://github.com/vimseo/vimseo/releases) publishes a
`constraints.txt` with the dependency versions its tests pass with, for every OS and
every supported Python. Use it to get a reproducible environment:

```
pip install "vimseo[mesh]==X.Y.Z" -c https://github.com/vimseo/vimseo/releases/download/X.Y.Z/constraints.txt
```

The constraints apply to any choice of extras, and also work through a package mirror
(Artifactory, Nexus, ...).

### Offline installation

To install **VIMSEO** on a machine without internet access, build an installation
bundle on a machine with internet access and **the same OS, processor architecture and
Python version (major.minor)**, from a clone of this repository at the release tag:

```
python tools/offline_bundle/build_offline_bundle.py --extras mesh \
    --constraints https://github.com/vimseo/vimseo/releases/download/X.Y.Z/constraints.txt \
    git+https://forge-is.pf.irt-saintexupery.com/vims/vimseo-dashboards.git@<tag>
```

Run it with the Python of the target version; it only needs pip. It builds the wheels of
**VIMSEO**, of the plugins given as arguments and of all their dependencies, checks
that they install offline in a new virtual environment, and zips them in
`dist/vimseo-X.Y.Z-offline-<platform>-py<version>.zip`. Copy the zip to the target
machine, extract it and, in the extracted folder:

```
python -m venv env
env\Scripts\activate          (Windows; on Linux: source env/bin/activate)
python install.py
```

`install.py` refuses a Python version or a platform other than the ones of the bundle,
then installs it with pip without accessing any package index. Count a few hundred MB
for the mandatory dependencies, and about 1 GB with every extra.

---
**NOTE**

You can use [uv](https://docs.astral.sh/uv/) for installation. ``uv`` is an extremely fast
Python project manager. To install, use:
```
uv pip install vimseo
```

Pay attention that running the above command will install **VIMSEO** globally on your system.

To isolate **VIMSEO** in an environment using ``uv``, first create a Python environment:
```
uv venv env
```

and activate it:
```
source env/bin/activate
```
(The above command is valid under Linux. For other operating systems,
refer to the command ``uv`` prints when creating the environment).

Then install:
```
uv pip install vimseo
```

---

## What is VIMSEO?

> A **Virtual Testing Framework** to provide the foundational architecture and toolbox needed to integrate modelling
> and simulation capabilities, set up traceable analysis workflows and provide tailored visualisation to support
> decision-making.

**VIMSEO** is a software library that supports the implementation of a Verification, Validation and Uncertainty
Quantification (VV&UQ) process for the credibility assessment of Modelling and Simulation (M&S) capabilities.
By providing a framework for the integration of M&S capabilities, a toolbox for performing VV&UQ analyses, a workflow
engine to define and execute custom analysis processes, as well as a database to share and visualise results with
stakeholders, **VIMSEO** is the perfect companion to set up simulation-driven decision-making.

**VIMSEO** provides the following building blocks:

- A wrapper for model integration. It is based on the Multi Disciplinary Optimisation (MDO) library
[GEMSEO](https://gemseo.readthedocs.io/en/stable/index.html). Since **VIMSEO** models derive
from GEMSEO Disciplines, they can be readily use in MDO scenarios.
**VIMSEO** model wrapper is particularly relevant for models based on Finite-Element Analysis (FEA)
and in general any model using mesh discretisation.

- A wrapper for analysis methods: standard analysis methods are already integrated
to run VV&UQ workflows (see figure below), namely _code and solution verification_, _uncertainty quantification_,
_sensitivity analysis_, _surrogate modelling_ or _stochastic validation_. Other analysis nodes allows to exploit validated simulations to support design offices
(e.g. generate virtual allowables).

![VV&UQ process](/docs/images/vvuq_process.png "ASME VVUQ 10-2019")

- Heavy models can be run on High Performance Computing (HPC) clusters, by selecting a specific model executor
instead of the default interactive executor.

- Model and analysis settings can be arbitrarily complex thanks
to [Pydantic](https://docs.pydantic.dev/latest/), which allows an Object-Oriented settings definition,
and also ensures verification of the passed settings.

- Model and analysis wrappers integrate traceability and storage capabilities (database), based on
[MLflow tracking](https://mlflow.org/docs/latest/ml/tracking/).

Using this framework ensures a consistent way of building and capitalising M&S and analysis
methodologies. It avoids (re)developing generic capabilities, in particular traceability and storage of
simulation and analysis data which directly contributes to increasing the credibility of simulations.

**VIMSEO** helps the model developers and analysis experts integrate VV&UQ-ready capabilities, enabling them to set up and
run tailored VV&UQ processes to assess their credibility.

## Use Cases

- I want to capitalise modelling capabilities (analytical, FEM, CFD, ...)
- I want to execute a model remotely, possibly on HPC
- I want to assess the credibility of a model through the framework of VV&UQ
- I want to identify model parameters based on a set of reference data, through a calibration sequence
- I want to propagate input uncertainties to model outputs
- I want to assess time/space discretisation error of a model
- I want to perform stochastic validation of a model (i.e. using stochastic error metrics)
based on a set of reference data capturing input uncertainties
- I want to transfer modelling and analysis capabilities from experts to engineers
- I want to build a database of model results and analysis results, for a-posteriori analysis of
  model accuracy and adequacy for a given application

## ⚡ Quick Start

### Model exploration

**VIMSEO** integrates (among others) a model that represents a straight beam subjected
to different bending load cases and boundary conditions. It is based on Bernoulli hypothesis
and a linear isotropic material.

In this first quick start, the user entry point is scripting mode in Python.
The model is first created.
The ``MLflowArchive`` manager is chosen such that the results are store
in a local MLflow database.

Then, the material associated with the model, characterised
by a stochastic Young modulus and Poisson's ratio,
is sampled on 20 points with a Latin Hypercube.

```
from __future__ import annotations

from vimseo.api import create_model
from vimseo.core.model_settings import IntegratedModelSettings
from vimseo.analysis_nodes.doe.doe import DOEInputs
from vimseo.analysis_nodes.doe.doe import DOESettings
from vimseo.analysis_nodes.doe.doe import DOEAnalysisNode

model_name = "BendingTestAnalytical"
load_case = "Cantilever"
model = create_model(
    model_name,
    load_case,
    model_options=IntegratedModelSettings(
        directory_archive_root=f"mlflow_archive/visualize_model_result",
        directory_scratch_root=f"scratch/visualize_model_result",
        archive_manager="MlflowArchive",
    ),
)

analysis_node = DOEAnalysisNode()
analysis_node.execute(
    inputs=DOEInputs(
        model=model, parameter_space=model.material.to_parameter_space()
    ),
    settings=DOESettings(n_samples=20),
)
analysis_node.execute()
analysis_node.save_results()
# The numerical values of the result, as tables:
analysis_node.result.to_dataframes()
```

The database GUI is then opened to explore the results:

```
mlflow ui  --backend-store-uri file:\\\\\\C:\\Users\\john.doe\\sandbox\\mlflow_archive\\visualize_model_result
```

![Database of this numerical experiment](/docs/images/mlflow_ui_quickstart.png)

All simulation runs have been stored. The GUI allows to query some runs
based on a SQL-like syntax
(see [MLflow Tracking](https://mlflow.org/docs/latest/ml/tracking/)
for more information).

![Result exploration with contour plot](/docs/images/mlflow_ui_comparison_quickstart.png)

The GUI also proposes basic exploration visualisations.
In this contour plot, in the central region, we see vertical isolines,
indicating that the beam's reaction force only depends on the Young modulus.
It is effectively the case since in this simple analytical model,
Poisson's ratio is not taken int account.
The complex isolines on the right and left borders are artefacts
due to a lack of sampling.

### Sensitivity analysis

In this second quick start, the user's entry points is a dashboard.
The ``dashboard_workflow`` allows to define a workflow of model analysis:

```
dashboard_workflow
```

Here a sensitivity analysis on the above linear beam model is defined,
exploring a parameter space defined by the geometry of the beam:

![Workflow setup](/docs/images/workflow_gui.png){ width="500" }

The workflow can be downloaded as a ``JSON`` file.
It means that a workflow can be fully serialised in a human-readable format.

Then, the workflow can be executed through the ``workflow_executor`` command,
to which the path to the workflow ``JSON`` file is passed:

```
workflow_executor.exe C:\\Users\\john.doe\\Downloads\\john.doe_2025-10-03_T10-01-04_Workflow.json
Workflow results: {'model1': BendingTestAnalytical
   Inputs: height, imposed_displacement, length, nu_p, relative_support_location, width, young_modulus
   Outputs: cpu_time, date, description, directory_archive_job, directory_archive_root, directory_scratch_job, directory_scratch_root, deflection_profile, deflection_at_load_point, position_profile_for_deflection, error_code, job_name, load_case, location_max_deflection, machine, maximum_deflection, model, moment_profile, position_profile_for_moment, n_cpus, persistent_result_files, reaction_forces, user, vims_git_version, 'space1': Parameter space:
+--------+-------------+-------------------+-------------+-------+--------------------------------------------------+--------------------+
| Name   | Lower bound |       Value       | Upper bound | Type  |               Initial distribution               | Transformation(x)= |
+--------+-------------+-------------------+-------------+-------+--------------------------------------------------+--------------------+
| length |     570     | 604.0714700028468 |     630     | float | Triangular(lower=570.0, mode=600.0, upper=630.0) |      Trunc(x)      |
| width  |     28.5    | 30.78498297907959 |     31.5    | float |  Triangular(lower=28.5, mode=30.0, upper=31.5)   |      Trunc(x)      |
| height |      38     | 41.63483214184417 |      42     | float |  Triangular(lower=38.0, mode=40.0, upper=42.0)   |      Trunc(x)      |
+--------+-------------+-------------------+-------------+-------+--------------------------------------------------+--------------------+,
'indices1': MorrisAnalysis.SensitivityIndices(mu={'reaction_forces': [{'length': array([220.64039355]), 'width': array([-112.47100512]), 'height': array([-424.28003754])}]}, mu_star={'reaction_forces': [{'length': array([643.73448155]), 'width': array([112.47100512]), 'height': array([424.28003754])}]}, sigma={'reaction_forces': [{'length': array([678.48213518]), 'width': array([23.12801862]), 'height': array([132.24363825])}]}, relative_sigma={'reaction_forces': [{'length': array([1.05397824]), 'width': array([0.20563539]), 'height': array([0.31168951])}]}, min={'reaction_forces': [{'length': array([335.89282962]), 'width': array([92.30668277]), 'height': array([287.39919242])}]}, max={'reaction_forces': [{'length': array([1040.80989219]), 'width': array([148.73381196]), 'height': array([631.69372198])}]})}
```

The result of the analysis defined in each workflow step is stored on disk,
in a directory having the name of the analysis.


## Key Features

- **Model wrapping**: with specific approach for mesh-based models: a flexible pre-run-post approach
allows to reuse pre or post-processings, that are defined separately of the model run on the built mesh.
In addition to reducing the code-base for model integration,
reusing pre and post-processing for several models ensures that the same meshing approach and boundary condition modelling
is used, which is a key aspect when validating several models using the same model form declined for different
geometries and boundary conditions.
- **Storage**: of model results and analysis results
- **Scalability for heavy numerical models**: with custom HPC executors for each HPC platform and solver.
- **Building block analysis nodes for UQ&M and VV&UQ workflows**:
- **Identification of model parameters through user-defined calibration sequence:** with uncertainty
information on the calibrated quantities and versatile calibration metrics taking scalar, vector or curve outputs.
- **Easy creation of standard VV&UQ workflows**:
- **Handling of scalar and vector quantities**: probability distributions on vector quantities
  can be finely defined, with dedicated marginals by component and copula.
  It allows to define vector parameter space with a fine control of their parametric distribution.
- **Dashboards:** to define workflows and visualise results in the database.

## Using **VIMSEO**

- **[References](https://vimseo.github.io/vimseo/latest/generated/runnable_examples/01_models/)
and [API](https://vimseo.github.io/vimseo/latest/reference/vimseo/)**: get the description and definition of concepts and API.
- **[How-to](https://vimseo.github.io/vimseo/latest/generated/runnable_examples/02_integrated_models/)**: solve practical problems by exploring runnable examples and how-to.

## Learning **VIMSEO**

- **[Tutorials](https://vimseo.github.io/vimseo/latest/tutorials/vvuq_study/introduction/)
and [Explanations](https://vimseo.github.io/vimseo/latest/explanations/asme2025/abstract/)**:
learn through discussions and tutorials about key topics.

## Roadmap

1. Material Modelling

    Integration of simulation models dedicated to composite materials, including damage modelling, failure initiation and structural geometries.

2. Sensitivity Analysis Methods

    Development and integration of sensitivity analysis methods, including new approaches and associated quality indicators.

3. Calibration & Uncertainty Quantification

    Development and integration of robust calibration methods accounting for uncertainty and variability, up to inverse and Bayesian approaches.

4. Validation & Model Error Correction

    Formalisation of the validity domain and development of output space analysis methods to characterise model properties.

5. Surrogates & Active Learning

    Development and integration of modern surrogate methods, including active learning and physics-informed approaches.

6. Multiscale Methods

    Evaluation and integration of multiscale methods, including scale-bridging approaches to propagate coupon-level allowables up to large-scale structural reserve factor predictions.

7. Data Management, Metrics & Traceability

    Test data management, development of comparison metrics between curves and fields, and computation-to-test traceability.

8. Post-processing

    Generic and flexible post-processing tooling for exploitation of simulation results.

9. Infrastructure, UI & Technical Integrations

    Software infrastructure evolution, user interface improvements and integrations with third-party tools.

10. Outreach & Open Source

     Communication, openness and community-building actions around VIMSEO.

11. Maintenance & User Support

     Recurring maintenance, support and knowledge transfer activities towards users.


## License

This software was developed by IRT Saint EXUPERY within the framework of the TRUST research project and the VITAL resarch project.
VIMSEO is licensed by IRT SAINT EXUPERY under the GNU LESSER GENERAL PUBLIC LICENSE, version 3.0. A copy of this license is provided in the LICENSE file.


## Contribution

We welcome contributions! Please refer to the contribution guidelines.

Please use the [github issue tracker](https://github.com/vimseo/vimseo/issues/)
to submit bugs or questions.

## Contributing

Refer to our contribution guide here: [Contributing](https://vimseo.github.io/vimseo/latest/contributing/)

## Contributors

- VIMSEO developers
