# V6 paired histories

The [generator](../horizon/cohort.py) keeps the [pending-edit semantics](v2-task.md), the [four-event scorer](v3-cases.md) and all [14 V5 families](v5-cohort.md). Earlier families receive fresh random keys prefixed with `v6/`. Development and validation still contain only familiar and missing-value examples. Four new compositions supply the primary test.

Every new pair consists of **two histories of 120–127 events**, identical except at one input. The same question ends both histories after 8, 16, 32 or 64 IDLE events. Complete success requires correct actions at every tick in both histories. The scorer also reports terminal success. Labels, reference states, grouping, cue position and upcoming events are hidden from the controller.

## What each composition tests

| Family | Single cue | Why intermediate reads matter |
|---|---|---|
| Mirror | SWAP or CANCEL while armed | Swapping opposite bits makes both registers differ between twins. Every subsequent swap or flip preserves that complement relation. Parity alone conceals it. Direct reads between edits reveal it. A late shared write breaks the symmetry just before the delay. |
| Vacancy | CANCEL or RESET while armed | One branch retains a single bit and the other loses it. Each full pair of stages executes one swap and one flip in random order. Every active edit is followed by two spent attempts. A flip must consume ARM even when A is empty. A late shared write restores the other register. |
| Echo | ARM or IDLE after cancellation | Two reads still agree after the cue. A swap or flip exposes the difference and a shared overwrite leaves it in A. Later edits execute in identical pairs with an intervening cancellation or IDLE. Each pair restores the starting values. Skipping both can pass the final question while failing an intermediate read. |
| Splice | Opposite writes to the same register | Several short episodes end with a reset while armed. Another reset precedes an inactive edit and the late write cue. In the surviving episode, a command must persist across an IDLE, a parity check and a destructive overwrite of the register that does not carry the contrast. Swaps can change which register is safe to overwrite. |

Mirror, Echo and Splice require opposite known final answers. Vacancy requires one known answer and one UNKNOWN. The known answer is balanced between LEFT and RIGHT. Half of each family ends in a parity question. The rest ask directly about the register carrying the difference.

## Construction and checks

The generator crosses four delays and three binary layout choices in blocks of 32. One independent random bit per block controls presentation order. The orientation rule balances the first member's answer across the block. No learned model, answer score or test error influences case selection.

Each member has at least six armed edits and six inactive edit attempts directly following another edit. These are command counts. An active operation can leave register values unchanged. Every stage takes eight ticks. Mirror and Vacancy reserve 12 other ticks before the delay, including the late write and a read. Echo and Splice reserve 14. For fixed overhead `f` and delay `d`, the length is sampled uniformly from `max(120, f + 48 + d + 1)` through 127. The available space holds as many whole stages as possible, rounded down to an even number for Echo. Any remaining space becomes a read-only context after the initial unknown query.

The audit parses variable choices from the first member and reconstructs both admissible histories. It checks event order, metadata, cue, reference answers, block orientation, edit counts, lengths and exact duplicates. The ordered digest covers each length byte followed by the event bytes. The campaign separately checks history intersections across splits and earlier editions.

The following tests use only negative synthetic keys. They check state-level invariants, tampering, reproducibility and agreement with the original tick-by-tick scorer on both a correct controller and one that ignores cancellation.

~~~sh
python -m unittest discover -s tests -p test_horizon_cohort.py -v
~~~
