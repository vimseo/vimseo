<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

`JobExecutor` (and so `InteractiveAbaqus`):

- logs the standard and error outputs of the command and surfaces its convergence
  files on Windows too, where they were neither captured nor fetched;
- can execute a command out of the main thread, where installing the Ctrl+C handler
  raised a `ValueError`;
- no longer blocks on an output line without its end;
- uses the `executable` job option when it is set, instead of always replacing it by
  `DEFAULT_EXECUTABLE`;
- prefixes the lines of the external software with the name of the job directory in a
  parallel execution, where the lines of the jobs are interleaved in the log.
