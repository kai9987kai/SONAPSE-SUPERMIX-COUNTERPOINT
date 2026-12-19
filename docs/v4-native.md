# V4 native replay

Both [ARM64](../runs/v4-arm64.json) and [x64](../runs/v4-x64.json) passed on the same Windows ARM64 host. The x64 binary ran under emulation. Each build tested 1,536 model selections, collapsed to 292 distinct tables. Every program ran on both views of 4,727,808 ticks each, including the 61,440 reset boundaries. The two builds agreed on all trace and case hashes. All 512 Matched selections at four and eight also have byte-identical programs among the covered tables. They were not counted as additional executions.

Run the [V4 checker](../tools/native_focus.py) against a sealed archive and a local 18-state [C99 build](v2-native.md). On Windows the two existing builds can be checked separately.

~~~sh
python -m tools.native_focus --run runs/v4 --native runs/v2-arm64 --out build/v4-arm64.json
python -m tools.native_focus --run runs/v4 --native runs/v2-x64 --out build/v4-x64.json
~~~

The checker covers **Targeted, Weighted and Joint at budgets 4 and 8**, across all registered seeds. A locked archive includes all ten families. Development contains only the two familiar families. Each distinct 476-byte table runs once on each of the [two wire representations](v3-native.md). All aliases of the same table must have identical case records. The receipt identifies each alias by seed, budget and arm.

The verifier checks the run and build hashes before execution. It reads selected case blocks from each compressed archive in order and stores one temporary copy per distinct table. The C interpreter processes each entire stream. The verifier checks outputs in chunks of at most 2,048 histories, each beginning at a validated RESET. It verifies every transition and action, canonical versus R1 equality, the terminal action and zero-based first error for each history, and the absence of trailing data. The receipt counts actual native ticks including boundary resets. These checks establish implementation agreement on the archived histories.

Use `--workers 1` to run one interpreter at a time. The default is two. Run `python -m unittest discover -s tests -p test_native_focus.py -v` for synthetic development checks of archive slicing, duplicate records, chunk boundaries and corrupt trace rejection.
