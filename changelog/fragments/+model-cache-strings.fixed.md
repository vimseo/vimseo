<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The cache of a model now finds a string input whatever the array it comes from. A string
taken from an array holding longer strings, e.g. a row of a table of samples, was not
found, and the model was run again.

The cache also accepts the strings with accents and the dictionaries. Running a model in a
directory whose path has an accent no longer fails with `Failed to cache dataset`. The
existing cache files remain valid.
