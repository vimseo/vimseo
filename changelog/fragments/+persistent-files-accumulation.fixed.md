<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The field files of a model are archived once per execution. Their names were accumulated
over the executions of a model instance: each file was copied as many times as the model
had been executed, which slowed down the calibrations and the DOEs, and the
`persistent_result_files` metadata had duplicates.
