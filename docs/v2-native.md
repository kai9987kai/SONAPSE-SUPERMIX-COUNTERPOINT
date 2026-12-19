# Pending edits on the C99 interpreter

The v2 benchmark changes the transition table while keeping the CPT1 wire format and its 13 event codes. Its 18 rows occupy 476 bytes including the header. The event names differ from v1. Select the [pending-edit contract](v2-task.md) explicitly. The binary header alone cannot tell the tasks apart.

From the repository root, use a separate output folder and the archived first-seed table. Only the first command needs an installed C compiler. The second requires a complete sealed v2 campaign.

~~~sh
python -m tools.parity --table runs/v2/113/16/targeted.cpt --out build/pending
python -m tools.native_v2 --run runs/v2 --native build/pending --out build/pending/archived-v2.json
~~~

The [fixture harness](runtime.md) builds the original C99 interpreter for an 18-state capacity and checks live transitions, rejection cases, fresh-process continuation and resource use on the selected table. Its parity receipt identifies the binary, source files and lookup tables. Use a local build of the program.

The [archive checker](../tools/native_v2.py) reuses that executable for **40 independent invocations**. It supplies targeted and predictive tables for all ten seeds at the 16-update budget, once per input representation. Identical artifacts are still tested for each seed. For each invocation the checker concatenates all archived histories in file order, inserting one RESET before each. It compares every next-state and output byte with the standalone CPT1 reader. It also compares the terminal outputs and zero-based first mistake indices with the sealed case records, excluding the injected resets.

The canonical stream contains event IDs. The second stream applies the published R1 permutation from the [mapping manifest](../data/manifest.json), with the two raw test variants 1 and 2 alternating from the initial reset of each history. Position-matched twins use identical variants. One frozen 52-byte inverse lookup maps these synthetic sensor values to canonical events. These R1 streams are derived after acquisition for an engineering check. They add no independent test layouts.

The output records per-program and trace hashes, compiler receipt identity, counts and the number of ticks compared. A divergence stops the check with the first differing tick. Exact execution can reproduce a controller's mistakes. It establishes implementation agreement independently of the primary performance claim.

## Recorded local checks

Both builds reproduced all 9,876,480 state and output comparisons. For the first-seed fixture, both also covered all 234 transition cells and 5,636 ticks per view and rejected 28 malformed cases. These counts are engineering checks on the same inputs.

| Build | Conservative incremental bytes | Executable plus table and one adapter | Receipts |
|---|---:|---:|---|
| Windows ARM64, Zig | 770 | 17,936 B | [Fixture](../runs/v2-arm64/parity.json) · [Locked cases](../runs/v2-arm64/archived-v2.json) |
| Windows x64, GCC under emulation | 818 | 20,496 B | [Fixture](../runs/v2-x64/parity.json) · [Locked cases](../runs/v2-x64/archived-v2.json) |

Incremental accounting includes the 476-byte program, 52-byte input adapter, live row, cursor, checkpoint and application stack estimate. The standalone column includes the executable file, program and adapter. Neither measures host process memory. Only the incremental figure is compared with the 4 KiB budget.
