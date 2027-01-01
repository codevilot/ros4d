# Compatibility

[한국어](ko/compatibility.md) · [Build](build.md) · [Launch](launch.md)

ROS4D targets ROS 2 Jazzy C++ nodes built for Ubuntu 24.04 x86-64. Check the target ABI and message type support before deploying.

| Area | Verified scope | Remaining limits |
|---|---|---|
| DDS | Pub/Sub, services, actions and TF2 with Cyclone DDS and Fast DDS | Cross-vendor and multi-machine communication remain unverified |
| Stock Jazzy | Bidirectional service calls on localhost and across two containers with the same backend | Match domain, discovery, types and QoS |
| C++ | Custom messages, parameters and a multithreaded executor in the probe | Bring external type support and shared libraries |
| Components and lifecycle | Startup of example processes | Check plugin loading and transitions for each application |
| Launch | Python, XML and YAML examples plus [frozen plans](launch.md) | Dynamic Python requires Launch and its dependencies |
| CLI | Run, launch, freeze, pack, context selection and package lookup | No general topic, node or bag commands |
| Platform | Linux amd64 | ARM64, macOS and Windows are unverified |

The bundle does not provide a general rclpy environment, RViz, rosbag or a development SDK. Use a development machine for builds and diagnostics.

Settings use the first existing directory under XDG_CONFIG_HOME in this order — ros4d, rosd, ross. The default parent is `~/.config`. New plans use `.ros4d`. Older `.rosd` and `.ross` plans remain readable. Update legacy launch files referencing `ross_smoke` to use `ros4d_examples`.
