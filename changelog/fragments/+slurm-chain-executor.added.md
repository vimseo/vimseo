<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

A model can run its chain of components in another process, e.g. a Slurm job:
`IntegratedModel.set_chain_executor()` gives it a job executor, such as the new
`SlurmChainExecutor`, which runs the new command `vimseo_execute_chain` on the chain
written in the scratch job directory; the model reads the output data back and
archives the result as usual (see `vimseo.core.chain_execution`). The new
`SlurmExecutor` submits any command to a generic Slurm cluster, configured with the new
`SlurmUserJobSettings` (wall clock time, memory, partition, extra `sbatch` options,
setup commands, minimal free disk space).
