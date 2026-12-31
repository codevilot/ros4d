# Package ROS4D for deployment

[한국어](ko/pack.md) · [Build requirements](build.md) · [Launch plans](launch.md)

Choose the output that matches the target.

| Goal | Tool | Output |
|---|---|---|
| Install a reusable ROS4D runtime on Ubuntu | `install-ros4d` | A DEB with selected runtime features |
| Ship C++ nodes from an existing workspace | `ros4d pack` | A directory containing nodes and one DDS backend |
| Share a target runtime between several applications | `ros4d pack --shared` | Application files and a runtime requirements file |
| Run a fixed launch sequence without Python | `pack-plan.sh` | An archive with the selected nodes and plan |

## Select an installation profile

Start with a [standard build](build.md). The installer runs on the build machine and requires Python 3 and dpkg-deb. Preview the English menu without saving a file or installing packages.

```bash
build/release/install-ros4d --dry-run
```

The C++ runtime is always included. Choose the DDS backend, Launch support and examples. The menu shows the estimated payload before confirmation. Host dependencies and disk allocation can increase the installed size.

| Option | Choices | Default |
|---|---|---|
| `--dds` | `cyclone`, `fast`, `both` | Interactive menu, first choice Cyclone DDS |
| `--launch` | `none`, `host`, `bundled` | `none` |
| `--examples` | Include example nodes if built | Off |
| `-o` | New path ending in .deb | Generated name in the build's custom directory |
| `--install` | Invoke APT on this machine after building | Off |

Run the installer as a regular user. Supplying `--dds` skips the menu. APT can still request confirmation or administrator privileges. The host option requires Python 3.12 on the target. The bundled option includes Python for Launch.

```bash
# Build a DEB interactively
build/release/install-ros4d

# Build a different configuration without prompts
build/release/install-ros4d --dds fast --launch bundled --examples -o build/robot.deb
```

Copy the DEB to the target. To install the second example and check its contents, run the following in the directory containing the file.

```bash
sudo apt install ./robot.deb
ros4d pkg executables ros4d_examples
ros4d run ros4d_examples probe --rmw fast
```

The package name is `ros4d-custom`. A DEB contains a fixed selection. Rebuild with a fresh output name to change it. Stock runtime profiles and the separate examples package conflict with this package. The installer uses APT with `--no-remove` and refuses to remove conflicting packages automatically.

## Bundle an application

Use a trusted Jazzy install tree. Packaging requires /usr/bin/python3 and binutils on the build machine. From the repository root, follow the [colcon quickstart](quickstart.md) to build the sample workspace. For a real workspace, replace ./install with its install directory.

```bash
build/release/portable/ros4d pack ./install --dds cyclone -o build/robot
build/robot/ros4d run ros4d_examples probe --rmw cyclone
build/robot/ros4d launch ros4d_examples demo.launch.py --rmw cyclone
tar -C build/robot -czf build/robot.tar.gz .
```

Skip the first command if the quickstart already created build/robot. Expect `PASS start=40 Reading=41 workers=2` for the probe and start=42 for Launch. Copy the entire directory or extract the archive on the target. Preserve symlinks.

```bash
build/release/portable/ros4d pack ./install --dds fast --no-launch -o build/robot-fast
build/robot-fast/ros4d run ros4d_examples probe --rmw fast
```

The default output is ./ros4d-bundle. Existing paths are never overwritten. Use a new output for each backend. The standard profile bundles Python for Launch. Lean uses host Python 3.12. Minimal cannot pack applications.

### What the packer collects

- Both isolated and merged installs are supported. The packer collects ELF executables in `lib/<package>`, shared libraries directly under lib, ament index entries and package share files. It copies file symlink targets and rejects conflicting names.
- All packages in the install tree are considered. Some development files and environment hooks are excluded. Review credentials, configuration files and private paths before distribution.
- Add missing DT_NEEDED libraries to the workspace lib directory and repack. Verify ABI, RPATH, dynamically loaded plugins and device access on the target. Python nodes are unsupported.

### Reproduce the size measurements

Run `python3 tests/measure-bundles.py build/release --scratch` with local Docker. The test uses the CMake-installed example and checks all four bundles in an empty container. These figures use `du -sb` and decimal MB on Ubuntu 24.04 amd64.

| DDS | With Launch | Run only |
|---|---:|---:|
| Cyclone DDS | 44.07 MB | 29.04 MB |
| Fast DDS | 54.22 MB | 39.18 MB |


## Share a runtime

Install a runtime that supports `--bundle` once on the target. The packer and runtime must have the same ROS4D version, architecture and compatible Jazzy ABI. Use the same build on both machines if possible. The target must provide the requested DDS backend. A minimal benchmark installation cannot host an application.

```bash
# Build machine
ros4d pack ./install --shared --dds cyclone -o robot-app

# Target machine, after copying robot-app
ros4d --bundle robot-app pkg executables
ros4d --bundle robot-app check
ros4d --bundle robot-app run my_robot controller
ros4d --bundle robot-app launch my_robot bringup.launch.py
```

Replace the package and executable names with entries from the listing. The application directory contains app/, ros/ and ros4d.shared. No runtime files are downloaded or copied. A shared bundle fixes its DDS backend. Explicitly selecting another backend fails. If an existing context contains Cyclone XML, pass `--no-dds-config` when running Fast DDS.

Shared mode keeps workspace libraries. It reports missing direct link dependencies at pack time and defers resolving them to the target. The loader uses the DDS, application, runtime and system library directories, then the supplied library directories, then its normal system search. ELF RPATH and RUNPATH can affect resolution. ROS4D replaces inherited LD_LIBRARY_PATH. Use trusted absolute paths only.

```bash
# Declare a plugin loaded with dlopen. Repeat --require-lib for other plugins.
ros4d pack ./install --shared --dds cyclone --require-lib libvendor.so -o vendor-app
ros4d --bundle vendor-app --lib-dir /opt/vendor/lib check
ros4d --bundle vendor-app --lib-dir /opt/vendor/lib run my_robot controller
```

Repeat `--lib-dir` before the command to add multiple directories. The paths apply to that invocation only. The target check invokes the bundled dynamic loader on the application, workspace libraries and declared plugins. Declared plugin files must be in a bundle directory, an explicit library directory, /usr/lib/x86_64-linux-gnu or /usr/lib. Use an explicit directory for other locations.

Check only trusted bundles. A successful check cannot prove ABI compatibility, discover arbitrary runtime plugins or confirm device access. Run a functional test on the target. Shared mode supports dynamic Launch with a Launch-capable runtime unless packaged with `--no-launch`. Frozen plans still require the standalone workflow.
