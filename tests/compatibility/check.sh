#!/bin/bash
# All compatibility tools run on localhost with isolated ROS settings.
set -eo pipefail
ulimit -c 0
cd "$(dirname "$0")/../.."
case ${1:-} in
  compare) domain=83 ;;
  inventory) domain=85 ;;
  overlay) domain=84 ;;
  robot) domain=88 ;;
  *) echo "Usage: $0 compare|inventory|overlay|robot [bundle]" >&2; exit 2 ;;
esac
bundle=$(realpath "${2:-portable}")
tmp=$(mktemp -d)
stop_node(){
 if [[ -n ${pid:-} ]]; then kill -INT "$pid" 2>/dev/null || :; wait "$pid" || :; pid=; fi
}
cleanup(){ stop_node; find "$tmp" -depth -delete; }
trap cleanup EXIT
export HOME=$tmp XDG_CONFIG_HOME=$tmp PYTHONNOUSERSITE=1
p=${ROS_PREFIX:-/opt/ros/jazzy}
source "$p/setup.bash"
unset CYCLONEDDS_URI ROS_STATIC_PEERS ROS_LOCALHOST_ONLY FASTDDS_DEFAULT_PROFILES_FILE FASTRTPS_DEFAULT_PROFILES_FILE
export ROS_DOMAIN_ID=$domain ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST RMW_IMPLEMENTATION=rmw_cyclonedds_cpp

check_compare(){
  r=(env -i HOME="$tmp" PATH=/usr/bin:/bin BENCH_DOMAIN_ID=83 "$bundle/ros4d")
  check(){
   local label=$1 rc=0; shift
   python3 tests/compatibility/bounded.py "$@" >"$tmp/check" 2>&1 || rc=$?
   echo "[$label] exit=$rc"
   grep -E 'ERROR|Error:|WARN|finished|I heard|Loaded component|successful|value is:|frustrated|No module|No executable|Unknown|Missing app|active |PASS' "$tmp/check" |head -3 || head -2 "$tmp/check"
  }
  for side in ${SIDES-jazzy ros4d}; do
   if [[ $side == jazzy ]];then launch=(ros2 launch); run=("$p"/lib/rclcpp_components/component_container); else launch=("${r[@]}" launch);run=("${r[@]}" run component_container); fi
   check "$side talker listener" "${launch[@]}" demo_nodes_cpp talker_listener_launch.py
   check "$side composable launch" "${launch[@]}" "$p"/share/composition/launch/composition_demo_launch.py
   "${run[@]}" >"$tmp/container" 2>&1 &
   pid=$!
   sleep .7
   check "$side component" ros2 component load --no-daemon /ComponentManager composition composition::Talker
   tail -3 "$tmp/container"
   stop_node
  done
  for kind in ${KINDS-cyclone fast}; do
   if [[ $kind == fast ]]; then export RMW_IMPLEMENTATION=rmw_fastrtps_cpp; fi
   "${r[@]}" run lifecycle_talker --rmw "$kind" -- --ros-args -r __node:=audit_lc >"$tmp/lc" 2>&1 &
   pid=$!
   sleep .7
   if ! kill -0 "$pid"; then cat "$tmp/lc"; exit 1; fi
   check "$kind parameter" ros2 param get --no-daemon --spin-time "${SPIN:-4}" /audit_lc use_sim_time
   for transition in configure activate deactivate cleanup; do
    check "$kind $transition" ros2 lifecycle set --no-daemon --spin-time "${SPIN:-4}" /audit_lc "$transition"
   done
   stop_node
  done
}

