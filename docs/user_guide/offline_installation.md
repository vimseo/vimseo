<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

# Offline installation

To install **VIMSEO** on a machine without internet access, use the two scripts of
[tools/offline_bundle](https://github.com/vimseo/vimseo/tree/main/tools/offline_bundle):

1. `build_offline_bundle.py` builds, on a machine with internet access, a bundle
   holding **VIMSEO**, its plugins and all their dependencies, at the versions the
   release is tested with;
2. `install.py`, copied into the bundle, installs it on the target machine.

## Build the bundle

Build it on a machine with internet access and **the same OS, processor architecture
and Python version (major.minor)** as the target machine, from a clone of the
[VIMSEO repository](https://github.com/vimseo/vimseo) at the release tag `X.Y.Z`.
Run the script with the Python of the target version; it only needs pip.

Without option, the bundle holds the mandatory dependencies only, as
`pip install vimseo`:

```
python tools/offline_bundle/build_offline_bundle.py
```

With every extra, as `pip install "vimseo[all]"`:

```
python tools/offline_bundle/build_offline_bundle.py --extras all
```

`--extras` also takes a selection of extras separated by commas, e.g. `mesh,mlflow`.

The plugins are bundled by passing them as arguments, as pip requirements (a name, a
path or a git URL), e.g.
`git+https://forge-is.pf.irt-saintexupery.com/vims/vimseo-abaqus.git@<tag>`.

The script builds the wheels of **VIMSEO**, of the plugins and of all their
dependencies, and checks that they install offline in a new virtual environment: there
**VIMSEO** must import and `pip check` must find the requirements of every installed
package satisfied. It then zips them in
`dist/vimseo-X.Y.Z-offline-<platform>-py<version>.zip`. Count a few hundred MB for the
mandatory dependencies, and about 1 GB with every extra.

The dependency versions are taken from the `constraints.txt` of the GitHub release
`X.Y.Z`, which holds the versions the tests of the release pass with: there is nothing
to download by hand. From a clone which is not at a release tag, the script warns that
it takes the latest versions allowed by **VIMSEO**.

The constraints are copied in the bundle, and its `bundle.json` records their origin
(the URL, or the absolute path of the file) and their SHA-256, together with the
versions of **VIMSEO** and of Python, the platform, the extras and the plugins.

Its other options are:

| Option | Effect |
| --- | --- |
| `--constraints` | Another pip constraints file or URL than the one of the release |
| `--no-constraints` | Take the latest dependency versions allowed by **VIMSEO**, instead of the tested ones |
| `--vimseo` | The **VIMSEO** to bundle, as a pip requirement, e.g. `vimseo==X.Y.Z`; by default the clone holding the script |
| `--output` | The folder of the bundle; by default `dist` |
| `--no-check` | Skip the offline installation check |
| `--no-zip` | Leave the bundle folder, without zipping it |

## Install the bundle

Copy the zip to the target machine and extract it. The zip holds a single folder,
`vimseo-X.Y.Z-offline-<platform>-py<version>`, which contains `install.py`. The
Windows Explorer (*Extract All*) extracts it into a new folder of the same name, so
`install.py` ends up in `vimseo-…-py<version>\vimseo-…-py<version>\install.py`.

Go to **the folder holding `install.py`**, then:

```
python -m venv env
env\Scripts\activate          (Windows; on Linux: source env/bin/activate)
python install.py
```

`install.py` finds the wheels next to it: it can also be run from any other folder,
with its path, e.g. `python C:\bundles\vimseo-…-py312\vimseo-…-py312\install.py`.

`install.py` refuses a Python version or a platform other than the ones of the bundle,
then installs it with pip without accessing any package index. An environment created
by `uv venv` has no pip: `install.py` then installs it with `ensurepip`, which ships it
with Python and works offline. If `ensurepip` is missing too (some Linux distributions
remove it), create the environment with `python -m venv` or `uv venv --seed`.

## Check the installation

To run the tests of **VIMSEO** on the target machine, bundle the test tools with it,
by passing them as arguments like plugins:

```
python tools/offline_bundle/build_offline_bundle.py pytest pytest-xdist
```

Copy also the clone of the repository at the release tag to the target machine. Once
the bundle installed, in the activated environment, from the root of the clone, on
Windows (PowerShell):

```
$env:MPLBACKEND = "AGG"
python -m pytest tests -m "not slow and not very_slow" -n auto -p no:cacheprovider -q --basetemp=C:\t
```

and on Linux:

```
MPLBACKEND=AGG python -m pytest tests -m "not slow and not very_slow" -n auto -p no:cacheprovider -q
```

The tests run against the installed **VIMSEO**, not against the sources of the clone.
`MPLBACKEND=AGG` makes matplotlib draw the figures without opening any window,
`-m "not slow and not very_slow"` selects the fast tests, `-n auto` runs them on every
core and `-p no:cacheprovider` writes no pytest cache in the clone. On Windows,
`--basetemp=C:\t` puts the temporary folders of the tests at a short path, as the
deep folders the tests write would exceed the Windows path length limit. The tests of
an extra are skipped when the extra is not in the bundle.
