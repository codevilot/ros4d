# Install ROS4D on Ubuntu 24.04 amd64

Choose **source** to build applications or change ROS4D. Choose **prebuilt packages** to run the published examples or host shared applications. A standalone application made with `ros4d pack` only needs its complete directory on the target.

## Get the source

For a private repository, use a GitHub account with read access. Authenticate on the development machine only. You can skip login if `gh auth status` shows the right account.

```bash
sudo apt update
sudo apt install git gh
gh auth login --hostname github.com --git-protocol https --web
git -c credential.helper= -c 'credential.helper=!gh auth git-credential' clone https://github.com/codevilot/ros4d.git
cd ros4d
```

For a public repository or an already configured Git environment, use `git clone https://github.com/codevilot/ros4d.git` and then `cd ros4d`. If GitHub returns “Repository not found”, check the account and repository access first.

## Build from source

Run as the user who will build ROS4D. Start with Ubuntu Noble amd64 and the Universe repository enabled. The helper installs Jazzy Desktop, both DDS backends, build tools and the Rust 1.90.0 toolchain. If Jazzy is unavailable, it verifies and installs a pinned [ROS APT source package](https://github.com/ros-infrastructure/ros-apt-source/releases/tag/1.3.0). Review your existing ROS and Rust setup first. The helper refuses APT operations that remove packages.

```bash
./cmake/packaging/install-build-deps.sh --dry-run
./cmake/packaging/install-build-deps.sh
export RUSTUP_TOOLCHAIN=1.90.0
cmake -S . -B build/release
cmake --build build/release --parallel 3
build/release/portable/ros4d run ros4d_examples probe --rmw cyclone
```

Expect `PASS start=40 Reading=41 workers=2`. If a distribution Cargo package conflicts with rustup, use a separate build environment or an existing compatible Rust toolchain. See [manual prerequisites](build.md) and [packaging](pack.md).

## Install a prebuilt release

Use a trusted checkout of the **same release tag** as the packages. The public key in the checkout authenticates both the checksums and APT metadata. Do not import a key from an unverified download. The download command uses an authenticated GitHub CLI on the development machine. It requires gpgv and a fresh output directory.

```bash
git switch --detach v0.1.0
./cmake/packaging/get-release.sh download
```

For a different target, transfer the verified files and a copy of the trusted verification helper. This example creates an offline kit without Git history or credentials.

```bash
tar -czf ros4d-kit.tar.gz Cargo.toml cmake/packaging/get-release.sh cmake/packaging/keys dist/v0.1.0
```

On the target, copy the archive to an empty directory and extract it there. Keep the original tag or key fingerprint available through a trusted channel.

```bash
tar -xzf ros4d-kit.tar.gz
./cmake/packaging/get-release.sh verify
```

Choose one of the following installation methods.

### Direct DEB installation

```bash
sudo apt install ./dist/v0.1.0/ros4d_0.1.0_amd64.deb ./dist/v0.1.0/ros4d-examples_0.1.0_amd64.deb
```

### Signed APT snapshot

```bash
./cmake/packaging/get-release.sh apt
sudo apt install ros4d ros4d-examples
```

This registers a local, versioned APT repository at `/var/lib/ros4d-apt/v0.1.0`. APT checks the signed index against the scoped key in /etc/apt/keyrings. The target needs neither a GitHub token nor network access to read the snapshot. Running apt update alone will not fetch a new release from GitHub. To update, repeat the download and registration steps from the new tag.

The standard runtime includes both backends and Python for Launch. The examples package is optional. The source-only [custom installer](pack.md#select-an-installation-profile) lets you select a smaller subset. Packaging your own workspace additionally requires Python 3 and binutils on the build host.

## Check the installation

```bash
ros4d --version
ros4d pkg list
# Requires ros4d-examples
ros4d run ros4d_examples probe --rmw cyclone
ros4d launch ros4d_examples demo.launch.py --rmw fast
```

Expect start=40 for the probe and start=42 for Launch. If an earlier local build reports the same version, compare `command -v ros4d` with /usr/bin/ros4d. To remove both packages, run `sudo apt remove ros4d-examples ros4d`. If you registered the snapshot, remove its source entry /etc/apt/sources.list.d/ros4d.list before deleting its versioned directory and key.
