<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

`add_random_variable_interface` defines a random vector (`size` greater than 1)
whose distribution parameters are scalars, e.g. `DistributionParameters(name="Normal",
mu=1.5, sigma=0.2)`, each value being common to all its components; it raised a
`TypeError`.
