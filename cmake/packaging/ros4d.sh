# Append only when no ros2 command is available. ROS setup scripts prepend their bin.
if ! command -v ros2 >/dev/null 2>&1 && [ -x /usr/lib/ros4d/fallback/ros2 ]; then
    PATH="${PATH:+$PATH:}/usr/lib/ros4d/fallback"
    export PATH
fi
