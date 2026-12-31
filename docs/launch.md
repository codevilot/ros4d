# Launch plans and DDS settings

[한국어](ko/launch.md) · [Build instructions](build.md) · [Package an application](pack.md)

Use the original launch file for decisions that depend on Python at runtime. Freeze a plan when the nodes, arguments and conditions are known at build time. Only process trusted launch files. Python code and substitution commands may execute during conversion.

## Run a frozen plan without Python

From the repository root, use a standard build with examples. Choose fresh output paths for each run.

```bash
export ROS4D_SOURCE="$PWD/build/release/portable"
"$ROS4D_SOURCE/ros4d" freeze demo.ros4d examples/ros4d_examples/demo.launch.py start:=50
"$ROS4D_SOURCE/ros4d" launch demo.ros4d --domain 86 --rmw cyclone

# Create a single-backend archive. Set ROS4D_RMW=fast for Fast DDS.
./cmake/packaging/pack-plan.sh robot.tar.gz examples/ros4d_examples/pair.launch.xml
mkdir robot
tar -C robot -xzf robot.tar.gz
(cd robot && ./ros4d launch start.ros4d --domain 86)
```

The Rust runner needs the entire plan directory, including argument files and parameter YAML. Check these for secrets and build-machine paths. Change the domain at runtime or regenerate the plan to change launch arguments and conditions.

The archive includes selected nodes, ROS and system libraries, one RMW and the plan. Add external resources, plugins and configuration files separately. Each executable must exist in the bundle's app directory and its package index.

## Events and dynamic logic

Frozen plans support Node, DeclareLaunchArgument, TimerAction, targeted OnProcessStart and OnProcessExit handlers, node on_exit lists and bounded respawn with delays. A start event means the process has started. Subscriptions may still be initializing. Exit handlers run regardless of exit status. Timers use a monotonic clock with no real-time guarantee.

Use the original Launch engine for wildcard handlers, handlers attached to respawning nodes, Python callbacks, complex includes or dynamic conditions.

```bash
"$ROS4D_SOURCE/ros4d" freeze events.ros4d examples/ros4d_examples/events.launch.py
"$ROS4D_SOURCE/ros4d" launch events.ros4d --domain 86
ROSS_READING=81 "$ROS4D_SOURCE/ros4d" launch ros4d_examples dynamic.launch.py --domain 86
ctest --test-dir build/release -R 'launch|plan' --output-on-failure
```

The event example starts the first node after 0.4 seconds and the second when the first starts. The third starts 0.3 seconds after the first exits and respawns once after 0.2 seconds.

The dynamic example reads ROSS_READING on the target through an OpaqueFunction inside TimerAction. Values read directly in generate_launch_description are fixed during freezing. Standard bundles Python. Lean needs /usr/bin/python3.12 on the target. Pure Python sources are stored in launch.zip, with native modules loaded separately. Supply additional Python dependencies yourself.

## Switch Cyclone DDS settings

The following commands save and activate a context in your user configuration.

```bash
"$ROS4D_SOURCE/ros4d" context add robot-a --dds-config examples/configs/robot-a.xml
"$ROS4D_SOURCE/ros4d" use robot-a
"$ROS4D_SOURCE/ros4d" run probe
"$ROS4D_SOURCE/ros4d" launch ros4d_examples demo.launch.py --tag bench
"$ROS4D_SOURCE/ros4d" run probe --dds-xml '<CycloneDDS><Domain Id="86"><Discovery><Tag>robot-a</Tag></Discovery></Domain></CycloneDDS>'
"$ROS4D_SOURCE/ros4d" run probe --no-dds-config --domain 87
```

- Use one of `--dds-config`, `--dds-xml`, `--tag` or `--no-dds-config` with run, launch or context add. File paths are stored as absolute paths and read at each start. Restart running nodes after editing a file. Inline XML is saved in the profile, so omit secrets.
- A single numeric domain ID is selected automatically. Use `--domain` to choose between multiple IDs. The default is 108 for an unspecified domain. A tag replaces other XML settings. Peers must match the domain and tag. Tags do not provide authentication.
- Discovery defaults to localhost. For communication across machines, select `--discovery subnet` or `--discovery system_default` and check DDS interface settings.
- ROS4D clears an inherited CYCLONEDDS_URI. To switch temporarily from a Cyclone profile to Fast DDS, pass `--no-dds-config --rmw fast`.
- The launcher checks XML structure and IDs using tinyxml2. Cyclone DDS validates backend-specific options at startup.
