#!/bin/bash
set -eo pipefail
prefix=$1
out=$2
examples=$3
source "$prefix/setup.bash"
for project in tests/benchmarks examples/ros4d_examples; do
  if [[ $project != tests/benchmarks && $examples == OFF ]]; then continue; fi
  dir="$out/obj/$project"
  /usr/bin/cmake -S "$project" -B "$dir" -DCMAKE_BUILD_TYPE=Release -DCMAKE_BUILD_RPATH_USE_ORIGIN=ON \
    -DPython3_EXECUTABLE=/usr/bin/python3 -DCMAKE_INSTALL_PREFIX="$out/fixtures"
  /usr/bin/cmake --build "$dir" --parallel 4
  /usr/bin/cmake --install "$dir" --strip
done
