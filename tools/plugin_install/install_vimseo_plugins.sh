#!/usr/bin/env bash
# Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com
#
# This program is free software; you can redistribute it and/or
# modify it under the terms of the GNU Lesser General Public
# License version 3 as published by the Free Software Foundation.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
# Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with this program; if not, write to the Free Software Foundation,
# Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301, USA.

# Install VIMSEO from the Python package index (PyPI or a mirror such as an
# Artifactory), then plugins cloned from the forge, in a virtual environment created
# by uv. Linux only.
#
# The plugins are not on the package index and declare their dependencies on each
# other through [tool.uv.sources], which pip ignores: they are installed with uv,
# from local clones, with --no-sources.
#
# Usage:
#   ./install_vimseo_plugins.sh [WORKING_DIRECTORY]       (default: current directory)
#   PLUGINS="vimseo-abaqus" ./install_vimseo_plugins.sh [WORKING_DIRECTORY]
#
# The working directory receives the clones, the virtual environment (.venv) and the
# Abaqus configuration (.yml). A clone already there is used as is: its branch is not
# changed and it is not pulled.
#
# Optional environment variables:
#   PLUGINS            the plugins to install, separated by spaces; a plugin depending
#                      on other plugins needs them in the list too
#                      (default: vimseo-abaqus vimseo-opfm vimseo-inegi-girona vimseo-composites)
#   VIMSEO_VERSION     the version of vimseo to install from the index
#                      (default: the latest one)
#   PLUGIN_BRANCH      the branch of the plugins to clone          (default: develop)
#   <PLUGIN>_BRANCH    the branch of one plugin, overriding PLUGIN_BRANCH, e.g.
#                      VIMSEO_ABAQUS_BRANCH=my-branch
#   FORGE_URL          the root URL of the plugin repositories
#                      (default: https://forge-is.pf.irt-saintexupery.com/vims)
#   VENV_DIR           the virtual environment      (default: WORKING_DIRECTORY/.venv)
#   PYTHON_REQUEST     the accepted Python versions              (default: >=3.10,<3.13)
#   INSTALL_TEST_DEPS  1: install pytest & co (dev group of the plugins), 0: do not
#                                                                       (default: 1)
#   UV_DEFAULT_INDEX   the "simple" URL of the package index. When it is not set, it
#                      is taken from the pip configuration (uv does not read pip.conf).
set -euo pipefail

VIMSEO_VERSION="${VIMSEO_VERSION:-}"
PLUGIN_BRANCH="${PLUGIN_BRANCH:-develop}"
FORGE_URL="${FORGE_URL:-https://forge-is.pf.irt-saintexupery.com/vims}"
PYTHON_REQUEST="${PYTHON_REQUEST:->=3.10,<3.13}"
INSTALL_TEST_DEPS="${INSTALL_TEST_DEPS:-1}"
GITHUB_URL="https://github.com/vimseo/vimseo.git"
DEFAULT_PLUGINS=(vimseo-abaqus vimseo-opfm vimseo-inegi-girona vimseo-composites)
# The plugins compiling Fortran subroutines with f2py at installation.
FORTRAN_PLUGINS=(vimseo-abaqus vimseo-opfm vimseo-inegi-girona)
# Order does not matter: the plugins are installed in a single resolution.
read -r -a PLUGINS <<<"${PLUGINS:-${DEFAULT_PLUGINS[*]}}"

if [[ -t 1 ]]; then
    BOLD=$'\e[1m' RED=$'\e[31m' YELLOW=$'\e[33m' GREEN=$'\e[32m' RESET=$'\e[0m'
else
    BOLD="" RED="" YELLOW="" GREEN="" RESET=""
fi
step() { printf '\n%s==> %s%s\n' "$BOLD" "$*" "$RESET"; }
info() { printf '    %s\n' "$*"; }
ok()   { printf '    %s[ok]%s %s\n' "$GREEN" "$RESET" "$*"; }
warn() { printf '    %s[warning]%s %s\n' "$YELLOW" "$RESET" "$*" >&2; }
fail() { printf '    %s[error]%s %s\n' "$RED" "$RESET" "$*" >&2; }
die()  { fail "$*"; exit 1; }