check_inventory(){
  echo 'ROS Jazzy'
  ros2 launch tests/compatibility/imports.launch.py
  echo 'ros4d'
  env -i HOME="$tmp" PATH=/usr/bin:/bin "$bundle/ros4d" launch tests/compatibility/imports.launch.py --domain 85
  echo 'C++ typesupport absent'
  for f in "$p"/lib/lib*__rosidl_typesupport_cpp.so; do
   [[ -f "$bundle"/ros/${f##*/} ]] || basename "$f" |sed -e 's/^lib//' -e 's/__rosidl_typesupport_cpp.so//'
  done
  echo 'Missing ordinary shared libraries for selected binaries (before dynamic loading)'
  for cmd in robot_state_publisher/robot_state_publisher lifecycle/lifecycle_talker tf2_ros/tf2_echo demo_nodes_cpp/talker rclcpp_components/component_container; do
   echo "$cmd"
   env -i LD_LIBRARY_PATH="$bundle/ros:$bundle/system:$bundle/cyclone" ldd "$p/lib/$cmd" |grep -E 'not found|/opt/ros/' || :
  done
}

check_overlay(){
  cp -a "$bundle" "$tmp/bundle"
  d=$tmp/bundle
  r=(env -i HOME="$tmp" PATH=/usr/bin:/bin BENCH_DOMAIN_ID=84 "$d/ros4d")
  du -sb "$d"
  mkdir -p "$d/ros/share/demo_nodes_cpp/launch"
  cp "$p/share/demo_nodes_cpp/launch/topics/talker_listener_launch.py" "$d/ros/share/demo_nodes_cpp/launch/"
  cp "$p/lib/demo_nodes_cpp/"{talker,listener} "$d/ros/lib/demo_nodes_cpp/"
  cp "$p/lib/"lib{talker,listener}_library.so "$d/ros/"
  du -sb "$d"
  python3 tests/compatibility/bounded.py "${r[@]}" launch demo_nodes_cpp talker_listener_launch.py >"$tmp/log" 2>&1 || :
  head -9 "$tmp/log"
  mkdir -p "$d/ros/share/ament_index/resource_index/rclcpp_components"
  grep -E '^composition::(Talker|Listener);' "$p/share/ament_index/resource_index/rclcpp_components/composition" > "$d/ros/share/ament_index/resource_index/rclcpp_components/composition"
  cp "$p/lib/"lib{talker,listener}_component.so "$d/ros/lib/"
  du -sb "$d"
  "${r[@]}" run component_container >"$tmp/server" 2>&1 &
  pid=$!
  sleep 1
  python3 tests/compatibility/bounded.py ros2 component load --no-daemon /ComponentManager composition composition::Talker || :
  python3 tests/compatibility/bounded.py ros2 component load --no-daemon /ComponentManager composition composition::Listener || :
  sleep 1.5
  kill -TERM "$pid" || :
  wait "$pid" || :
  pid=
  tail -6 "$tmp/server"
}

check_robot(){
  cp -a "$bundle" "$tmp/bundle"
  du -sb "$tmp/bundle"
  cp "$p"/lib/robot_state_publisher/robot_state_publisher "$tmp/bundle/app/"
  echo '<robot name="test"><link name="base_link"/></robot>' > "$tmp/demo.urdf"
  python3 tests/compatibility/bounded.py ros2 run robot_state_publisher robot_state_publisher "$tmp/demo.urdf" || :
  python3 tests/compatibility/bounded.py env -i PATH=/usr/bin:/bin HOME="$tmp" BENCH_DOMAIN_ID=88 "$tmp/bundle/ros4d" run robot_state_publisher "$tmp/demo.urdf" || :
  d=$tmp/bundle/ros
  idx=share/ament_index/resource_index
  key=urdf_parser_plugin__pluginlib__plugin
  mkdir -p "$d/$idx/$key" "$d/share/urdf"
  cp -L "$p/lib/"lib{robot_state_publisher_node,kdl_parser,urdf}.so /usr/lib/x86_64-linux-gnu/liborocos-kdl.so.1.5 "$p/lib/x86_64-linux-gnu/liburdfdom_model.so.4.0" "$d/"
  cp "$p/lib/liburdf_xml_parser.so" "$d/lib/"
  cp "$p/$idx/$key/urdf" "$d/$idx/$key/"
  cp "$p/share/urdf/"*.xml "$d/share/urdf/"
  touch "$d/$idx/packages/urdf" "$d/$idx/packages/urdf_parser_plugin"
  du -sb "$tmp/bundle"
  python3 tests/compatibility/bounded.py env -i PATH=/usr/bin:/bin HOME="$tmp" BENCH_DOMAIN_ID=88 "$tmp/bundle/ros4d" run robot_state_publisher "$tmp/demo.urdf" || :
}

check_"$1"
