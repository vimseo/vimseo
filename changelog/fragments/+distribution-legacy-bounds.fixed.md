<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The parameter spaces and materials written by the former private fork of GEMSEO,
whose distributions give their bounds as `minimum` and `maximum`, are read with
these bounds. They were silently ignored, so that, for instance, a triangular
distribution on `[39.2, 40.8]` was read as a triangular distribution on
`[-1e12, 1e12]` truncated to `[39.2, 40.8]`, i.e. almost a uniform one. This
concerns the JSON files of `SpaceAnalysisNodeFileIO`, the materials and the HDF5
results. **Results computed from such files may change.**
