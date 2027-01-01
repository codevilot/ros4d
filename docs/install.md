# Install ROS4D on Ubuntu 24.04 amd64

This preview ships as source. Build on a Jazzy machine and copy the complete application bundle to the target. To produce your own Debian packages, follow the optional packaging steps below.

## Get the source

```bash
git clone --branch v0.1.1 https://github.com/codevilot/ros4d.git
cd ros4d
```

## Build from source

Run as the user who will build ROS4D. Start with Ubuntu Noble amd64 and the Universe repository enabled. The helper installs Jazzy Desktop, both DDS backends, build tools and the Rust 1.90.0 toolchain. If Jazzy is unavailable, it verifies and installs a pinned [ROS APT source package](https://github.com/ros-infrastructure/ros-apt-source/releases/tag/1.3.0). Review your existing ROS and Rust setup first. The helper refuses APT operations that remove packages.

```bash
./cmake/packaging/install-build-deps.sh --dry-run
./cmake/packaging/install-build-deps.sh
export RUSTUP_TOOLCHAIN=1.90.0
cmake -S . -B build/release
cmake --build build/release --parallel 3
build/release/portable/ros4d run ros4d_examples probe --rmw cyclone
```

Expect `PASS start=40 Reading=41 workers=2`. If a distribution Cargo package conflicts with rustup, use a separate build environment or an existing compatible Rust toolchain. See [manual prerequisites](build.md) and [packaging](pack.md).

## Build local Debian packages

After the standard build, generate and check the packages on the build host.

```bash
(cd build/release && cpack -G DEB)
python3 tests/deb.py build/release 0.1.1
```

Copy both files to an Ubuntu 24.04 amd64 target. From the directory containing them, install the runtime and examples.

```bash
sudo apt install ./ros4d_0.1.1_amd64.deb ./ros4d-examples_0.1.1_amd64.deb
```

For a smaller runtime, use the [custom installer](pack.md#select-an-installation-profile). The [signed snapshot workflow](release.md#signed-snapshots) is for maintainers distributing their own packages.

## Check the installation

```bash
ros4d --version
ros4d pkg list
# Requires ros4d-examples
ros4d run ros4d_examples probe --rmw cyclone
ros4d launch ros4d_examples demo.launch.py --rmw fast
```

Expect start=40 for the probe and start=42 for Launch. If an earlier local build reports the same version, compare `command -v ros4d` with /usr/bin/ros4d. To remove both packages, run `sudo apt remove ros4d-examples ros4d`.
