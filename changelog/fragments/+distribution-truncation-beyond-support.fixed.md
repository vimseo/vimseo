<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

`add_random_variable_interface` accepts a truncation bound beyond the support of the
distribution, which has no effect, instead of raising `l_b is less than the current
lower bound`. In particular, `Material.to_parameter_space` handles a uniform property
whose bounds are wider than its distribution, as the default ones.
