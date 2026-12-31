#!/bin/bash
# For this specific smoke test only. Never execute arbitrary robot launches for profiling.
set -euo pipefail
cd "$(dirname "$0")/../../.."
t=$(mktemp -d)
trap 'find "$t" -depth -delete' EXIT
d="$t/events"
mkdir "$d"
mkdir -p dist
ROSS_RMW=cyclone ./cmake/packaging/pack-plan.sh "$t/events.tar.gz" examples/ros4d_examples/events.launch.py
tar -xzf "$t/events.tar.gz" -C "$d"
export HOME="$t" XDG_CONFIG_HOME="$t"
run(){
 (cd "$d"; timeout 15 strace -f -qq -s 2048 -e trace=openat -o "$t/$1.trace" ./ros4d launch start.ros4d --dds-config "$2") >"$t/$1.log"
 for n in 70 71 72; do grep -q "PASS start=$n " "$t/$1.log"; done
 [[ $(grep -c 'PASS start=72 ' "$t/$1.log") == 2 ]]
}
du -sb "$d"
run before "$PWD/examples/configs/robot-a.xml"
mkdir "$t/unused"
for f in "$d"/ros/*.so*; do
 if ! grep -F "\"$f\"" "$t/before.trace" |grep -qE '= [0-9]+$'; then
  mv "$f" "$t/unused/"
 fi
done
echo "Excluded $(find "$t/unused" -type f |wc -l) ROS libraries"
run after "$PWD/examples/configs/robot-a.xml"
cat "$t/after.log"
if grep -E '"/opt/ros/.+"[^=]*= [0-9]+' "$t/after.trace"; then exit 1; fi
du -sb "$d"
tar -C "$d" -czf "$t/small.tgz" .
tar -C "$d" -cJf "$t/small.tar.xz" .
stat -c '%s %n' "$t"/small.*
mkdir "$t/new"
tar -C "$t/new" -xJf "$t/small.tar.xz"
(cd "$t/new"; timeout 15 ./ros4d launch start.ros4d --domain 88) > "$t/final.log"
[[ $(grep -c 'PASS start=' "$t/final.log") == 4 ]]
cp "$t/small.tar.xz" dist/ros4d-events-trimmed-cyclone-amd64.tar.xz
