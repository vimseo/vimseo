<!--
 Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com

 This work is licensed under the Creative Commons Attribution-ShareAlike 4.0
 International License. To view a copy of this license, visit
 http://creativecommons.org/licenses/by-sa/4.0/ or send a letter to Creative
 Commons, PO Box 1866, Mountain View, CA 94042, USA.
-->

The script `tools/plugin_install/install_vimseo_plugins.sh` installs **VIMSEO** and
plugins cloned from the forge in a virtual environment, with uv: the plugins depend on
each other through `[tool.uv.sources]`, which pip ignores. The new page
[Plugin installation](https://vimseo.github.io/vimseo/latest/user_guide/plugin_installation/)
of the user guide describes it, together with the installation by hand, the Abaqus
configuration and a first test.
