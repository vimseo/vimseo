<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

A material property can have a `Triangular`, `Weibull` or `Exponential` distribution.
`Material.update_from_dict` scales it such that its mean is the new value, keeping its
coefficient of variation, as it does for a `Normal` distribution.
