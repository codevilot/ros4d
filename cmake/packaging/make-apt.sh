#!/usr/bin/env bash
# Build a signed flat repository from tests/verify.py's standard build.
set -euo pipefail
if (( $# != 3 )); then
  echo "Usage: $0 BUILD NEW_DIRECTORY GPG_SIGNING_FINGERPRINT" >&2
  exit 2
fi
build=$(realpath -e "$1")
out=$(realpath -m "$2")
key=$3
[[ $key =~ ^[0-9a-fA-F]{40,64}$ ]] || { echo 'Expected a full signing fingerprint' >&2; exit 2; }
version=$("$build/runtime/ros4d" --version | cut -d' ' -f2)
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
umask 022
mkdir "$out"
cd "$out"
for pkg in ros4d ros4d-examples; do
  deb="${pkg}_${version}_amd64.deb"
  test "$(dpkg-deb -f "$build/$deb" Package)" = "$pkg"
  test "$(dpkg-deb -f "$build/$deb" Architecture)" = amd64
  test "$(dpkg-deb -f "$build/$deb" Version)" = "$version"
  install -m 644 "$build/$deb" .
done
apt-ftparchive packages . > Packages
apt-ftparchive -o APT::FTPArchive::Release::Origin=ROS4D \
  -o APT::FTPArchive::Release::Label=ROS4D \
  -o APT::FTPArchive::Release::Architectures=amd64 \
  -o APT::FTPArchive::Release::Version="$version" release . > Release
gpg --batch --local-user "$key" --digest-algo SHA256 --clearsign -o InRelease Release
gpg --batch --export-options export-minimal --export "$key" > ros4d.gpg
gpgv --keyring "$out/ros4d.gpg" InRelease
sha256sum *.deb Packages InRelease > SHA256SUMS
gpg --batch --local-user "$key" --digest-algo SHA256 --armor --detach-sign SHA256SUMS
