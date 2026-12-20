# V11 replayable comparisons with Guarded

**Locked study.** The rule for each row is the earliest seed with a higher or lower total of complete pairs, then the first case on that seed won by the same method alone. An empty row means no seed had that outcome. These selected illustrations cannot estimate the frequency of wins or losses.

The Live link opens the first wrong action. Folder links contain both controllers, the reference, purchased questions, a two-history trace, a replay file and digests. The table and trace use one-based ticks. Replay files use zero-based offsets. Every history must agree with the reference at every tick for its pair to count.

[Full results](../../../docs/v11/results.md) · [Explorer](../../../demo/sentinel.html) · [Choose another case](../../../docs/v11-viewer.md) · [Field plans](../../../READ-PLANS.md)

## Long jobs with Targeted

| Schedule | Replays | Targeted vs Guarded | Seed | Complete pairs | Case | First error | Files |
|---|---:|---|---:|---:|---|---|---|
| Pulse | 1 | [Win](../../../demo/live.html?workload=inspected&suite=long&archive=long-win-21-19#v11=401005,1,guarded,pulse) | 401005 | 3,385 vs 432 | Dispatch 557,188 | Guarded at 131/263 | [long-pulse-1-win](long-pulse-1-win/) |
| Pulse | 1 | [Loss](../../../demo/live.html?workload=inspected&suite=long&archive=long-loss-17-11#v11=401229,1,guarded,pulse) | 401229 | 1,193 vs 2,210 | Dispatch 557,316 | Targeted at 58/274 | [long-pulse-1-loss](long-pulse-1-loss/) |
| Pulse | 2 | [Win](../../../demo/live.html?workload=inspected&suite=long&archive=long-win-21-2#v11=401016,2,guarded,pulse) | 401016 | 3,385 vs 945 | Dispatch 557,188 | Guarded at 131/263 | [long-pulse-2-win](long-pulse-2-win/) |
| Pulse | 2 | No seed loss | — | — | — | — | — |
| Blackout | 1 | [Win](../../../demo/live.html?workload=inspected&suite=long&archive=long-win-1-23#v11=401002,1,guarded,blackout) | 401002 | 2,697 vs 1,002 | Dispatch 557,444 | Guarded at 127/273 | [long-blackout-1-win](long-blackout-1-win/) |
| Blackout | 1 | [Loss](../../../demo/live.html?workload=inspected&suite=long&archive=long-loss-3-2#v11=401025,1,guarded,blackout) | 401025 | 718 vs 945 | Dispatch 557,155 | Targeted at 123/266 | [long-blackout-1-loss](long-blackout-1-loss/) |
| Blackout | 2 | [Win](../../../demo/live.html?workload=inspected&suite=long&archive=long-win-1-4#v11=401002,2,guarded,blackout) | 401002 | 2,697 vs 733 | Dispatch 557,489 | Guarded at 134/267 | [long-blackout-2-win](long-blackout-2-win/) |
| Blackout | 2 | [Loss](../../../demo/live.html?workload=inspected&suite=long&archive=long-loss-11-5#v11=401010,2,guarded,blackout) | 401010 | 2,210 vs 6,077 | Dispatch 557,066 | Targeted at 124/275 | [long-blackout-2-loss](long-blackout-2-loss/) |

## Short jobs with Targeted

| Schedule | Replays | Targeted vs Guarded | Seed | Complete pairs | Case | First error | Files |
|---|---:|---|---:|---:|---|---|---|
| Pulse | 1 | [Win](../../../demo/live.html?workload=inspected&suite=short&archive=short-win-21-19#v11=401005,1,guarded,pulse) | 401005 | 15,689 vs 2,206 | Ticket 819,201 | Guarded at 9/145 | [short-pulse-1-win](short-pulse-1-win/) |
| Pulse | 1 | [Loss](../../../demo/live.html?workload=inspected&suite=short&archive=short-loss-17-11#v11=401229,1,guarded,pulse) | 401229 | 7,299 vs 10,307 | Ticket 819,204 | Targeted at 19/148 | [short-pulse-1-loss](short-pulse-1-loss/) |
| Pulse | 2 | [Win](../../../demo/live.html?workload=inspected&suite=short&archive=short-win-21-2#v11=401016,2,guarded,pulse) | 401016 | 15,689 vs 3,423 | Ticket 819,201 | Guarded at 9/145 | [short-pulse-2-win](short-pulse-2-win/) |
| Pulse | 2 | No seed loss | — | — | — | — | — |
| Blackout | 1 | [Win](../../../demo/live.html?workload=inspected&suite=short&archive=short-win-1-23#v11=401002,1,guarded,blackout) | 401002 | 10,871 vs 4,801 | Ticket 819,235 | Guarded at 9/147 | [short-blackout-1-win](short-blackout-1-win/) |
| Blackout | 1 | [Loss](../../../demo/live.html?workload=inspected&suite=short&archive=short-loss-3-2#v11=401025,1,guarded,blackout) | 401025 | 3,312 vs 3,423 | Ticket 819,267 | Targeted at 18/141 | [short-blackout-1-loss](short-blackout-1-loss/) |
| Blackout | 2 | [Win](../../../demo/live.html?workload=inspected&suite=short&archive=short-win-1-4#v11=401002,2,guarded,blackout) | 401002 | 10,871 vs 3,670 | Ticket 819,235 | Guarded at 9/147 | [short-blackout-2-win](short-blackout-2-win/) |
| Blackout | 2 | [Loss](../../../demo/live.html?workload=inspected&suite=short&archive=short-loss-11-5#v11=401010,2,guarded,blackout) | 401010 | 10,307 vs 18,455 | Ticket 819,217 | Targeted at 10/146 | [short-blackout-2-loss](short-blackout-2-loss/) |

## Double jobs with Standard

| Schedule | Replays | Standard vs Guarded | Seed | Complete pairs | Case | First error | Files |
|---|---:|---|---:|---:|---|---|---|
| Pulse | 1 | [Win](../../../demo/live.html?workload=standard&suite=double&archive=double-win-2-1#v11=401002,1,guarded,pulse) | 401002 | 3,856 vs 2,736 | Parcel 122,881 | Guarded at 81/251 | [double-pulse-1-win](double-pulse-1-win/) |
| Pulse | 1 | [Loss](../../../demo/live.html?workload=standard&suite=double&archive=double-loss-4-1#v11=401012,1,guarded,pulse) | 401012 | 1,950 vs 2,736 | Parcel 122,994 | Standard at 249/249 | [double-pulse-1-loss](double-pulse-1-loss/) |
| Pulse | 2 | [Win](../../../demo/live.html?workload=standard&suite=double&archive=double-win-5-21#v11=401187,2,guarded,pulse) | 401187 | 6,264 vs 2,169 | Parcel 122,905 | Guarded at 227/249 | [double-pulse-2-win](double-pulse-2-win/) |
| Pulse | 2 | No seed loss | — | — | — | — | — |
| Blackout | 1 | [Win](../../../demo/live.html?workload=standard&suite=double&archive=double-win-11-4#v11=401010,1,guarded,blackout) | 401010 | 2,220 vs 1,950 | Parcel 122,881 | Guarded at 81/251 | [double-blackout-1-win](double-blackout-1-win/) |
| Blackout | 1 | No seed loss | — | — | — | — | — |
| Blackout | 2 | [Win](../../../demo/live.html?workload=standard&suite=double&archive=double-win-21-4#v11=401002,2,guarded,blackout) | 401002 | 2,169 vs 1,950 | Parcel 122,883 | Guarded at 107/246 | [double-blackout-2-win](double-blackout-2-win/) |
| Blackout | 2 | [Loss](../../../demo/live.html?workload=standard&suite=double&archive=double-loss-11-5#v11=401010,2,guarded,blackout) | 401010 | 2,220 vs 6,264 | Parcel 122,884 | Standard at 247/247 | [double-blackout-2-loss](double-blackout-2-loss/) |

## Single jobs with Standard

| Schedule | Replays | Standard vs Guarded | Seed | Complete pairs | Case | First error | Files |
|---|---:|---|---:|---:|---|---|---|
| Pulse | 1 | [Win](../../../demo/live.html?workload=standard&suite=single&archive=single-win-2-1#v11=401002,1,guarded,pulse) | 401002 | 13,845 vs 11,031 | Curtain 106,497 | Guarded at 125/125 | [single-pulse-1-win](single-pulse-1-win/) |
| Pulse | 1 | [Loss](../../../demo/live.html?workload=standard&suite=single&archive=single-loss-4-1#v11=401012,1,guarded,pulse) | 401012 | 9,538 vs 11,031 | Curtain 106,513 | Standard at 120/120 | [single-pulse-1-loss](single-pulse-1-loss/) |
| Pulse | 2 | [Win](../../../demo/live.html?workload=standard&suite=single&archive=single-win-5-21#v11=401187,2,guarded,pulse) | 401187 | 18,533 vs 9,951 | Curtain 106,506 | Guarded at 36/123 | [single-pulse-2-win](single-pulse-2-win/) |
| Pulse | 2 | No seed loss | — | — | — | — | — |
| Blackout | 1 | [Win](../../../demo/live.html?workload=standard&suite=single&archive=single-win-11-4#v11=401010,1,guarded,blackout) | 401010 | 10,406 vs 9,538 | Curtain 106,499 | Guarded at 86/121 | [single-blackout-1-win](single-blackout-1-win/) |
| Blackout | 1 | No seed loss | — | — | — | — | — |
| Blackout | 2 | [Win](../../../demo/live.html?workload=standard&suite=single&archive=single-win-21-4#v11=401002,2,guarded,blackout) | 401002 | 9,951 vs 9,538 | Curtain 106,497 | Guarded at 125/125 | [single-blackout-2-win](single-blackout-2-win/) |
| Blackout | 2 | [Loss](../../../demo/live.html?workload=standard&suite=single&archive=single-loss-11-5#v11=401010,2,guarded,blackout) | 401010 | 10,406 vs 18,533 | Curtain 106,506 | Standard at 57/123 | [single-blackout-2-loss](single-blackout-2-loss/) |
