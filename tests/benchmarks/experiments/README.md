# Jazzy bundle size experiments on Linux amd64

[한국어](README.ko.md) · [Current deployment measurements](../../../docs/pack.md)

Run `./tests/benchmarks/measure-size.sh` from the project root with an existing portable directory. Install the [build dependencies](../../../docs/build.md), curl, binutils and CMake. The script downloads Cyclone DDS 0.10.5, verifies its checksum and builds temporary variants. Keep localhost domains 91, 108, 89 and 86 free.

## How to read the results

- sizes.csv records apparent bytes from du -sb, including directories and links, and gzip archive bytes. Disk allocation differs.
- min contains bench. core adds four service and action examples. cpp uses the C++ examples without Fast DDS or Launch.
- original uses the distribution libraries. noshm uses MinSizeRel, LTO and stripping without shared memory. local also omits OpenSSL and DDS Security. Both experimental builds omit unused libtinyxml2 and libacl. The tests do not package security plugins or credentials or verify secure communication.
- local-Os recompiles only the benchmark with size optimization, LTO and unused section removal. Use local variants only for isolated experiments.
- bench.log records a single run of 100 samples per payload size for four min variants. Two localhost processes use Best Effort at about 30 Hz and depth 1. PSS is in KiB and latency is in microseconds. The sizeopt label refers to local-Os.
- extra.log covers services and actions on core-local plus TF2, custom messages, parameters and two executor threads on cpp-local. Lifecycle and component checks cover startup only.

Logs and sizes.csv remain local. The script leaves the original bundle unchanged.
