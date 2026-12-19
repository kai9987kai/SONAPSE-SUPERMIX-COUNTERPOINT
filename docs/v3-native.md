# C99 replay of V3 controllers

The [archive checker](../tools/native_frontier.py) runs the original 18-state [C99 interpreter](../runtime/c99/controller.c) against the primary Targeted and Predictive tables for **every registered seed**. A locked run uses every pair from all six cells. A development run uses the two development cells and labels the receipt accordingly.

From the project root, with the local [V2 builds](v2-native.md) on Windows, run the following commands separately.

~~~sh
python -m tools.native_frontier --run runs/v3 --native runs/v2-arm64 --out build/v3-arm64.json
python -m tools.native_frontier --run runs/v3 --native runs/v2-x64 --out build/v3-x64.json
~~~

Use `--workers 1` to limit the default two workers. An existing JSON destination must already match the result. The checker writes temporary streams and traces outside the input directories. A compatible build can also be made on the current host with the [fixture harness](runtime.md) and an 18-state table.

## What is checked

1. The checker verifies the campaign's file hashes against its final receipt. It checks the interpreter, source, fixture and R1 lookup against the build receipt. The original fixture establishes the 18-row capacity. Each V3 invocation loads a separate 476-byte CPT1 program.
2. It slices each seed's model and case archives in registered budget and arm order. Every distinct program byte string runs once per view. Byte-identical programs must have identical case bytes. The receipt maps each program digest to all its seed and arm aliases.
3. One RESET starts each archived history. The canonical stream contains event identifiers. The second view uses the known R1 permutation with raw variants 1 and 2 alternating from each initial RESET. The same 52-byte lookup from the original build decodes that view.
4. Starting in state zero, the checker uses each preceding native state and the current event to look up the required next state and action directly in the program bytes. Every pair must match. The full R1 trace must then equal the checked canonical trace byte for byte.
5. A separate CPT1 reader executes the sealed reference table. The checker recomputes each terminal action and first disagreement from the native trace. The inserted boundary RESET is excluded from the zero-based offsets. Internal resets still count. The reconstructed signed bytes must equal every archived primary case.

The receipt counts actual native executions and checked ticks, including inserted resets. Repeated models do not multiply these counts. The two views carry the same histories. Agreement establishes that the implementation reproduces both correct answers and errors. The comparison between acquisition methods uses the original paired data.

## Development check

On the 24-seed development archive, 48 primary records yielded 25 unique tables. Both local builds reproduced all 1,561,600 checked ticks per build and all terminal and first-error records. The architecture receipts agreed on the program, trace and case hashes for all 25 tables.

## Locked run

The 200 primary seed/arm records reduced to 96 distinct programs. Each faced the 24,576 histories in both canonical and R1 form. Each view contained 1,656,832 events including boundary resets. Both the [Windows ARM64 receipt](../runs/v3-arm64.json) and the [emulated x64 receipt](../runs/v3-x64.json) show 192 executions, 318,111,744 exactly matched ticks and exact case reconstruction per build. These are repeat executions of the same held-out examples. The unchanged [V2 runtime](v2-native.md) uses 770 and 818 bytes of incremental storage respectively.
