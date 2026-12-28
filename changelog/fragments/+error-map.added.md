<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The results of a code verification and of a deterministic validation case have a new
figure `error_map_{metric}_{output}`, created by the `ErrorMap` plotter: a heatmap of the
error in the space of the inputs, with a map per pair of inputs. The settings
`error_map_slice_input_name` (a map per value of a third input), `error_map_aggregation`
(`mean` or `max`) and `error_map_n_bins` of `result.plot()` customize it. The
verification results also have the setting `input_names`, selecting the inputs shown in
the plots.
