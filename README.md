# ROS4D · ROS for Deployment

[![CI](https://github.com/codevilot/ros4d/actions/workflows/checks.yml/badge.svg)](https://github.com/codevilot/ros4d/actions/workflows/checks.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)
[Installation](docs/install.md) · [Quickstart](docs/quickstart.md) · [Build](docs/build.md) · [Packaging](docs/pack.md) · [Launch and DDS](docs/launch.md) · [Compatibility](docs/compatibility.md) · [Security](SECURITY.md) · [한국어](README.ko.md)

Run ROS 2 Jazzy C++ nodes on a Linux machine without installing ROS there. ROS4D packages your existing colcon install tree with a loader, runtime libraries and one DDS backend. Copy the directory to the target and run it directly.

**0.1.0 developer preview** for Ubuntu 24.04 x86-64. Build with ROS installed. The target needs no Docker daemon, ROS setup script or development SDK.

```mermaid
flowchart LR
  A["C++ workspace"] -->|colcon build| B["install/"]
  B -->|ros4d pack| C["Bundle with one DDS backend"]
  C -->|copy directory| D["Robot running ros4d run"]
  D <-->|DDS| E["ROS 2 workstation"]
```

## Get started

On Ubuntu 24.04 amd64, clone the repository with an account that has read access. If the correct account is already active in gh, skip the login command. See [installation](docs/install.md) for private HTTPS authentication and troubleshooting.

```bash
sudo apt update && sudo apt install git gh
gh auth login --hostname github.com --git-protocol https --web
git -c credential.helper= -c 'credential.helper=!gh auth git-credential' clone https://github.com/codevilot/ros4d.git
cd ros4d
```

**Run without a build** using the private [v0.1.0 preview](https://github.com/codevilot/ros4d/releases/tag/v0.1.0). From a fresh clone, download and register the signed local APT snapshot. Repeat for each new release. For an offline robot, follow the [transfer instructions](docs/install.md#install-a-prebuilt-release).

```bash
git switch --detach v0.1.0
./cmake/packaging/get-release.sh apt
sudo apt install ros4d ros4d-examples
ros4d run ros4d_examples probe --rmw cyclone
```

**Build from source** with one dependency setup command. This installs Jazzy Desktop and the build tools. Review changes first with `--dry-run`.

```bash
./cmake/packaging/install-build-deps.sh
export RUSTUP_TOOLCHAIN=1.90.0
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

## Choose what to install

After a standard build, run the English installer on the build machine. It always includes the C++ runtime. Choose Cyclone DDS, Fast DDS or both, then choose Launch support and optional examples.

```bash
# Preview the selection and size without installing
build/release/install-ros4d --dry-run

# Build a custom DEB using the menu
build/release/install-ros4d

# Build and install on this machine with APT
build/release/install-ros4d --install
```

To skip the menu, specify `--dds cyclone|fast|both`. Launch defaults to `none`. Use `--launch host` for system Python 3.12 or `--launch bundled` for a self-contained Launch runtime. Add `--examples` to include the example nodes.

```bash
build/release/install-ros4d --dds cyclone --launch none -o build/robot.deb
# Copy robot.deb to the target, then run there
sudo apt install ./robot.deb
```

The installer writes a new file under `build/release/custom/` unless you supply `-o`. It never overwrites an existing file. Run it as your usual user. Only the APT step needs elevated privileges. APT may ask for confirmation. The menu belongs to the installer, so installing an existing DEB uses its fixed selection. The custom package conflicts with the stock profiles and separate examples package. Review installed packages before switching.

## Deploy your workspace

Start with a trusted Jazzy C++ workspace built using `colcon build`. Use the absolute path to the ROS4D CLI or keep it on PATH. Choose a new directory for each bundle.

```bash
ros4d pack ./install --dds fast -o robot
./robot/ros4d pkg list
./robot/ros4d pkg executables
./robot/ros4d run my_robot controller --rmw fast --domain 31
```

Replace the package and executable names with a package and executable from the listing. Launch files installed under the package share directory can be run with `./robot/ros4d launch my_robot bringup.launch.py --rmw fast`.

Discovery defaults to localhost and domain 108. For peers on a trusted network, select `--discovery subnet`, match the domain, and check message types and QoS. Local tests cover bidirectional service calls with stock Jazzy on each matching backend. Cross-vendor and multi-machine communication remain unverified.

## Share one runtime across applications

If the target already has a compatible ROS4D runtime, use `--shared` to ship only the application, workspace libraries and package resources. Run these commands after building the example above.

```bash
ros4d pack build/release/fixtures --shared --dds cyclone -o build/probe-app
ros4d --bundle build/probe-app check
ros4d --bundle build/probe-app run ros4d_examples probe
```

Copy the entire probe-app directory to the target. Use the target's ROS4D command to launch it. [Shared runtime deployment](docs/pack.md#share-a-runtime) explains external libraries, plugins and version checks. Omit `--shared` for a standalone directory.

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
