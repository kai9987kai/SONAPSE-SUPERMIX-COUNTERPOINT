# Deployment accounting

The [first registered targeted artifact](../runs/v1/11/targeted.cpt) contains a CPT1 header and nine rows. Its SHA-256 is `6ba36f3705473a627d2a3efad943903cb8e3455b6349bf14eafd3d3e838afb6c`. All five oracle-labelled targeted, predictive, exhaustive and bounded-search tables have that same digest. No encoder, learned array or runtime teacher is built into the interpreter. It loads a separate 52-byte sensor adapter when requested.

## Measured Windows builds

The host was a Snapdragon X Plus with eight CPU cores at 3.30 GHz, Windows 11 build 28120. [ARM64 receipt](../runs/arm64/parity.json) uses Zig 0.17.1 with Clang 22.1.8. [x64 receipt](../runs/x64/parity.json) uses MSYS2 GCC 15.2.0 under Windows emulation. Both compile C99 with optimization level 2 and capacity nine.

| Bytes | Native ARM64 | Emulated x64 |
|---|---:|---:|
| Table payload | 234 | 234 |
| Parsed-in-place header | 8 | 8 |
| Input lookup | 52 | 52 |
| Persistent controller ID | 1 | 1 |
| Input cursor | 4 | 4 |
| Serialized restart record | 13 | 13 |
| Compiler application stack estimate, including scratch | 224 | 272 |
| **Conservative incremental sum** | **536** | **584** |
| Executable | 17,408 | 19,968 |
| **Standalone files for one renderer** | **17,702** | **20,262** |
| Observed peak process working set | 6,184,960 | 11,415,552 |

The standalone sum includes the executable, header, table and one lookup. The live state, cursor and checkpoint are charged again in the incremental estimate even when registers or stack frames cover them. The static arrays total 294 bytes. There is no explicit application heap allocation. The host, loader and C library use additional memory, including file buffers. The 4 KiB gate concerns incremental storage only. Actual isolated scratch high-water, deployment on a microcontroller and WASM were unmeasured.

| Batch-average ns/event, p50 / p95 | Canonical | R0 | R1 |
|---|---:|---:|---:|
| ARM64 | 5.41 / 6.46 | 4.94 / 6.46 | 5.25 / 7.30 |
| x64 on ARM | 6.99 / 10.44 | 7.30 / 11.19 | 6.46 / 8.83 |

Each cell uses 31 post-warmup samples of an in-memory loop, excluding parsing, file I/O and startup. Other CPU work could run concurrently. The numbers are descriptive and cannot rank architectures. See [runtime notes](runtime.md) for flags and exact measurement scope.

Both builds covered 117 reachable state/event cells and all four renderer variants. Each of the three views ran 3,608 fixture ticks, including 504 resets. Fresh processes resumed at cursor 2,288, state 8. All 28 malformed-input checks per build rejected the input. A separate replay used 99,840 archived ticks and 2,016 episode-boundary resets per view, matching every next state and output in [ARM64](../runs/arm64/archived.json) and [x64](../runs/x64/archived.json). Fixtures and archived streams serve different checks.

## Size caps and neural accounting

| Artifact | Stored B | 256 B | 512 B | 1,024 B |
|---|---:|:---:|:---:|:---:|
| Four-state CPT1 | 112 | yes | yes | yes |
| Six-state CPT1 | 164 | yes | yes | yes |
| Nine-state CPT1 | 242 | yes | yes | yes |
| Reactive lookup | 10 | yes | yes | yes |
| Empirical four-gram or shuffled lookup | 1,341 | no | no | no |
| GRU with signed int8 storage | 1,054 | no | no | no |
| GRU with float32 storage | 4,102 | no | no | no |

These columns classify serialized artifacts. The fixed decoder always costs another 52 bytes in the incremental budget. A nine-state table with its adapter is 294 bytes before scratch or restart state. The smaller rows are post-fit compression controls. The code-only rule, four-token baseline and lookup variants were evaluated in Python. A native package size or timing for these controls is unmeasured.

The direct GRU has 1,024 parameters. Float files use 4,096 weight bytes plus a 6-byte header. Int8 files use 1,024 weight bytes, six 4-byte scales and the same header. Both executions use 4,096 bytes of float parameters, a 48-byte hidden vector per live history and 52 bytes per one-hot float vector. Actual PyTorch batches also allocate padded input, intermediates, output and framework buffers. No total neural peak RAM or native latency was measured. This is a storage experiment with float inference.
