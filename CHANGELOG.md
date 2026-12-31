# Changelog

## Unreleased

- The standard build now generates an interactive installer that creates a custom DEB with your choice of DDS, Launch runtime and examples. Pass `--dds` to skip the menu.

## 0.1.0

The first developer preview targets Ubuntu 24.04 amd64 and ROS 2 Jazzy.

- Run C++ nodes with Cyclone DDS or Fast DDS. Use `ros4d pkg list` and `ros4d pkg executables` to inspect the bundle. The CLI retains the `rosd` alias and existing settings.
- Package colcon install trees with `ros4d pack`. Use `--no-launch` to omit Launch and its Python runtime.
- Save domain and discovery settings in contexts. Freeze supported launch files into portable execution plans.
- Build separate runtime and example DEBs. Tests cover custom messages, services, actions, TF2 and execution in an empty container.
