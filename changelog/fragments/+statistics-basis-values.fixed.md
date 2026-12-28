<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The A-value, the B-value and the tolerance interval computed by `StatisticsAnalysisNode`
have the requested confidence. GEMSEO 6.3 uses a shifted Student distribution instead of a
non-central one for the one-sided intervals: the confidence of the B-value of 18 samples
of a normal distribution was about 84% instead of 95%, the bounds being not conservative
enough. The A-values and B-values of the `Normal`, `LogNormal` and `WeibullMin`
distributions, and the tolerance intervals of the `WeibullMin` one, computed with an
earlier version should be computed again. The methods of `result.analysis`, which belong
to GEMSEO, still return the wrong values: use `result.statistics`.
