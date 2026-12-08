<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

# Tested dependency versions

`pip install vimseo` installs **VIMSEO** with the latest versions of its dependencies
that it allows, i.e. the ones available on the day of the installation. They can be
more recent than the ones its release was tested with: a new version of a dependency
can then break an installation which used to work.

To avoid it, reinstall **VIMSEO** with exactly the dependency versions its release was
tested with.

## Find the constraints of a release

Each [GitHub release](https://github.com/vimseo/vimseo/releases) of **VIMSEO** publishes
a `constraints.txt` among its assets. It holds the versions of all the dependencies,
extras included, with which the tests of the release pass, for every OS and every
supported Python. Its URL is:

```
https://github.com/vimseo/vimseo/releases/download/X.Y.Z/constraints.txt
```

where `X.Y.Z` is the version of **VIMSEO**. To know the installed version:

```
python -c "import vimseo; print(vimseo.__version__)"
```

Only the releases publish constraints: a development version, e.g. installed from the
branch `main`, has none.

## Reinstall with the constraints

Preferably in a new virtual environment, install **VIMSEO** with the mandatory
dependencies only:

```
pip install "vimseo==X.Y.Z" -c https://github.com/vimseo/vimseo/releases/download/X.Y.Z/constraints.txt
```

or with every extra:

```
pip install "vimseo[all]==X.Y.Z" -c https://github.com/vimseo/vimseo/releases/download/X.Y.Z/constraints.txt
```

The constraints apply to any choice of extras, e.g. `vimseo[mesh,mlflow]`. They only
fix versions, so they also work through a package mirror (Artifactory, Nexus, ...). If
the machine cannot reach GitHub, download `constraints.txt` and pass its path to `-c`.
With [uv](https://docs.astral.sh/uv/), the option is the same:
`uv pip install "vimseo==X.Y.Z" -c <URL or path>`.

The plugins installed in the same command, or afterwards with the same `-c`, have their
dependencies shared with **VIMSEO** taken at the same versions.

To install **VIMSEO** on a machine without internet access, the
[offline bundle](offline_installation.md) takes these constraints by itself.
