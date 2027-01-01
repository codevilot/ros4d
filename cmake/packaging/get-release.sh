#!/usr/bin/env bash
# Download and authenticate as an ordinary user. Elevate only to install a verified snapshot.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
version=$(awk -F'"' '/^version = / {print $2;exit}' "$here/../../Cargo.toml")
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
repo=codevilot/ros4d
key="$here/keys/v$version.gpg"
case ${1:-} in
  download|apt|verify) mode=$1 ;;
  *) echo "Usage: $0 download|verify|apt [DIRECTORY]" >&2; exit 2 ;;
esac
dir=${2:-"dist/v$version"}
if [[ ! -s $key ]]; then echo "No pinned release key for v$version in this checkout." >&2; exit 1; fi
if [[ $mode == download || ( $mode == apt && ! -e $dir ) ]]; then
  if [[ -e $dir || -L $dir ]]; then
    echo "Destination already exists. Verify it or choose a fresh directory: $dir" >&2
    exit 1
  fi
  mkdir -p "$(dirname "$dir")"
  # Publish only complete, authenticated downloads on the same filesystem.
  stage=$(mktemp -d -- "${dir%/}.partial.XXXXXXXX")
  trap 'find "$stage" -depth -delete' EXIT
  gh release download "v$version" -R "$repo" -D "$stage" \
    -p 'ros4d*_amd64.deb' -p Packages -p InRelease -p SHA256SUMS -p SHA256SUMS.asc
  "$here/get-release.sh" verify "$stage" >/dev/null
  mv -T -- "$stage" "$dir"
  trap - EXIT
  if [[ $mode == download ]]; then
    echo "Verified ROS4D $version in $dir"
    exit 0
  fi
fi
cd "$dir"
gpgv --keyring "$key" SHA256SUMS.asc SHA256SUMS
gpgv --keyring "$key" InRelease
files=("ros4d_${version}_amd64.deb" "ros4d-examples_${version}_amd64.deb" Packages InRelease)
for item in "${files[@]}"; do
  [[ -f $item && ! -L $item ]] || { echo "Missing regular file: $item" >&2; exit 1; }
done
diff -u <(printf '%s\n' "${files[@]}" | LC_ALL=C sort) <(awk '{print $2}' SHA256SUMS | LC_ALL=C sort)
sha256sum --strict -c SHA256SUMS
echo "Verified ROS4D $version in $PWD"
if [[ $mode == apt ]]; then
  elevate=()
  if (( EUID )); then elevate=(sudo); fi
  dest="/var/lib/ros4d-apt/v$version"
  ring="/etc/apt/keyrings/ros4d-$version.gpg"
  "${elevate[@]}" install -d -m 755 "$dest" /etc/apt/keyrings
  "${elevate[@]}" install -m 644 "$key" "$ring"
  "${elevate[@]}" install -m 644 "${files[@]}" "$dest/"
  echo "deb [arch=amd64 signed-by=$ring] file:$dest ./" | "${elevate[@]}" tee /etc/apt/sources.list.d/ros4d.list
  "${elevate[@]}" apt-get update -o APT::Update::Error-Mode=any -o Dir::Etc::sourcelist=sources.list.d/ros4d.list -o Dir::Etc::sourceparts=-
  echo 'Install with: sudo apt install ros4d ros4d-examples'
fi
