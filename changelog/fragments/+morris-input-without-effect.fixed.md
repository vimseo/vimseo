<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The index `mu_star` of a Morris analysis performed by `SensitivityAnalysisNode` is 0 for an
input without effect on an output, in the indices and in the figures. GEMSEO 6.3 returns 1,
so that such an input could be ranked first.
