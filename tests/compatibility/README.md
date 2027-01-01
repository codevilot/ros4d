# Historical ROS 2 Jazzy compatibility checks

[한국어](README.ko.md) · [Current support](../../docs/compatibility.md)

These results predate the ROS4D rename. The December 30, 2026 comparison used Jazzy Desktop with additional packages on a Linux amd64 host and a development bundle with both middleware backends, Python and examples. It does not describe the official ros-core or ros-base images. Logs are local and excluded from Git.

## Observed behavior

| Check | Host | Historical bundle |
|---|---|---|
| demo_nodes_cpp talker and listener | Received messages | Package marker present, launch file and nodes missing |
| composition demo by file path | Received messages | Python rosgraph_msgs missing |
| Load composition::Talker with the stock CLI | Loaded | Component resources missing |
| robot_state_publisher with a single-link URDF | Initialized | Missing libraries after copying the executable alone |
| Python imports from Launch | 11 of 11 | Only rclpy, launch_ros.actions and launch_ros.descriptions loaded |
| External CLI parameter and lifecycle checks | Stock CLI | Both backends completed configure, activate, deactivate and cleanup |

Fast DDS discovery initially timed out. With four seconds for discovery and an 18-second command timeout, the checks passed. The timeout does not establish a middleware defect. For continuously running demos, log output confirmed reception. Exit code 124 indicates a timeout.

## Temporary additions

| Added files | Additional apparent bytes | Outcome |
|---|---:|---|
| Launch file, talker, listener and node libraries | 644,793 | Messages received |
| Additional composition index and both component libraries | 556,922 | Both components loaded with the external CLI |
| Publisher, node libraries, KDL, URDF parser and pluginlib resources on the original bundle | 2,029,262 | Minimal URDF initialized |

These are incremental sizes for this host. Loading components from the CLI did not verify Python ComposableNodeContainer launch. The URDF test did not exercise joint input or TF output. Static dependency checks can miss dynamically loaded libraries.

The old bundle shared 15 of 41 host C++ type support library names, excluding the custom example. This count does not measure API coverage. Python packages require separate checks. Nav2, MoveIt, GPU and hardware drivers were outside this experiment. A failed component launch once left a child process running. The test wrapper now cleans up process groups.

## Reproduce the checks

Use a Jazzy Desktop host with a portable bundle. Reserve localhost domains 83, 84, 85 and 88. Some probes deliberately test unsupported cases. Run from the repository root.

```bash
SPIN=1 AUDIT_TIMEOUT=6 ./tests/compatibility/check.sh compare
SIDES='' KINDS=fast SPIN=4 AUDIT_TIMEOUT=18 ./tests/compatibility/check.sh compare
./tests/compatibility/check.sh inventory
./tests/compatibility/check.sh overlay
AUDIT_TIMEOUT=3 ./tests/compatibility/check.sh robot
```

See [composition](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Tutorials/Intermediate/Composition.rst) and [Launch event handlers](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Tutorials/Intermediate/Launch/Using-Event-Handlers.rst).
