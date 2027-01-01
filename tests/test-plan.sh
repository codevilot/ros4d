#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export ROS4D_SOURCE=$(realpath "${1:-portable}")
tmp=$(mktemp -d)
trap 'find "$tmp" -depth -delete' EXIT
export HOME=$tmp XDG_CONFIG_HOME=$tmp
for fmt in py xml yaml; do
 args=()
 case $fmt in py) n=50;args=(start:=50);;xml) n=51;;yaml) n=52;;esac
 "$ROS4D_SOURCE/ros4d" freeze "$tmp/$fmt.ross" "examples/ros4d_examples/demo.launch.$fmt" "${args[@]}"
 for kind in cyclone fast; do
  "$ROS4D_SOURCE/ros4d" launch "$tmp/$fmt.ross" --domain 86 --rmw "$kind" |grep -F "PASS start=$n Reading=$((n+1)) workers=2"
 done
done
for kind in cyclone fast; do
 ROS4D_RMW=$kind ./cmake/packaging/pack-plan.sh "$tmp/$kind.tgz" examples/ros4d_examples/pair.launch.xml
 mkdir "$tmp/$kind test"
 tar -C "$tmp/$kind test" -xzf "$tmp/$kind.tgz"
 (
  cd "$tmp/$kind test"
  [[ ! -e launch ]]
  ./ros4d launch start.ros4d --domain 86 |sort > "$tmp/log"
  grep -F 'PASS start=61 Reading=62' "$tmp/log"
  grep -F 'PASS start=62 Reading=63' "$tmp/log"
  if ./ros4d launch start.ros4d start:=11; then exit 1; fi
 )
done
echo '<launch><timer period="0.3"><node pkg="ros4d_examples" exec="probe"/></timer></launch>' > "$tmp/timer.launch.xml"
"$ROS4D_SOURCE/ros4d" freeze "$tmp/timer.ross" "$tmp/timer.launch.xml"
start=$EPOCHREALTIME
"$ROS4D_SOURCE/ros4d" launch "$tmp/timer.ross" --domain 86 | grep 'PASS start'
awk -v t="$start" -v end="$EPOCHREALTIME" 'BEGIN {exit !(end-t>=0.3)}'
if "$ROS4D_SOURCE/ros4d" freeze "$tmp/no.ross" examples/ros4d_examples/dynamic.launch.py; then exit 1; fi
[[ ! -e "$tmp/no.ross" ]]
./cmake/packaging/pack-plan.sh "$tmp/events.tar.gz" examples/ros4d_examples/events.launch.py
mkdir "$tmp/events"
tar -xzf "$tmp/events.tar.gz" -C "$tmp/events"
for kind in cyclone fast; do
 if [[ $kind == cyclone ]]; then
  runner="$tmp/events/ros4d"
 else
  runner="$ROS4D_SOURCE/ros4d"
 fi
 start=$EPOCHREALTIME
 timeout 15 "$runner" launch "$tmp/events/start.ros4d" --domain 86 --rmw "$kind" >"$tmp/log"
 awk -v t="$start" -v end="$EPOCHREALTIME" 'BEGIN {exit !(end-t>=0.9)}'
 grep -q 'PASS start=70 ' "$tmp/log"
 grep -q 'PASS start=71 ' "$tmp/log"
 [[ $(grep -c 'PASS start=72 ' "$tmp/log") == 2 ]]
 awk '/PASS start=70 / {first=1} /PASS start=72 / && !first {exit 1}' "$tmp/log"
 echo "$kind: timer, process start/exit, bounded respawn OK"
done
