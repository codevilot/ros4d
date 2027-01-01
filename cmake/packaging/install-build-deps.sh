#!/usr/bin/env bash
# Run as the user who will build ROS4D. Only APT operations need elevation.
set -euo pipefail
case ${1:-} in
  --dry-run) preview=1 ;;
  '') preview=0 ;;
  *) echo "Usage: $0 [--dry-run]" >&2; exit 2 ;;
esac
source /etc/os-release
if [[ $ID != ubuntu || $VERSION_ID != 24.04 || $(dpkg --print-architecture) != amd64 ]]; then
  echo 'The supported build host is Ubuntu 24.04 amd64.' >&2
  exit 1
fi
as_root=()
if (( EUID )); then as_root=(sudo); fi
run() {
  if (( preview )); then printf '%q ' "$@"; printf '\n'; else "$@"; fi
}
apt() { run "${as_root[@]}" apt-get "$@"; }
apt update
apt --no-remove install -y ca-certificates curl
if ! apt-cache show ros-jazzy-desktop >/dev/null 2>&1; then
  # Official ROS repository configuration for Noble. Pin both version and bytes.
  folder=$(mktemp -d)
  trap 'rm -f "$folder/ros2-apt-source.deb"; rmdir "$folder"' EXIT
  file="$folder/ros2-apt-source.deb"
  run curl --fail --location --proto '=https' --proto-redir '=https' -o "$file" \
    https://github.com/ros-infrastructure/ros-apt-source/releases/download/1.3.0/ros2-apt-source_1.3.0.noble_all.deb
  if (( ! preview )); then
    echo "f31d84adf5054c7d60ded0e82c0f776a77ea33af53d08f40b9ad7c94cca55296  $file" | sha256sum -c -
  fi
  apt --no-remove install -y "$file"
  apt update
fi
packages=(build-essential cmake binutils dpkg-dev apt-utils gnupg git libtinyxml2-dev
          python3-colcon-common-extensions python3-lark python3-packaging python3-yaml
          ros-jazzy-desktop ros-jazzy-rmw-cyclonedds-cpp ros-jazzy-rmw-fastrtps-cpp
          ros-jazzy-examples-rclcpp-minimal-timer ros-jazzy-intra-process-demo
          ros-jazzy-action-tutorials-cpp ros-jazzy-lifecycle)
if ! command -v rustup >/dev/null; then packages+=(rustup); fi
apt --no-remove install -y "${packages[@]}"
run rustup toolchain install 1.90.0 --no-self-update --profile minimal --component clippy,rustfmt
echo 'Build with: export RUSTUP_TOOLCHAIN=1.90.0'
