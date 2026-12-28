<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

**Breaking change:** `DistributionSettings`, `DistributionParameters` and
`InterfacedDistributionSettings` reject an unknown parameter, e.g. `minimum` for a
uniform distribution whose bounds are `lower` and `upper`, instead of silently
ignoring it. The settings written by the former private fork of GEMSEO are still
accepted: `minimum` and `maximum` are read as `lower` and `upper`, and an empty
`parameters` and a `size` equal to 1 are dropped.
