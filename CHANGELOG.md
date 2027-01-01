# Changelog

## 0.1.1

- Stage and verify snapshot downloads before publishing the directory, so an interrupted transfer can be retried.
- Improve Ubuntu dependency setup and document build failures in English and Korean.
- Check missing libraries, license notices, network behavior and bundle sizes in the Jazzy test suite.
- Publish source only. Build local packages with the [installation guide](docs/install.md).

## 0.1.0

The first developer preview targets Ubuntu 24.04 amd64 and ROS 2 Jazzy.

- Run C++ nodes with Cyclone DDS or Fast DDS. Use `ros4d pkg list` and `ros4d pkg executables` to inspect the bundle. The CLI retains the `rosd` alias and existing settings.
- Package colcon install trees with `ros4d pack`. Use `--no-launch` to omit Launch and its Python runtime.
- Save domain and discovery settings in contexts. Freeze supported launch files into portable execution plans.
- Build separate runtime and example DEBs. Tests cover custom messages, services, actions, TF2 and execution in an empty container.
