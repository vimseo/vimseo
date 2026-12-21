<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

`CustomDOEAnalysisNode` accepts inputs which are not numbers, e.g. a type of element, instead
of failing with `could not convert string to float`. It runs a DOE for each combination of
these values, and returns the results in the order of the samples.

It also warns when `input_dataset` has samples of a model input which is not in
`input_names`, and these samples differ from the default value of the model: they were
silently ignored.
