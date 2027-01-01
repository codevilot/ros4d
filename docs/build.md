# Build and test ROS4D

[Clone the repository and install dependencies](install.md) before following this guide.

[한국어](ko/build.md) · [Package an application](pack.md) · [Release checklist](release.md)

Run the commands below from the repository root on Ubuntu 24.04 amd64. The build host needs ROS 2 Jazzy. The target runs the resulting bundle.

## Dependencies

- Use CMake 3.20+, a C++17 compiler, Rust and Cargo (CI uses 1.90.0), Git, binutils, dpkg, libtinyxml2-dev and system Python 3.12. Install rustfmt and Clippy for full verification.
- Install both Jazzy RMW implementations, TF2, components, launch, launch_ros, launch_xml, launch_yaml, ros2launch and the system Python packages lark, packaging and PyYAML.
- The examples use ament_cmake, rosidl_default_generators, rclcpp, std_msgs, demo_nodes_cpp, examples_rclcpp_minimal_timer, intra_process_demo, action_tutorials_cpp and lifecycle.

See the [CI workflow](../.github/workflows/checks.yml) for the Jazzy Desktop setup, [manifests](../cmake/packaging/manifests) for shared libraries and [assembly script](../cmake/packaging/assemble.py) for the file layout. Use `-DROS_PREFIX=/path/to/jazzy` for a non-default ROS installation.

## Build profiles

| Profile | Runtime | Launch |
|---|---|---|
| standard | Both DDS backends, C++ nodes, TF2 and component tools | Bundled Python 3.12 |
| lean | Same C++ features | Host /usr/bin/python3.12 |
| minimal | Pub/Sub benchmark only | None |

```bash
cmake -S . -B build/release
cmake --build build/release --parallel 3
ctest --test-dir build/release --output-on-failure
(cd build/release && cpack -G DEB)
```

Use a separate directory for each profile. A rebuild replaces the staging trees. If a previous operation left `.ros4d-previous`, keep it for recovery and retry in a fresh directory.

```bash
cmake -S . -B build/lean -DROS4D_PROFILE=lean -DROS4D_EXAMPLES=OFF
cmake --build build/lean
cmake -S . -B build/minimal -DROS4D_PROFILE=minimal
cmake --build build/minimal
```

Examples are on by default for standard and lean. Turning them off skips example and benchmark compilation in those profiles. Minimal always builds the benchmark. The standard build also produces [install-ros4d](pack.md) for custom DEBs.

## Verify a clean build

Choose a new output directory for each command. Offline Cargo requires a populated cache.

```bash
python3 tests/verify.py build/check-01
CARGO_NET_OFFLINE=true python3 tests/verify.py build/check-02 --matrix
```

The verifier runs formatting, static checks, shell syntax checks, CMake, CTest, DEB packaging, inventory, installation and local benchmarks. The matrix also builds lean and minimal. Package tests use an isolated dpkg database. Lean still needs Python 3.12 on the host.

Each profile is packaged twice and checked by SHA-256. The verifier uses the modification time of Cargo.toml if SOURCE_DATE_EPOCH is unset. Keep the source and environment unchanged during verification. Hashes can differ across machines.

Reserve localhost domains 73–76, 79, 82, 86, 87, 89, 92, 93 and 108 for these tests. No robot hardware is needed. The portable delivery check uses Reliable QoS with depth 100 to check all 100 samples. The separate latency benchmark uses Best Effort with depth 1 and may drop samples under load. The interop test swaps client and server roles between stock Jazzy and ROS4D.

## Inspect dependencies and test isolation

```bash
python3 cmake/packaging/inventory.py build/release build/inventory
python3 tests/scratch.py build/release/portable
python3 tests/measure-bundles.py build/release --scratch
```

Run inventory before changing the original files or Debian database. Supply the same ROS prefix with `--ros-prefix` if needed. The output directory must be new. The CSV compares files and ZIP entries byte for byte, excluding symlinks. Empty package fields can indicate generated files or unidentified dependencies. The copyright directory and partial CycloneDX inventory cover matched Debian packages. Review static dependencies separately.

The optional Docker checks import an empty local image, mount the bundle read-only and run as a non-root user with networking disabled. They check actual probe output and clean up the image. The Launch runner supplies the bundled loader for matching ELF executables. A custom launch prefix takes precedence and may require additional tools or a host loader.

## Check a bundle before deployment

Run these checks from the source checkout. They add no files to the deployed bundle.

```bash
python3 tests/dependencies.py --doctor build/release/portable
# Optional network smoke test with Docker and a local ubuntu:24.04 image
bash tests/network.sh build/release/portable --jazzy
# After tests/verify.py has generated the inventory
python3 tests/notices.py build/check-01/inventory
```

The doctor accepts a standalone bundle, including single-DDS output from pack. It checks the launcher, loader, DDS plugins, runtime list when present and ELF dependencies using readelf without executing nodes. It cannot confirm connectivity, dynamically loaded application plugins or ABI compatibility. For a shared application, use `ros4d --bundle DIR check`.

With `--jazzy`, the test also mounts the trusted host installation at `/opt/ros/jazzy` read-only and checks both service directions against stock nodes. The network test runs an example server and client on an isolated Docker bridge with each DDS backend. Test physical hosts and firewall rules separately. The notice check flags missing Debian notices and unclassified files. Review generated files and static dependencies manually before publication.

To enforce a zero-growth budget, save the previous build's measurements and compare on the same filesystem with the same fixture and toolchain. Each of the four combinations must stay within its own limit.

```bash
python3 tests/measure-bundles.py build/previous > build/baseline.txt
python3 tests/measure-bundles.py build/release --baseline build/baseline.txt
```
