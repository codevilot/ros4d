# Contributing to ROS4D

ROS4D uses the Apache License 2.0. Keep changes focused, add a regression test for behavior changes and submit only material you are authorized to share.

Build on Ubuntu 24.04 amd64 with ROS 2 Jazzy. Follow the [quickstart](docs/quickstart.md) and run the following from the source root.

```bash
cargo fmt --check
cargo clippy --locked --all-targets -- -D warnings
ctest --test-dir build/release --output-on-failure
python3 tests/scratch.py build/release/portable
```

The last test requires a local Docker daemon. It runs the custom message probe in an empty container. Keep tests on localhost with no robot hardware attached. Avoid concurrent integration runs on the same DDS domains.

For a full local package check, choose a new output directory and run `python3 tests/verify.py build/all-checks --matrix`. Include the architecture, ROS distribution, DDS backend, profile, failing command and expected output in a bug report. Remove private paths, credentials, network identifiers and robot data.
