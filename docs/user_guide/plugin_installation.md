<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

# Plugin installation

The plugins of **VIMSEO** are hosted on a private forge. To get access, ask
sebastien.bocquet@irt-saintexupery.com or ludovic.barriere@irt-saintexupery.com.

## Why `pip install .` does not work

The plugins are not on PyPI, and some of them depend on other plugins, e.g.
`vimseo-composites` depends on `vimseo-abaqus`, `vimseo-opfm` and
`vimseo-inegi-girona`. These dependencies are resolved through the
`[tool.uv.sources]` table of their `pyproject.toml`, which points to the git
repositories of the forge. **pip ignores this table**: `pip install .` in a clone of
`vimseo-composites` fails with `No matching distribution found for vimseo-abaqus`.

The plugins are therefore installed with [uv](https://docs.astral.sh/uv/), from local
clones. The script
[tools/plugin_install/install_vimseo_plugins.sh](https://github.com/vimseo/vimseo/tree/main/tools/plugin_install)
does it for you.

## With the installation script

The script runs on Linux. It installs, in a virtual environment:

- **VIMSEO**, from the Python package index (PyPI, or a mirror such as an Artifactory);
- plugins cloned from the forge, by default the composite plugins `vimseo-abaqus`,
  `vimseo-opfm`, `vimseo-inegi-girona` and `vimseo-composites`.

```bash
# The composite plugins (default)
./install_vimseo_plugins.sh ~/vimseo_work

# vimseo-abaqus alone
PLUGINS="vimseo-abaqus" ./install_vimseo_plugins.sh ~/vimseo_work
```

The working directory (the current one by default) receives:

```
~/vimseo_work/
├── .venv/                  the virtual environment
├── vimseo-abaqus/          the clones of the plugins
├── ...
└── Vimseo*Settings.yml     the Abaqus configuration
```

The script:

1. installs uv in `~/.local/bin` if it is missing;
2. gives uv the package index of pip, since uv does not read `pip.conf`;
3. checks the prerequisites (see below) and stops listing the missing ones;
4. clones the missing plugins, on their branch `develop`;
5. creates the virtual environment;
6. installs **VIMSEO** from the package index;
7. installs the plugins from their clones, with the test dependencies;
8. copies an example of the Abaqus configuration, then checks the installation.

A clone already in the working directory is used as is: the script does not change its
branch and does not pull it. To update a plugin, `git pull` in its clone, then run the
script again on the same directory: it reinstalls the plugins from their clones.

### Prerequisites

| Prerequisite | Why |
|---|---|
| Python 3.10, 3.11 or 3.12, with its headers (`python3.X-devel` / `python3.X-dev`) | The environment, and the compilation of the Fortran extensions |
| `gfortran` and a C compiler (`gcc`) | The compilation of the Fortran subroutines of `vimseo-abaqus`, `vimseo-opfm` and `vimseo-inegi-girona` |
| `git` | The clones of the plugins and the computation of their version |
| Access to the forge (git credentials) | The clones of the plugins, unless they are already cloned |
| Access to the package index (PyPI or a mirror) | **VIMSEO** and the dependencies |
| Abaqus in the `PATH` | Only to execute the models and the tests |

The installation does not use GitHub: the script only checks whether it is reachable.

**Behind an Artifactory**, the script takes the index of the pip configuration. Else,
set it:

```bash
export UV_DEFAULT_INDEX=https://<artifactory>/api/pypi/<repository>/simple
```

**Credentials of the forge**: git may ask for them several times. To type them once:

```bash
git config --global credential.helper 'cache --timeout=3600'
```

### Options

All the options are environment variables.

| Variable | Default | Effect |
|---|---|---|
| `PLUGINS` | the 4 composite plugins | The plugins to install, separated by spaces. A plugin depending on other plugins needs them in the list too |
| `VIMSEO_VERSION` | the latest | The version of **VIMSEO**, e.g. `0.2.0` |
| `PLUGIN_BRANCH` | `develop` | The branch of the plugins to clone |
| `<PLUGIN>_BRANCH` | — | The branch of one plugin, e.g. `VIMSEO_ABAQUS_BRANCH=my-branch` |
| `VENV_DIR` | `<directory>/.venv` | The virtual environment |
| `INSTALL_TEST_DEPS` | `1` | `0` not to install pytest |
| `UV_DEFAULT_INDEX` | the pip configuration | The URL of the package index |
| `FORGE_URL` | `https://forge-is.pf.irt-saintexupery.com/vims` | The root URL of the plugin repositories |
| `PYTHON_REQUEST` | `>=3.10,<3.13` | The accepted Python versions |

## By hand

From a directory holding the clones of the plugins, with uv:

```bash
uv venv .venv
uv pip install --python .venv vimseo==X.Y.Z
uv pip install --python .venv --no-sources ./vimseo-abaqus ./vimseo-opfm ./vimseo-inegi-girona ./vimseo-composites
```

- `--no-sources` makes uv ignore `[tool.uv.sources]`. Without it, uv clones the plugins
  from the forge by itself, and replaces the installed **VIMSEO** by its branch `main`
  on GitHub.
- The plugins depending on each other are passed in the same command: their local
  clones satisfy the dependencies.
- Keep the whole git history of the clones (no `--depth`, no source archive): the
  version of some plugins is computed from their git tags.
- `uv pip install .` does not install the test dependencies. Add
  `--group vimseo-composites/pyproject.toml:dev` to get pytest.

## Abaqus configuration

By default, **VIMSEO** runs Abaqus with the command `abq2022`. When the command differs
on your machine, edit the `.yml` file copied by the script into the working directory.
The script tells which one is read.

**VIMSEO** reads, **from the current directory only**, a file `<class name>.yml` for
each configuration class declared by an installed plugin, e.g.
`VimseoAbaqusSettings.yml`. A file named after no installed class is ignored without
any message. Start Python and pytest from the working directory.

To apply a configuration whatever the directory, set instead the variable
`VIMSEO_SOLVERS`, e.g. in `~/.bashrc`; the script prints the whole line to copy. Give
the whole configuration in JSON: the nested form `VIMSEO_SOLVERS__ABAQUS__COMMAND_RUN=...`
resets the other fields of the solver. A `.yml` file read takes precedence over the
variable.

## Run a test

```bash
cd ~/vimseo_work
source .venv/bin/activate

# EOMS models (vimseo-abaqus), about 20 s
pytest vimseo-abaqus/tests/problems/test_eoms.py -m fem_smoke -v -o log_cli=true --log-cli-level=INFO

# OpfmCube model (vimseo-composites), about 10 s
pytest vimseo-composites/tests/verification/onera/test_verification_opfm_cube.py -m fem_smoke -v -o log_cli=true --log-cli-level=INFO
```

- `-o log_cli=true --log-cli-level=INFO` shows the convergence of Abaqus during the
  solve (lines `SOLVER[sta]`).
- **SKIPPED is not a success**: "Command ... is not available" means that the Abaqus
  command of the configuration is not found in the `PATH`.
- Abaqus licence messages are logged at the `ERROR` level, but they are not errors.
- The whole `fem_smoke` suite of `vimseo-composites`
  (`pytest vimseo-composites/tests -m fem_smoke`) takes about 1 h 20.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `No matching distribution found for vimseo-abaqus` | Installed with pip, or with uv without the clone of `vimseo-abaqus` in the same command |
| `Python.h: No such file or directory` | Install the Python development package (`python3.X-devel`) |
| SSL certificate error with the mirror | Add the internal authority to the certificate store of the system (the script sets `UV_NATIVE_TLS=1`) |
| `No solution found` / package not found | Check `UV_DEFAULT_INDEX` |
| The clone fails | Check the access to the forge and your git credentials |
| The `.yml` file is not taken into account | Start from the working directory, and check the file name the script gives |
