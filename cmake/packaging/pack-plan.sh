#!/bin/bash
# Build a Python-free runtime containing one resolved launch plan.
set -euo pipefail
if (( $# < 2 )); then
 echo "Usage: $0 OUTPUT.tar.gz FILE [name:=value ...]" >&2
 exit 2
fi
archive=$(realpath -m "$1")
shift
if [[ -e $archive ]]; then echo "Already exists: $archive" >&2; exit 2; fi
here=$(cd "$(dirname "$0")/../.." && pwd)
src=${ROS4D_SOURCE:-${ROSS_SOURCE:-$here/portable}}
kind=${ROS4D_RMW:-${ROSS_RMW:-cyclone}}
[[ $kind == cyclone || $kind == fast ]] || exit 2
tmp=$(mktemp -d)
trap 'find "$tmp" -depth -delete' EXIT
root=$tmp/bundle
mkdir -p "$root/app"
"$src/ros4d" freeze "$root/start.ros4d" "$@" --rmw "$kind"
cp -a "$src"/{LICENSE,system,ros,run,fallback,ros4d,rosd,run-plan,dds-domain} "$src/$kind" "$root/"
for file in "$root"/start.ros4d/*.argv; do
 IFS= read -r -d '' app <"$file"
 [[ $app =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]*$ ]] || exit 2
 cp "$src/app/$app" "$root/app/"
done
# Omit package aliases for demo executables that were not selected.
find "$root/ros/lib" -xtype l -delete
du -sb "$root"
tar -C "$root" -czf "$tmp/delivery.tgz" .
mkdir -p "$(dirname "$archive")"
mv -n "$tmp/delivery.tgz" "$archive"
stat -c '%s %n' "$archive"
