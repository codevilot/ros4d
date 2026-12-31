# Security reporting

Keep vulnerability details out of public issues. If GitHub offers **Report a vulnerability** on the Security tab, use it to contact the maintainers privately. Otherwise ask @codevilot to establish a private channel before sending details. Leave credentials, private network addresses and robot logs out of that request.

Include the affected commit, OS, DDS backend and a minimal offline reproducer. Test with physical hardware disconnected.

## Trust boundaries

- Package trusted install trees only. The packer follows file symlinks and copies package resources. Inspect the output for private configuration.
- Python launch files can execute arbitrary code, including during freeze. Run only trusted files and plans.
- The loader provides no sandbox. Use an unprivileged account. Localhost discovery does not authenticate peers.
- Check library provenance and rebuild bundles when their dependencies need security updates.
