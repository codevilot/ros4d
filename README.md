# ROS4D · ROS for Deployment

[![CI](https://github.com/codevilot/ros4d/actions/workflows/checks.yml/badge.svg)](https://github.com/codevilot/ros4d/actions/workflows/checks.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)
[한국어](README.ko.md) · [Package a workspace](docs/quickstart.md) · [Security](SECURITY.md)

Run ROS 2 Jazzy C++ nodes on a Linux machine without installing ROS there. ROS4D packages your existing colcon install tree with a loader, runtime libraries and one DDS backend. Copy the directory to the target and run it directly.

**0.1.0 developer preview** for Ubuntu 24.04 x86-64. Build with ROS installed. The target needs no Docker daemon, ROS setup script or development SDK.

```mermaid
flowchart LR
  A["C++ workspace"] -->|colcon build| B["install/"]
  B -->|ros4d pack| C["Bundle with one DDS backend"]
  C -->|copy directory| D["Robot running ros4d run"]
  D <-->|DDS| E["ROS 2 workstation"]
```

## Try a working example

Use a Jazzy Desktop build machine with CMake, Rust and Cargo (CI uses 1.90), binutils, libtinyxml2-dev and both DDS backends. See [build dependencies](docs/build.md) and the [CI setup](.github/workflows/checks.yml). Run from the repository root.

```bash
cmake -S . -B build/release
cmake --build build/release --parallel 3
export PATH="$PWD/build/release/portable:$PATH"
ros4d pack build/release/fixtures --dds cyclone --no-launch -o build/robot
build/robot/ros4d pkg executables ros4d_examples
build/robot/ros4d run ros4d_examples probe --rmw cyclone
```

Look for `PASS start=40 Reading=41 workers=2`. Transfer **all of build/robot** with symlinks preserved. The launcher alone cannot run the node.

## Deploy your workspace

Start with a trusted Jazzy C++ workspace built using `colcon build`. Use the absolute path to the ROS4D CLI or keep it on PATH. Choose a new directory for each bundle.

```bash
ros4d pack ./install --dds fast -o robot
./robot/ros4d pkg list
./robot/ros4d pkg executables
./robot/ros4d run my_robot controller --rmw fast --domain 31
```

Replace the last two names with a package and executable from the listing. Launch files installed under the package share directory can be run with `./robot/ros4d launch my_robot bringup.launch.py --rmw fast`.

Discovery defaults to localhost and domain 108. For peers on a trusted network, select `--discovery subnet`, match the domain, and check message types and QoS. Local tests cover bidirectional service calls with stock Jazzy on each matching backend. Cross-vendor and multi-machine communication remain unverified.

## Measured bundle sizes

| Backend | Run only | With Launch and Python |
|---|---:|---:|
| Cyclone DDS | 29.04 MB | 44.07 MB |
| Fast DDS | 39.18 MB | 54.22 MB |

These are uncompressed directory sizes from `du -sb`, in decimal MB, for the same CMake-installed custom message example on Ubuntu 24.04 amd64. System package versions and application libraries affect the result. All four variants ran in an empty Docker container.

```bash
python3 tests/measure-bundles.py build/release
# Also run each variant in an empty container using a local Docker daemon
python3 tests/measure-bundles.py build/release --scratch
```

## What to check before deployment

- The packer collects installed C++ executables, top-level shared libraries and package resources. Check the output for sensitive configuration. External libraries, plugins loaded at runtime and ABI compatibility need separate validation.
- The standard build includes Python for Launch. The lean build uses host Python 3.12 for Launch. The minimal profile only runs the benchmark. General Python nodes, RViz, rosbag and the full ROS CLI are outside this preview.
- `rosd` remains available as a compatibility alias. New settings use `~/.config/ros4d`. Existing `rosd` or `ross` configuration directories are reused when the new directory is absent.
- Run `ctest --test-dir build/release --output-on-failure` before deployment. See [contributing](CONTRIBUTING.md) for package and profile checks.

## License

ROS4D source is licensed under [Apache-2.0](LICENSE). Bundled dependencies and your application retain their own licenses. Check third-party notices before distributing binaries. No public apt repository or binary release is available.
