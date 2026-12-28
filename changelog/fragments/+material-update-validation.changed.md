<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

**Breaking change:** `Material.update_from_dict` and
`Material.update_from_parameter_space` validate the updated properties, and raise an
error without updating any property if one of them is not valid: value out of the bounds
of the property, distribution not supported by a material property or defined by
`InterfacedDistributionSettings`, or normal distribution which cannot be scaled to the
new value.
