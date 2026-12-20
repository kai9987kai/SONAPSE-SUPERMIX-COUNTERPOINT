# Ten replayable comparisons

Each folder contains the public diagram, question ledger, both deployed controllers and a pair of histories. The `pair.json` file includes the reference program and the zero-based first-error position. The display counts ticks starting at one. The examples were selected to illustrate outcomes after the experiment.

## Two jobs

Select a link to open the exact pair at its first error in the offline Live lab. The outcome refers to this one pair. A full seed also includes many other pairs.

| Panel | Seed | Replays | Targeted vs Local | Pair | First error tick |
|---|---:|---:|---|---:|---:|
| Pulse | 90007 | 1 | [Win](../../demo/live.html?archive=parcel-90007-1-win#v10=90007,1,local,pulse) | 245761 | 248 |
| Pulse | 90054 | 1 | [Loss](../../demo/live.html?archive=parcel-90054-1-loss#v10=90054,1,local,pulse) | 245777 | 122 |
| Pulse | 90007 | 2 | [Win](../../demo/live.html?archive=parcel-90007-2-win#v10=90007,2,local,pulse) | 245761 | 248 |
| Blackout | 90007 | 1 | [Win](../../demo/live.html?archive=parcel-90007-1-win#v10=90007,1,local,blackout) | 245761 | 248 |
| Blackout | 90007 | 2 | [Win](../../demo/live.html?archive=parcel-90007-2-win#v10=90007,2,local,blackout) | 245761 | 248 |
| Duplex | 90105 | 1 | [Loss](../../demo/live.html?archive=parcel-90105-1-loss#v10=90105,1,local,duplex) | 245780 | 244 |
| Rotary | 90007 | 1 | [Win](../../demo/live.html?archive=parcel-90007-1-win#v10=90007,1,local,rotary) | 245777 | 205 |
| Stress | 90003 | 2 | [Loss](../../demo/live.html?archive=parcel-90003-2-loss#v10=90003,2,local,stress) | 245761 | 123 |

## A single device shows both tradeoffs

On Pulse seed 90035 at two replays, Targeted completed 1,919 of 32,768 two-job pairs. Local completed 1,078. This seed illustrates two limitations of a win against Local on the main task.

1. **Change the comparator.** [Guarded](../../demo/balance.html?budget=2&seed=90035&peer=guarded#pulse) recovered the exact device and completed all 32,768. In [Live with Guarded](../../demo/live.html#v10=90035,2,guarded,pulse) use **Open pair JSON** and choose [the Guarded example](pulse-2-guarded/pair.json). Targeted first fails on tick 133 of Parcel pair 245765.
2. **Change the task.** On the [Transfer family](../../demo/balance.html?budget=2&seed=90035&peer=local&task=transfer&metric=complete#pulse), Local completed 7,486 of 8,192 pairs. Targeted completed 2,048. In [Live with Local](../../demo/live.html#v10=90035,2,local,pulse) open [the Transfer example](pulse-2-transfer/pair.json). Targeted first fails on tick 43 of pair 32769.

When the error is on the last tick, **Export ticks CSV** already covers the full trace. For an earlier error, clear “Pause on first error” and choose **Finish pair** before exporting. Viewing an example leaves the continuous stream's statistics unchanged.

## Rebuild or verify

Run from the project root. The [exporter](../../tools/balance_examples.py) takes the first one-sided pair in each specified condition and checks its first error using the reference transitions. The browser check requires local Playwright and Chromium.

~~~sh
python -B -m tools.balance_examples --out build/v10-examples
python -B -m tools.balance_examples --verify examples/v10
python -B -m tools.balance_examples --live examples/v10
~~~
