#!/usr/bin/env bash
# Exercise APT resolution, package downloads and tamper detection without sudo.
set -euo pipefail
export LC_ALL=C
build=$(realpath -e "${1:?Pass the standard build directory after cpack}")
root=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'gpgconf --kill gpg-agent || :; find "$tmp" -depth -delete' EXIT
export GNUPGHOME="$tmp/gnupg"
mkdir -m 700 "$GNUPGHOME"
gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key \
  'ROS4D local test only' ed25519 sign 1d
fingerprint=$(gpg --with-colons --list-secret-keys | awk -F: '/^fpr:/ {print $10;exit}')
"$root/cmake/packaging/make-apt.sh" "$build" "$tmp/repo" "$fingerprint"
cd "$tmp"
mkdir -p empty checkout/cmake/packaging/keys lists/partial cache/archives/partial downloads
cp "$root/Cargo.toml" checkout/
cp "$root/cmake/packaging/get-release.sh" checkout/cmake/packaging/
version=$("$build/runtime/ros4d" --version | cut -d' ' -f2)
cp repo/ros4d.gpg "checkout/cmake/packaging/keys/v$version.gpg"
verify=("$tmp/checkout/cmake/packaging/get-release.sh" verify "$tmp/repo")
"${verify[@]}"
echo "deb [arch=amd64 signed-by=$tmp/repo/ros4d.gpg] file:$tmp/repo ./" > sources.list
touch status
apt=(apt-get -o "Dir::Etc::sourcelist=$tmp/sources.list" -o Dir::Etc::sourceparts=-
  -o "Dir::State::lists=$tmp/lists" -o "Dir::Cache=$tmp/cache" -o "Dir::State::status=$tmp/status"
  -o "APT::Sandbox::User=$(id -un)" -o Acquire::Languages=none
  -o APT::Update::Error-Mode=any)
# Ignore system hooks, including cache cleanup hooks in container images.
printf 'Dir::Etc::parts "%s/empty";\nDir::Etc::main "/dev/null";\n' "$tmp" >apt.conf
export APT_CONFIG="$tmp/apt.conf"
"${apt[@]}" update
"${apt[@]}" --simulate install ros4d-examples | tee simulate.log
grep -q '^Inst ros4d ' simulate.log
grep -q '^Inst ros4d-examples ' simulate.log
(cd downloads && "${apt[@]}" download ros4d ros4d-examples)
for pkg in ros4d ros4d-examples; do
  name="${pkg}_${version}_amd64.deb"
  cmp "repo/$name" "downloads/$name"
done
printf 'tampered' >>"repo/$name"
if "${verify[@]}" >bad.log 2>&1; then echo 'Accepted modified package' >&2; exit 1; fi
grep -q FAILED bad.log
echo 'Signed APT checks passed'
