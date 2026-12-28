<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The scratch directory of a simulation is named by its `run_id`, as its directory in the
archive, instead of a number. The processes of a parallel DOE could get the same numbered
directory: their solvers wrote in the same files, and a sample was lost when the first
one deleted the directory. `DirectoryScratch.create_job_directory` takes this `run_id`.
