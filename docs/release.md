# Release checklist

[한국어](ko/release.md) · [Build and verification](build.md)

## Source release

- [ ] Confirm ownership and permission to publish all contributions under [Apache-2.0](../LICENSE).
- [ ] Verify maintainer contact details and a private [security reporting channel](../SECURITY.md).
- [ ] Check both CI jobs on the exact commit to publish. The workflow does not publish artifacts.
- [ ] Review tracked files and history for credentials, hardware settings, internal paths and generated files.

## Binary distribution

- [ ] Run `python3 tests/verify.py build/qa-release --matrix` with a new directory.
- [ ] Inspect unmatched entries in `build/qa-release/inventory/files.csv`, static dependencies, Python modules and workspace files. The Debian CycloneDX report covers only matched packages.
- [ ] Check redistribution terms and include all required notices with the delivered files.
- [ ] Run `python3 tests/measure-bundles.py build/qa-release --scratch` for both backends with and without Launch.
- [ ] Record the version, supported platforms, checksums, archive sizes and unpacked sizes separately.
