# Portable controller and live restore

The ISO C99 interpreter consumes immutable byte streams on disk. It uses no trained framework, network, random generator or environment state. Every call to the controller receives one memory ID and one event. A separate input pass checks the stream and binds saves to it. File length, checksum and cursor are invisible to the controller.

## Build and verify

Run from the project root. Replace **model.cpt** with a selected controller. Use a dedicated output directory. All commands run offline with a locally installed C toolchain.

~~~sh
python -m tools.parity --table model.cpt --out build/parity
python -m unittest discover -s tests -p test_portable.py
~~~

The harness accepts **--cc gcc**, **--cc clang**, a compiler path, or **--cc zig-arm64**. On Windows ARM with the ziglang Python package it defaults to an ARM64 Windows target. On other hosts it uses CC or discovers a local cc, gcc or clang. The Windows fallback also checks the MSYS2 UCRT64 installation. Check the actual target and CPU in **parity.json**. An x86-64 executable can run under emulation on ARM Windows.

For a manual build with GCC or Clang, use the following commands. Set CP_CAPACITY to the number of rows in the selected file to minimize the table buffer. Omitting the define reserves 39 rows. A Windows ARM64 build with Zig can replace **cc** with **python -m ziglang cc -target aarch64-windows-gnu**.

~~~sh
cc -std=c99 -pedantic -Wall -Wextra -Werror -O2 -s -DCP_CAPACITY=9 runtime/c99/controller.c -o controller
./controller model.cpt build/parity/events.bin live.bin -
./controller model.cpt build/parity/r1.bin head.bin build/parity/lookup.bin --save 17 pause.cps
./controller model.cpt build/parity/r1.bin tail.bin build/parity/lookup.bin --resume pause.cps
~~~

Use distinct paths for inputs, output and save files. The last invocation seeks to the saved position and computes new outputs from the saved memory. Concatenating **head.bin** and **tail.bin** must match **live.bin** byte for byte on the generated fixture. Reading the supplied **trace.bin** alone is playback.

## Binary formats

Each scalar is unsigned and multi-byte fields use little endian. No structure padding is serialized.

| File | Layout | Checks |
|---|---|---|
| controller.cpt | ASCII CPT1, four bytes for row count N, event count 13, initial ID 0 and flags 0. Then N rows of 13 pairs of next ID and output. | 8 + 26N bytes, N from 1 through 39 and within compiled capacity. All IDs less than N, outputs 0–3, event 12 always maps to (0, 0). |
| events.bin | Canonical IDs 0–12, one per tick. | Use a dash for the lookup argument. Seekable file of at most 2,147,483,647 bytes. |
| r0.bin, r1.bin | Each byte encodes four times the permuted ID plus variant 0–3. | Raw byte 0–51. The permutations come from data/manifest.json. |
| r0.lookup.bin, lookup.bin | Each of 52 bytes maps one raw byte to an ID. The second file is R1. | Exact size, every entry 0–12. The same CPT1 bytes are used with both adapters. |
| trace.bin | Pairs of next ID and output in tick order. | Compared at every tick including resets. No trace is needed to resume. |
| *.cps | ASCII CPS1, one memory ID, four-byte next input cursor, four-byte FNV-1a checksum. | Exact 13 bytes. ID and cursor must be in range. The checksum covers the table, raw-mode byte, lookup if present, entire event file and first nine save bytes, in that order. It detects accidental changes and provides no authentication. |

## Scope and cost

The Python checker directly parses the byte layout without importing the project codec, generator or oracle. Breadth-first access words visit every reachable state. Each is tested against all 13 events with all four renderer variants. The fixture ends with 2,048 consecutive non-reset ticks. Each of the three views runs once uninterrupted and once across two fresh processes. The first differing tick and its input prefix are written to **mismatch.json** on trace disagreement. Bad formats, invalid indices, mismatched saves and cursor errors must produce controlled rejections. The separate unit fixture is a two-state bit latch encoded by hand. These checks establish implementation agreement on the tested streams, independently of task accuracy.

The receipt reports actual file lengths, input and source digests, compiler flags and target, stack reports and timing samples. The standalone payload counts the executable, CPT1 and one adapter. It assumes the host OS and C runtime. The incremental estimate counts the CPT1 array including its header, the fixed 52-byte lookup array even on canonical runs, one state byte, four cursor bytes, a 13-byte checkpoint and the sum of application stack frames reported by the compiler. The interpreter has no recursion or explicit heap allocation. This conservative sum can count spilled fields twice. It excludes system libraries, file buffers and process startup. A missing or nonstatic stack report leaves the estimate unknown. On CPython for Windows the full uninterrupted runs also report the OS peak working set, including process and library overhead. A host executable is not a 4 KiB process.

For timing, a separately compiled CP_BENCH build replays a 256-byte in-memory fixture prefix. Each block processes 65,536 events, including lookup if applicable, state updates and an output accumulator. After one warmup, each of 31 trials spans at least 10 ms on the C library clock. The reported p50 and p95 are nearest-rank percentiles of batch averages in nanoseconds per event. File I/O and startup are excluded. The benchmark buffer is absent from the deployment build. No microcontroller or WASM measurement is implied.
