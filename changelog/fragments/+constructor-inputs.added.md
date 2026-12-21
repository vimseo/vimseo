<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The class attribute `CONSTRUCTOR_INPUT_NAMES` of a model names the arguments of its constructor
which change its results (`constructor_input_names` in the YAML file of a declared model, among
its `discipline_options`). They are read-only inputs of the model, so the simulations cached
with other values are not used, and the archived simulations can be filtered by them. The
models which do not declare it are not affected.
