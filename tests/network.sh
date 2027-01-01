#!/usr/bin/env bash
# Local images only. Pass --jazzy to test both directions against host Jazzy.
set -euo pipefail
bundle=$(realpath -e "${1:?Pass a standard portable bundle}")
prefix=/opt/ros/jazzy
lib=$prefix/lib
tmp=$(mktemp -d)
name="ros4d-${tmp##*.}"
net=
cleanup() {
  if [[ -n $net ]]; then
    docker rm -f "$name-server" "$name-client" >/dev/null 2>&1 || :
    docker network rm "$net" >/dev/null
  fi
  find "$tmp" -depth -delete
}
trap cleanup EXIT
pairs=(bundle-bundle)
if [[ ${2:-} == --jazzy ]]; then
  pairs+=(jazzy-bundle bundle-jazzy)
  # Supply stock nodes with their host system dependencies, independent of ROS4D.
  LD_LIBRARY_PATH="$lib:$lib/x86_64-linux-gnu" ldd \
    "$lib"/demo_nodes_cpp/add_two_ints_{server,client} \
    "$lib"/lib{rmw_cyclonedds_cpp,rmw_fastrtps_cpp,rcl_logging_spdlog}.so |
    awk '$3 ~ /^\/(usr\/)?lib\// {print $3}' | sort -u | xargs -r cp -Lt "$tmp"
fi
net=$(docker network create --internal "$name")
opts=(--network "$net" --pull never)
for kind in cyclone fast; do
  rmw=rmw_cyclonedds_cpp
  if [[ $kind == fast ]]; then rmw=rmw_fastrtps_cpp; fi
  for pair in "${pairs[@]}"; do
    for role in server client; do
      node=add_two_ints_$role
      side=${pair%-*}
      if [[ $role == client ]]; then side=${pair#*-}; fi
      if [[ $side == jazzy ]]; then
        cmd=(-v "$prefix:$prefix:ro" -v "$tmp:/syslibs:ro"
          -e "LD_LIBRARY_PATH=$lib:$lib/x86_64-linux-gnu:/syslibs"
          -e "AMENT_PREFIX_PATH=$prefix" -e "RMW_IMPLEMENTATION=$rmw"
          -e ROS_DOMAIN_ID=67 -e ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET
          ubuntu:24.04 "$lib/demo_nodes_cpp/$node")
      else
        cmd=(-v "$bundle:/bundle:ro" ubuntu:24.04 /bundle/ros4d run "$node"
          --rmw "$kind" --domain 67 --discovery subnet)
      fi
      if [[ $role == server ]]; then
        docker run -d --name "$name-server" "${opts[@]}" "${cmd[@]}" >/dev/null
      else
        if ! timeout 25 docker run --rm --name "$name-client" "${opts[@]}" "${cmd[@]}" >"$tmp/client.log" 2>&1 ||
          ! grep -F 'Result of add_two_ints: 5' "$tmp/client.log"; then
          cat "$tmp/client.log" >&2
          docker logs "$name-server" >&2
          exit 1
        fi
      fi
    done
    docker rm -f "$name-server" >/dev/null
    echo "$kind $pair service OK"
  done
done
