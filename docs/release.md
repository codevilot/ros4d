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

## Signed snapshots

After the standard package checks, use a release-specific GPG signing key and a new output directory. Set VERSION to the Cargo version and SIGNING_FINGERPRINT to the full fingerprint.

```bash
mkdir -p dist
out="dist/v$VERSION"
./cmake/packaging/make-apt.sh build/qa-release "$out" "$SIGNING_FINGERPRINT"
install -m 644 "$out/ros4d.gpg" "cmake/packaging/keys/v$VERSION.gpg"
./cmake/packaging/get-release.sh verify "$out"
```

Review and commit only the public key alongside the release changes. Keep secret keys outside the checkout. After CI passes on that commit, tag it and attach the two DEBs, Packages, InRelease, Release, ros4d.gpg, SHA256SUMS and SHA256SUMS.asc to the approved release. Test the download from a fresh clone. Use a new version for any replacement packages.

Before changing repository visibility, review redistribution rights and source obligations for every release asset, including private previews. A local snapshot requires a fresh download for each version.
