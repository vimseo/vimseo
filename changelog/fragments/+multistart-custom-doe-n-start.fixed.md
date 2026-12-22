<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

`CalibrationStep` with the `MultiStart` optimizer and starting points given with
`CustomDOE`: `n_start` is now the number of these points. Before, `MultiStart` split
`max_iter` over `n_start` (5 by default) whatever the number of points, so that part of
the budget was silently lost with fewer points and the extra points were silently
dropped with more points. Setting `n_start` by hand is no longer needed.
