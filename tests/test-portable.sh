#!/bin/bash
set -eo pipefail
root=$(realpath "${1:-portable}")
tmp=$(mktemp -d)
trap 'find "$tmp" -depth -delete' EXIT
for kind in cyclone fast; do
 echo "host $kind"
 run=(env -i ROS4D_TEST_RELIABLE=1 HOME="$tmp" PATH=/usr/bin:/bin "$root/run" "$kind")
 "${run[@]}" > "$tmp/rx" &
 pid=$!
 sleep .6
 awk '$6 ~ /^\// && $6 !~ /^\/dev\/shm\// {print $6}' /proc/$pid/maps | sort -u > "$tmp/paths"
 if grep -vF "$root/" "$tmp/paths"; then exit 1; fi
 grep "librmw_.*dds_cpp.so\|librmw_fastrtps_cpp.so" "$tmp/paths"
 "${run[@]}" 64
 wait "$pid"
 cat "$tmp/rx"
 grep -q '^rx 100 ' "$tmp/rx"
 if [[ ${DOCKER_TEST:-0} == 1 ]]; then
   echo "docker $kind"
   mounts=()
   for name in run app ros system "$kind"; do mounts+=(-v "$root/$name:/bundle/$name:ro"); done
   docker run --rm -e ROS4D_TEST_RELIABLE=1 --network none "${mounts[@]}" alpine@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e sh -ec '/bundle/run "$1" & pid=$!; sleep 1; /bundle/run "$1" 64; wait "$pid"' sh "$kind" |tee "$tmp/container"
   grep -q '^rx 100 ' "$tmp/container"
 fi
done
