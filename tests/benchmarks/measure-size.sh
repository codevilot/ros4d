#!/bin/bash
# Linux amd64, Jazzy. All experimental libraries stay in a private build tree.
set -euo pipefail
cd "$(dirname "$0")/../.."
t=$(mktemp -d)
trap 'find "$t" -depth -delete' EXIT
mkdir -p tests/benchmarks/experiments
curl -fsSL https://codeload.github.com/eclipse-cyclonedds/cyclonedds/tar.gz/refs/tags/0.10.5 -o "$t/src.tgz"
echo "ec3ec898c52b02f939a969cd1a276e219420e5e8419b21cea276db35b4821848  $t/src.tgz" | sha256sum -c -
tar xzf "$t/src.tgz" -C "$t"
for ssl in OFF ON; do
 /usr/bin/cmake -S "$t/cyclonedds-0.10.5" -B "$t/build-$ssl" -DCMAKE_BUILD_TYPE=MinSizeRel -DBUILD_IDLC=OFF -DBUILD_DDSPERF=OFF -DENABLE_SHM=OFF -DENABLE_SSL=$ssl -DENABLE_SECURITY=$ssl -DENABLE_LTO=ON >/dev/null
 /usr/bin/cmake --build "$t/build-$ssl" --target ddsc -j6 >/dev/null
done
cmake -S . -B "$t/minbuild" -DROS4D_PROFILE=minimal
cmake --build "$t/minbuild"
cp -a "$t/minbuild/portable" "$t/min"
set +u
source /opt/ros/jazzy/setup.bash
set -u
g++ -std=c++17 -Os -flto -ffunction-sections -fdata-sections -Wl,--gc-sections $(printf ' -I%s' /opt/ros/jazzy/include/*/) tests/benchmarks/bench.cpp -L/opt/ros/jazzy/lib -lrclcpp -lstd_msgs__rosidl_typesupport_cpp -lrcutils -lrmw -lstatistics_msgs__rosidl_typesupport_cpp -llibstatistics_collector -lrcl -ltracetools -lrcl_interfaces__rosidl_typesupport_cpp -lrosidl_runtime_c -s -o "$t/small"
stat -c '%s %n' "$t/small" "$t/min/app/bench"
mkdir "$t/core"
cp -a "$t/min/." "$t/core/"
# Add only the four example executables and their service/action dependencies.
cp portable/app/{add_two_ints,fibonacci_action}_{server,client} "$t/core/app/"
cp portable/ros/lib{class_loader,console_bridge,add_two_ints_server_library,action_tutorials,rcl_action,rclcpp_action}*.so* "$t/core/ros/"
cp portable/ros/lib{example_interfaces,action_msgs,unique_identifier_msgs}__rosidl_*.so "$t/core/ros/"
echo 'profile,dds,bytes,tgz_bytes' > tests/benchmarks/experiments/sizes.csv
for profile in min core cpp; do
 src="$t/$profile"
 if [[ $profile == cpp ]];then src=portable;fi
 for variant in original noshm local; do
  d="$t/$profile-$variant"
  mkdir "$d"
  cp -a "$src"/{app,ros,cyclone,system,run,ros4d} "$d/"
  if [[ $variant != original ]]; then
   ssl=ON
   if [[ $variant == local ]];then
    ssl=OFF
    unlink "$d/system/libcrypto.so.3"
    unlink "$d/system/libssl.so.3"
   fi
   for f in "$d"/cyclone/libiceoryx* "$d"/system/{libtinyxml2.so.10,libacl.so.1}; do unlink "$f";done
   cp -L "$t/build-$ssl/lib/libddsc.so.0" "$d/cyclone/"
   strip --strip-unneeded "$d/cyclone/libddsc.so.0"
  fi
  bytes=$(du -sb "$d"|cut -f1)
  tgz=$(tar -C "$d" -czf - .|wc -c)
  echo "$profile,$variant,$bytes,$tgz" |tee -a tests/benchmarks/experiments/sizes.csv
 done
done
cp -a "$t/min-local" "$t/sizeopt"
cp "$t/small" "$t/sizeopt/app/bench"
echo "min,local-Os,$(du -sb "$t/sizeopt"|cut -f1),$(tar -C "$t/sizeopt" -czf - .|wc -c)"|tee -a tests/benchmarks/experiments/sizes.csv

verify_variants(){
  ulimit -c 0
  run=(env -i HOME="$t" PATH=/usr/bin:/bin BENCH_DOMAIN_ID=91)
  for payload in 64 1048576; do
   for variant in min-original min-noshm min-local sizeopt; do
    d="$t/$variant"
    echo "$variant $payload"
    "${run[@]}" "$d/run" cyclone >"$t/rx" &
    pid=$!
    sleep 0.5
    if ! kill -0 "$pid"; then wait "$pid";exit 1;fi
    awk '$6 ~ /^\// && $6 !~ /^\/dev\/shm\// {print $6}' /proc/$pid/maps |sort -u > "$t/maps"
    if grep -vF "$d/" "$t/maps"; then exit 1;fi
    "${run[@]}" "$d/run" cyclone "$payload"
    wait "$pid"
    cat "$t/rx"
   done
  done
}
verify_variants |tee tests/benchmarks/experiments/bench.log
export TEST_RMWS=cyclone
{
  python3 tests/integration.py "$t/core-local" Integration.test_examples
  python3 tests/integration.py "$t/cpp-local" Integration.test_runtime
  "$t/cpp-local/ros4d" run probe --domain 86 --rmw cyclone -- --ros-args -p start:=41
} 2>&1 |tee tests/benchmarks/experiments/extra.log
