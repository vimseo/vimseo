<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

**Breaking change:** a `Material` whose property names are not unique, in a material
relation or over several ones, now raises a `ValueError` naming the duplicated
properties. A duplicate used to silently override the value of the first property in
`Material.get_values_as_dict()`, and thus the default input of the model.
