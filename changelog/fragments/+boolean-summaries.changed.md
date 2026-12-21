<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The boolean inputs and outputs are in the summaries of the archived simulations, as
`inputs.{name}` and `outputs.{name}`: they can be used in the queries, e.g.
``results.filter("`inputs.is_nonlinear` == True")``, and are taken into account by
`varying_inputs`, `families` and `duplicates`. `MlflowArchive` gives them back as booleans
rather than numbers.

`varying_inputs` counts as a value, named `unknown`, an input which only some runs of the
same model and load case have, e.g. the ones archived before the input was added.
