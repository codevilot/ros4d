# ROS4D developer preview

Run ROS 2 Jazzy C++ nodes on Linux x86-64 without installing ROS on the target. Build on Ubuntu 24.04 with Jazzy Desktop, both Cyclone DDS and Fast DDS RMW packages, colcon, CMake, a C++17 compiler, Rust stable, Cargo, Python 3.12, binutils and libtinyxml2-dev. See [build details](build.md) for the example dependencies.

From the repository root, build the runtime and an independent colcon install tree.

```bash
cmake -S . -B build/release
cmake --build build/release --parallel 3
source /opt/ros/jazzy/setup.bash
colcon build --base-paths examples/ros4d_examples --cmake-args -DCMAKE_BUILD_TYPE=Release
build/release/portable/rosd pack install --dds cyclone -o build/robot
build/robot/rosd run ros4d_examples probe --rmw cyclone
build/robot/rosd launch ros4d_examples demo.launch.py --rmw cyclone
```

Expect `PASS start=40 Reading=41 workers=2` for run and start=42 for launch. Copy the entire build/robot directory with symlinks preserved. Use a fresh output path for each build. Select `--dds fast` for Fast DDS or add `--no-launch` to omit Python and Launch. Discovery defaults to localhost.

Pack only trusted install trees. All packages are included. Review share files for secrets before copying. External dependencies, dynamic plugins and ABI compatibility require independent checks. Python nodes and the full ROS CLI are outside this preview. The project license and third-party redistribution review are pending. No public binaries are available.
