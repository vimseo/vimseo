<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

# Integration of models

Integrate the models of interest is the first mandatory step before using the
VV&UQ methods of **VIMSEO**.
As a result, **VIMSEO** should make model integration as easy as possible,
and provide a range of examples to illustrate different ways of integrating models.

**VIMSEO** follows a component-based approach for model integration.
A model contains a list of executable components, which are run sequentially.
To learn more about the advantages of this approach, you can refer to
[model integration explanation](../explanations/model_integration/model_integration.md#a-component-based-model-integration)

## Integration of a **GEMSEO** discipline

A **GEMSEO** discipline can be easily turned into a **VIMSEO** model,
by deriving a class from `BaseDisciplineModel` and setting the `_DISCIPLINE`
class attribute:

```python
--8<-- "src/vimseo/problems/mock/mock_convergence/mock_convergence.py"
```

The cache of the discipline is disabled: the model manages the cache.

A material is declared with the `MATERIAL_FILE` class attribute, or passed to the
constructor (`material=...`, also through `create_model`). Its property values become the
default values of the discipline inputs of the same names; each property must be an
input of the discipline. See the example
[Wrap a GEMSEO discipline with a material](../generated/runnable_examples/02_integrated_models/plot_05_discipline_with_material.md).

The inputs can be bounded by a JSON grammar file, declared with the
`_INPUT_GRAMMAR_FILE` class attribute. This file replaces the input grammar of the
discipline: the component wrapping the discipline gets its JSON grammar, e.g. with the
`minimum` and `maximum` of the `items` of an input. The model input bounds are read
from this grammar, and an input out of these bounds makes the simulation fail. The
discipline still validates its inputs with its own grammar, so the file declares all
the inputs of the discipline and can only restrict them: a variable unknown to the
discipline, a missing input, a different type or a looser bound raises an error.

If you have a model implemented in a Python script, you may integrate the process to **VIMSEO** by:

- wrapping this model in a **GEMSEO** discipline
- using the above procedure to convert it as a **VIMSEO** model

## Declarative integration of a **GEMSEO** discipline

A **GEMSEO** discipline can also be turned into a **VIMSEO** model without writing
Python, by declaring the model in a YAML file:

```yaml
name: TensileCoupon                       # the name of the model
discipline: tensile_coupon:TensileCoupon  # the discipline class, as module:Class
discipline_path: .                        # the directory of the module, if not installed
discipline_options: {n_points: 100}       # the arguments of the discipline constructor
constructor_input_names: [n_points]       # the ones which change the results
load_case: Dummy                          # the load case, Dummy by default
version: "1.0"                            # the version of the model, between quotes
solver: abaqus                            # the solver run by the discipline, if any
summary: A tensile coupon with a bilinear elasto-plastic behaviour.
material: coupon_material.json            # the material JSON file
input_grammar: TensileCoupon_input.json   # the JSON grammar file replacing the discipline one
plots:                                    # the figures: abscissa, then ordinates
  - [strain_history, stress_history]
```

The relative paths are relative to the directory of the YAML file. Each key sets a
class attribute of a `BaseDisciplineModel`: only `name` and `discipline` are required.

The command `vimseo_wrap` helps to write the declaration:

- `vimseo_wrap write-grammar TensileCoupon.yaml` writes the input grammar of the
  discipline as a JSON file, with the types of the inputs. Complete it with the
  `minimum` and `maximum` of the `items` of the inputs to bound, keeping all the inputs,
  and reference the file in the YAML file with `input_grammar`.
- `vimseo_wrap check TensileCoupon.yaml` creates the model and prints its description
  and its input bounds; it also tells whether `create_model` finds the model.

The models declared in the directories of the environment variable `VIMSEO_MODELS_PATH`
(separated by `;` on Windows, `:` otherwise) are available by their name, as any model:

```python
from vimseo.api import create_model

model = create_model("TensileCoupon", "Dummy")
```

No development installation is needed: the discipline module is imported from
`discipline_path` when it is not installed.

See the example
[Declare a model wrapping a GEMSEO discipline in a YAML file](../generated/runnable_examples/02_integrated_models/plot_06_declarative_model.md).

## Version of a model

The cache of a model finds a simulation by its inputs. It cannot see that the code of the
model has changed, and would return the results of the older code. So declare a version,
and change it each time the results of the model change:

```python
class MyModel(PreRunPostModel):
    VERSION = "1.1"
```

The version is the input `model_version` of the model:

- the simulations cached with another version are not used, and are found again if you go
  back to that version,
- the archived simulations can be filtered by version:

```python
from vimseo.api import open_model_results

results = open_model_results(model_name="MyModel")
results.filter("`inputs.model_version` == '1.1'")
```

This input is read-only: `execute` raises an error if it receives another version, since
the installed code only computes its own version.

The simulations of a model are not found in its cache any more once a version is added to
it, so they are run again. A model without version does not have this input.

## Solver of a model

If the model runs an external solver, declare its name, which is its key in the
[configuration of the solvers](configuration.md#version-of-a-solver):

```python
class MyModel(PreRunPostModel):
    SOLVER = "abaqus"
```

The model has the read-only input `solver`, and `solver_version` if the configuration gives
the version. To compare two versions, change the configuration and create the model again:

```python
from vimseo.api import create_model
from vimseo.api import open_model_results
from vimseo.config.global_configuration import _configuration as config

for version in ("2022", "2023-FD06"):
    config.solvers["abaqus"].version = version
    create_model("MyModel", "Dummy").execute()

results = open_model_results(model_name="MyModel")
results.varying_inputs()
results.filter("`inputs.solver_version` == '2022'")
```

The commands must use `{{solver_version}}`, otherwise both simulations run the same version.

## Arguments of the constructor which change the results

The cache cannot see either that two models were created with different arguments. Name the
arguments which change the results, so that they are inputs of the model:

```python
class MyModel(PreRunPostModel):
    CONSTRUCTOR_INPUT_NAMES = ("element_type", "is_nonlinear", "hardening_law")

    def __init__(
        self,
        load_case_name,
        element_type="C3D8",
        is_nonlinear=True,
        hardening_law={"name": "power", "exponent": 0.2},
        **options,
    ):
        ...
```

You have nothing else to write: the values given to the constructor, or the default ones,
are recorded when the model is created. The simulations cached with other values are not
used, and the archived simulations can be filtered:

```python
MyModel("Dummy", element_type="C3D20").execute()

results = open_model_results(model_name="MyModel")
results.filter("`inputs.element_type` == 'C3D20' and `inputs.is_nonlinear` == True")
results.varying_inputs()
```

As the version, these inputs are read-only: create one model per value to compare several
values. If a parameter is to be varied by an analysis, e.g. a design of experiments, make it
an ordinary input, read by a component, rather than an argument of the constructor.

An argument is a number, a string, a boolean, a path, a sequence of them or a dictionary;
creating the model fails with another type, including `None`. A dictionary keeps its content
and is the item of an array, as any scalar: `inputs["hardening_law"][0]["name"]`. Only the
numbers, the strings and the booleans can be used in `filter` and `varying_inputs`.

In the YAML file of a declared model, `constructor_input_names` names some of the
`discipline_options`. For a `BaseDisciplineModel` written in Python, whose discipline is
already created, declare the arguments of the discipline too:

```python
class MyModel(BaseDisciplineModel):
    _DISCIPLINE_OPTIONS = {"n_points": 100}
    _DISCIPLINE = MyDiscipline(**_DISCIPLINE_OPTIONS)
    CONSTRUCTOR_INPUT_NAMES = ("n_points",)
```

## Integration of a pure Python model as a pre-run-post component model

If you have a model implemented in a Python script, and want to integrate it as a three-step pre-processing, run-processing and post-processing:

```python
--8<-- "src/vimseo/problems/mock/mock_pre_run_post/mock_main.py"
```

```python
--8<-- "src/vimseo/problems/mock/mock_pre_run_post/mock_components_lc1.py"
```

If you also want to define a material for this model, you can look at the below example:

```python
--8<-- "src/vimseo/problems/mock/mock_pre_run_post/mock_with_material.py"
```

<!--
It is weird that we talk about material grammar without before mentionning model/components grammar.
-->

The material itself is defined from two files. Its grammar, possibly defining the bounds and types of the properties:

```python
--8<-- "src/vimseo/material_lib/Mock_grammar.json"
```

and the values, possibly defining probability distributions for the properties:

```python
--8<-- "src/vimseo/material_lib/Mock.json"
```

The input grammar and default input data are automatically filled with the material properties.

A component given a material grammar must keep its default
`default_grammar_type = Discipline.GrammarType.JSON`: the material grammar carries the
bounds and descriptions of the properties, which a `SimpleGrammar` (a map from names to
types) cannot represent. Only a `JSONGrammar` can be loaded from a schema file, and only
a JSON schema can be read back to build the input space of the model. A component with
another type of grammar raises a `TypeError` when it is given a material grammar.