has_plugin() { [[ " ${PLUGINS[*]} " == *" $1 "* ]]; }

# The branch of a plugin: <PLUGIN>_BRANCH (e.g. VIMSEO_ABAQUS_BRANCH), else PLUGIN_BRANCH.
branch_of() {
    local var
    var="$(tr '[:lower:]-' '[:upper:]_' <<<"$1")_BRANCH"
    printf '%s' "${!var:-$PLUGIN_BRANCH}"
}

# The network commands must not block forever.
with_timeout() {
    if command -v timeout >/dev/null 2>&1; then timeout 120 "$@"; else "$@"; fi
}

((${#PLUGINS[@]} > 0)) || die "PLUGINS is empty."
for repo in "${PLUGINS[@]}"; do
    [[ "$repo" =~ ^[a-z0-9][a-z0-9-]*$ ]] || die "Invalid plugin name: $repo."
done
# vimseo-composites depends on the three others, which are not on the index.
if has_plugin vimseo-composites; then
    for dep in vimseo-abaqus vimseo-opfm vimseo-inegi-girona; do
        has_plugin "$dep" || die "vimseo-composites needs $dep in PLUGINS too."
    done
fi
needs_fortran=0
for repo in "${FORTRAN_PLUGINS[@]}"; do has_plugin "$repo" && needs_fortran=1; done

WORKDIR="$(mkdir -p "${1:-$PWD}" && cd "${1:-$PWD}" && pwd)"
VENV_DIR="${VENV_DIR:-$WORKDIR/.venv}"
printf '%sInstalling vimseo %s and %s in %s%s\n' \
    "$BOLD" "${VIMSEO_VERSION:-(latest)}" "${PLUGINS[*]}" "$WORKDIR" "$RESET"

# ---------------------------------------------------------------------------
step "1/7 uv"
export PATH="$HOME/.local/bin:$PATH"
if command -v uv >/dev/null 2>&1; then
    ok "uv found: $(command -v uv) ($(uv --version))"
else
    info "uv not found: installing it for the current user (~/.local/bin)."
    # First with pip, which uses the index configured for pip (e.g. an Artifactory);
    # else with the official installer, which needs access to astral.sh and github.com.
    if python3 -m pip install --user --quiet uv; then
        ok "uv installed with pip --user."
    elif command -v curl >/dev/null 2>&1 \
        && curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh; then
        ok "uv installed with the official installer."
    else
        die "Cannot install uv (neither with 'pip install --user uv' nor with the official installer)."
    fi
    command -v uv >/dev/null 2>&1 || die "uv is installed but not found in the PATH."
    info "Add ~/.local/bin to the PATH of your shell (~/.bashrc)."
fi

# ---------------------------------------------------------------------------
step "2/7 Package index"
if [[ -n "${UV_DEFAULT_INDEX:-}${UV_INDEX_URL:-}" ]]; then
    ok "Index given to uv: ${UV_DEFAULT_INDEX:-${UV_INDEX_URL}}"
elif [[ -f "${XDG_CONFIG_HOME:-$HOME/.config}/uv/uv.toml" ]]; then
    ok "Index read from ${XDG_CONFIG_HOME:-$HOME/.config}/uv/uv.toml"
else
    pip_index="${PIP_INDEX_URL:-}"
    if [[ -z "$pip_index" ]]; then
        pip_index="$(python3 -m pip config list 2>/dev/null \
            | sed -n "s/^[a-z]*\.index-url='\(.*\)'$/\1/p" | head -n 1 || true)"
    fi
    if [[ -n "$pip_index" ]]; then
        export UV_DEFAULT_INDEX="$pip_index"
        ok "Index taken from the pip configuration: $UV_DEFAULT_INDEX"
    else
        warn "No index configured: uv uses pypi.org."
        warn "Behind an Artifactory, set UV_DEFAULT_INDEX=https://<artifactory>/api/pypi/<repository>/simple"
    fi
fi
# Use the certificates of the system (an internal authority often signs the mirrors).
export UV_NATIVE_TLS="${UV_NATIVE_TLS:-1}"

# ---------------------------------------------------------------------------
step "3/7 Prerequisites"
errors=0
# A missing compiler only matters for the plugins compiling Fortran subroutines.
missing() {
    if ((needs_fortran)); then
        fail "$*"
        errors=$((errors + 1))
    else
        warn "$*"
    fi
}

# --system: ignore the virtual environments (the active one or a .venv of the
# current directory).
if PYTHON="$(uv python find --system "$PYTHON_REQUEST" 2>/dev/null)"; then
    ok "Python $("$PYTHON" -c 'import platform; print(platform.python_version())'): $PYTHON"
    # The f2py extensions are compiled against the headers of Python.
    if "$PYTHON" -c 'import os, sys, sysconfig
sys.exit(not os.path.isfile(os.path.join(sysconfig.get_paths()["include"], "Python.h")))'; then
        ok "Python development headers (Python.h) found."
    else
        missing "Python.h not found: install the Python development package (python3.X-devel / python3.X-dev)."
    fi
else
    fail "No Python $PYTHON_REQUEST found ('uv python install 3.12' installs one if github.com is reachable)."
    errors=$((errors + 1))
fi

if command -v gfortran >/dev/null 2>&1; then
    ok "gfortran $(gfortran -dumpfullversion 2>/dev/null || gfortran -dumpversion)"
else
    missing "gfortran not found: needed to compile the Fortran subroutines of the plugins."
fi

cc_cmd="${CC:-}"
[[ -z "$cc_cmd" ]] && for c in cc gcc; do command -v "$c" >/dev/null 2>&1 && cc_cmd="$c" && break; done
if [[ -n "$cc_cmd" ]] && command -v "$cc_cmd" >/dev/null 2>&1; then
    ok "C compiler: $cc_cmd"
else
    missing "No C compiler (cc/gcc): needed with gfortran by the meson builds."
fi

if command -v git >/dev/null 2>&1; then
    ok "$(git --version)"
else
    fail "git not found: needed to clone the plugins and compute their version (setuptools_scm)."
    errors=$((errors + 1))
fi

((errors == 0)) || die "$errors missing prerequisite(s): installation stopped."

# Access to the remote repositories. Git may ask for the credentials of the forge;
# to type them once: git config --global credential.helper 'cache --timeout=3600'
missing_clones=()
for repo in "${PLUGINS[@]}"; do
    [[ -d "$WORKDIR/$repo/.git" ]] || missing_clones+=("$repo")
done
for repo in "${PLUGINS[@]}"; do
    url="$FORGE_URL/$repo.git"
    branch="$(branch_of "$repo")"
    if with_timeout git ls-remote --exit-code --heads "$url" "$branch" >/dev/null 2>&1; then
        ok "Forge reachable: $repo ($branch)"
    elif [[ " ${missing_clones[*]-} " == *" $repo "* ]]; then
        die "Cannot reach $url (branch $branch) and no local clone in $WORKDIR."
    else
        warn "Cannot reach the forge for $repo: the existing local clone is used."
    fi
done
# The installation does not use GitHub (--no-sources): for information only.
if with_timeout git ls-remote --exit-code "$GITHUB_URL" HEAD >/dev/null 2>&1; then
    ok "GitHub reachable: $GITHUB_URL"
else
    warn "Cannot reach GitHub ($GITHUB_URL): no consequence for this installation."
fi

# ---------------------------------------------------------------------------
step "4/7 Plugin clones"
for repo in "${PLUGINS[@]}"; do
    dir="$WORKDIR/$repo"
    branch="$(branch_of "$repo")"
    if [[ -d "$dir/.git" ]]; then
        current="$(git -C "$dir" rev-parse --abbrev-ref HEAD)"
        ok "$repo: existing clone kept ($current @ $(git -C "$dir" rev-parse --short HEAD))"
        [[ "$current" == "$branch" ]] || warn "$repo is on '$current', not on '$branch'."
    else
        # Full clone (no --depth): setuptools_scm needs the tags.
        with_timeout git clone --quiet --branch "$branch" "$FORGE_URL/$repo.git" "$dir"
        ok "$repo: cloned ($branch @ $(git -C "$dir" rev-parse --short HEAD))"
    fi
done

# ---------------------------------------------------------------------------
step "5/7 Virtual environment"
if [[ -x "$VENV_DIR/bin/python" ]]; then
    "$VENV_DIR/bin/python" -c 'import sys; sys.exit(not (3, 10) <= sys.version_info[:2] <= (3, 12))' \
        || die "$VENV_DIR exists with a Python outside 3.10-3.12: remove it or choose another VENV_DIR."
    ok "Existing environment used: $VENV_DIR"
else
    uv venv --quiet --python "$PYTHON" "$VENV_DIR"
    ok "Environment created: $VENV_DIR"
fi
VPY="$VENV_DIR/bin/python"

# ---------------------------------------------------------------------------
step "6/7 vimseo"
uv pip install --python "$VPY" "vimseo${VIMSEO_VERSION:+==$VIMSEO_VERSION}"
VIMSEO_VERSION="$("$VPY" -c 'import importlib.metadata as md; print(md.version("vimseo"))')"
ok "vimseo $VIMSEO_VERSION"

# ---------------------------------------------------------------------------
step "7/7 Plugins"
# --no-sources: ignore [tool.uv.sources], which would replace vimseo by the branch
# main of GitHub and fetch the plugins with git; the local clones, given in the same
# command, satisfy the dependencies between plugins.
# The constraint keeps vimseo at the version installed at step 6.
constraints="$(mktemp)"
trap 'rm -f "$constraints"' EXIT
echo "vimseo==$VIMSEO_VERSION" >"$constraints"
args=(--python "$VPY" --no-sources --constraint "$constraints")
for repo in "${PLUGINS[@]}"; do args+=("$WORKDIR/$repo"); done
# The standalone EOMS subroutines (f2py) of vimseo-abaqus, used by the EOMS unit-cell
# models (their tests are skipped without them). tox installs them too.
if has_plugin vimseo-abaqus && [[ -f "$WORKDIR/vimseo-abaqus/src/extensions/pyproject.toml" ]]; then
    args+=("$WORKDIR/vimseo-abaqus/src/extensions")
fi
if [[ "$INSTALL_TEST_DEPS" == 1 ]]; then
    group_project=""
    for repo in vimseo-composites vimseo-abaqus "${PLUGINS[@]}"; do
        project="$WORKDIR/$repo/pyproject.toml"
        if has_plugin "$repo" && grep -q '^dev = \[' "$project" 2>/dev/null; then
            group_project="$project"
            break
        fi
    done
    if [[ -n "$group_project" ]]; then
        args+=(--group "$group_project:dev")
    else
        warn "No dev group in ${PLUGINS[*]}: pytest is not installed."
    fi
fi
uv pip install "${args[@]}"

# ---------------------------------------------------------------------------
step "Abaqus configuration"
# vimseo reads, from the current directory, a file <class name>.yml for each
# configuration class (subclass of BaseConfiguration) of the installed plugins.
# A file named after no class is ignored without any message.
config_classes="$(cd "$WORKDIR" && "$VPY" -c '
from vimseo.config.base_configuration_factory import BaseConfigurationFactory
names = set(BaseConfigurationFactory().class_names) - {"BaseConfiguration", "VimseoSettings"}
print("CLASSES", *sorted(names))' 2>/dev/null | sed -n 's/^CLASSES *//p')"
read -r -a config_class_list <<<"$config_classes"
config_name=""
if [[ " $config_classes " == *" VimseoAbaqusSettings "* ]]; then
    config_name="VimseoAbaqusSettings"
elif ((${#config_class_list[@]} > 0)); then
    config_name="${config_class_list[0]}"
fi
example="$WORKDIR/vimseo-abaqus/docs/configuration_examples/VimseoAbaqusSettings.yml"
config_file=""
if [[ -z "$config_name" ]]; then
    warn "No configuration class detected in the plugins: no .yml file is read."
    warn "Use the variable VIMSEO_SOLVERS (see below), or a vimseo-abaqus declaring the"
    warn "configuration class VimseoAbaqusSettings."
else
    config_file="$WORKDIR/$config_name.yml"
    ok "Configuration classes detected: $config_classes"
    if [[ -f "$config_file" ]]; then
        ok "Existing configuration kept: $config_file"
    elif [[ -f "$example" ]]; then
        cp "$example" "$config_file"
        ok "Example copied to $config_file"
        warn "Adapt its Abaqus commands (abq2022 by default) to this machine."
    else
        warn "No example found ($example): create $config_file by hand."
    fi
fi
for other in "$WORKDIR"/Vimseo*Settings.yml; do
    [[ -f "$other" && "$other" != "$config_file" ]] || continue
    name="$(basename "$other" .yml)"
    if [[ " $config_classes " == *" $name "* ]]; then
        warn "$other is read too: when both files define 'solvers', the last one read"
        warn "replaces the other entirely. Keep a single file."
    else
        warn "$other is ignored: no class $name is installed."
    fi
done

# ---------------------------------------------------------------------------
step "Check"
(
    cd "$WORKDIR"
    PLUGINS="${PLUGINS[*]}" "$VPY" - <<'EOF' 2>&1 | grep -v -e "^Extend config" -e "^Config file" -e "^No user config" -e "found\.$" -e "Warning" -e '^  \$\$'
import importlib
import importlib.metadata as md
import importlib.util
import os

plugins = os.environ["PLUGINS"].split()
for name in ("vimseo", *plugins, "pytest"):
    try:
        print(f"    {name:22s} {md.version(name)}")
    except md.PackageNotFoundError:
        print(f"    {name:22s} not installed")

for name in plugins:
    importlib.import_module(name.replace("-", "_"))

if importlib.util.find_spec("vimseo_abaqus") is not None:
    from vimseo.config.global_configuration import _configuration as config
    from vimseo_abaqus.wrapper.abaqus.utilities import are_standalone_subroutines_compiled
    from vimseo_abaqus.wrapper.abaqus.utilities import is_abaqus_available

    print("    Abaqus command        ", config.solvers["abaqus"].command_run.split()[0])
    available, message = is_abaqus_available()
    print("    Abaqus                ", "commands found" if available else message)
    compiled, message = are_standalone_subroutines_compiled()
    print("    EOMS subroutines      ", "compiled" if compiled else message)
EOF
)

if [[ -n "$config_file" ]]; then
    config_text="Abaqus configuration: $config_file
  Read only when Python is started from $WORKDIR."
else
    config_text="Abaqus configuration: no .yml file is read (see the warnings)."
fi
tests_text=""
if has_plugin vimseo-abaqus; then
    tests_text+="
fem_smoke tests of the EOMS models (about 20 s: 2 Abaqus jobs and 2 unit cells):
  pytest vimseo-abaqus/tests/problems/test_eoms.py -m fem_smoke -v -o log_cli=true --log-cli-level=INFO
"
fi
if has_plugin vimseo-composites; then
    tests_text+="
fem_smoke test of the OpfmCube model (about 10 s, 1 Abaqus job):
  pytest vimseo-composites/tests/verification/onera/test_verification_opfm_cube.py -m fem_smoke -v -o log_cli=true --log-cli-level=INFO
"
fi

cat <<EOF

${BOLD}Installation done.${RESET}

$config_text
  To apply a configuration whatever the directory, set instead (e.g. in ~/.bashrc) the
  variable VIMSEO_SOLVERS to the whole configuration in JSON (the nested form
  VIMSEO_SOLVERS__ABAQUS__... does not fit); a .yml file read takes precedence:
    export VIMSEO_SOLVERS='{"abaqus": {"job_executor": "InteractiveAbaqus", "command_pre": "abq2022 cae noGUI={{abaqus_script}}", "command_run": "abq2022 job={{job_name}} cpus={{n_cpus}}{% if subroutine_names|length > 0 %} user={{subroutine_names[0]}}{% endif %} {% if is_implicit == False %}double=both {% endif %}inter", "command_post": ""}}'

Run the tests from the working directory:
  cd $WORKDIR
  source ${VENV_DIR#"$WORKDIR"/}/bin/activate
$tests_text
  A test SKIPPED with "Command ... is not available" means that the Abaqus command of
  the configuration is not found in the PATH: it is not a success.
EOF
