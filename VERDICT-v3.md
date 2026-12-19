# COUNTERPOINT v3 · A consistent win over Predictive

**Pass against both predictive controls. Inconclusive against the strongest active method.** The broader promotion requirement failed.

At 16 replay units, Targeted got **609,929 of 614,400** primary seed–pair evaluations completely right. Predictive got **95,556**. Across the 100 fresh training seeds, Targeted won 98, tied 2 and lost 0. The two ties were seeds 10039 and 10053. There was no primary pair on which Predictive alone succeeded at this budget.

[Interactive results](demo/frontier.html) · [Live models](demo/live.html#v3=10001,16,predictive) · [Protocol](PROTOCOL-v3.md) · [Raw contrasts](runs/v3/contrast.json) · [Reproduction](REPRODUCE.md)

## What did one replay buy?

The original predictor fills in each unknown memory transition with the first compatible rule. Two rules can agree on all the observed answers so far but disagree on a specific future input. V3 estimates which paid question will rule out plausible earlier choices. It asks one question, updates the remaining rules, and can spend the next label elsewhere. The final table compiler and predictor remain unchanged for the main comparison.

The proposal uses a strong structural preference for preserving a value, setting a constant, transforming a channel or conditionally transforming it under a binary guard. This preference suits the supplied task. It does not supply an event-to-rule answer key. Every method receives the same 153 initial terminal replies. At 16 replay units, every method pays for another 32 answers and produces a 476-byte table. The mean charged input lengths were 754.70 ticks for Targeted, 762.89 for Predictive and 762.41 for Random. Offline selection work can differ.

## Registered results

Every model faced the same 2,048 pairs in each of six cells. A clean pair requires every action on both histories to be correct. The main comparison equally weights chain, interrupt and transfer. The 6,144 primary layouts recur across seeds. The intervals below resample layouts and seeds together using 10,000 replicates. Gains are percentage points from unrounded rates.

| Comparator at 16 | Clean pairs | Targeted minus comparator | Joint 95% interval | Seeds won / tied / lost |
|---|---:|---:|---:|---:|
| Predictive, original V2 baseline | 15.55% | +83.72 | +79.71 to +87.42 | 98 / 2 / 0 |
| Random, same individual questions | 18.32% | +80.95 | +76.57 to +84.94 | 100 / 0 / 0 |
| Previous, original V2 Targeted | 26.63% | +72.65 | +67.85 to +77.09 | 98 / 1 / 1 |
| Weighted, validation winner | 99.32% | −0.05 | −2.18 to +2.03 | 1 / 98 / 1 |

The consistency rule required 80 strict wins, a positive lower crossed bound and a positive mean gain in every primary shift against each predictive control. Against Predictive the three gains were +84.61, +78.55 and +88.00 points. The seed-only 95% interval for the overall gain was +79.70 to +87.40. With seeds fixed, the layout-only interval was +83.55 to +83.89.

**Why the broader decision failed.** Weighted selects questions by disagreement using the same rule preferences. It led [validation](runs/v3/selection.json) and slightly led the locked comparison. Its difference from Targeted is consistent with zero. The required ten-point advantage and positive layout-only lower bound against that method were missed. There is no evidence here that weighting by fit order is essential at 16 units.

## Does question selection itself matter?

Restricting the new score to the old two-at-once menu gives **48.45%** for Paired against **15.55%** for Predictive, a 32.89-point gain with 87 wins, 6 ties and 7 losses. This comparison holds the question menu and compiled predictor fixed. In the individual menu, unweighted uncertainty scored 22.53%. Applying the structural preference only during prediction to Random's saved answers gave 40.57%. The strongest performance came from using those preferences to guide acquisition. These are diagnostics on a known symbolic task.

| Replay units | Paid labels | Targeted | Predictive | Weighted | Targeted W / T / L vs Predictive |
|---:|---:|---:|---:|---:|---:|
| 4 | 161 | 37.39% | 10.39% | 17.08% | 88 / 4 / 8 |
| 8 | 169 | 67.38% | 11.88% | 20.88% | 98 / 2 / 0 |
| **16** | **185** | **99.27%** | **15.55%** | **99.32%** | **98 / 2 / 0** |
| 32 | 217 | 100.00% | 27.68% | 100.00% | 97 / 3 / 0 |

Counting only both final answers at 16 gives 99.59% versus 24.01%. On the familiar and missing-value checks Targeted reached 99.78% and 99.84%, respectively. On the separately reported [five-edit cascade](docs/v3-cases.md) it achieved 99.00% versus 2.88%. The original five families use fresh histories from the existing grammar. Only cascade introduces a new structural family. All complete histories were checked for overlap with V2 and the other splits.

## Where can it fail?

An exhaustive product traversal found 99 of the 100 primary Targeted tables equivalent to the reference on every finite history. Weighted also had 99 equivalent tables, with a different failure. Predictive had one. At 32 units all Targeted and Weighted tables were equivalent. The [witness file](runs/v3/products.json) records the shortest failure for each non-equivalent table. An identical byte count does not imply an identical controller.

* [Seed 10082](demo/live.html?example=peer#v3=10082,16,weighted) was the only non-equivalent Targeted controller at 16. On `SET_A0 ARM SWAP QUERY_B`, it lost the zero after the swap and answered UNKNOWN. The required action was LEFT. This one seed accounts for all 4,471 Targeted primary misses. [Archived cascade pair 10241](examples/v3/weighted-win/pair.json) exposes a Targeted error at tick 13 of history B. Weighted passes both complete histories.
* [Seed 10045](demo/live.html?example=target#v3=10045,16,weighted) reversed the result. Targeted matched the reference and Weighted failed. These short diagnostic examples come from exact search. The measured scores come from the locked pairs.
* On [archived chain pair 4097](examples/v3/targeted-win/pair.json), seed 10001, Predictive first failed on history B at tick 22. Targeted passed both histories. Each example directory includes the actual supervised questions and both programs.

## Scope and verification

The source was frozen in local commit `d014bae` before acquisition. The full verifier reconstructed 4,400 controllers from the charged replies, scored every saved pair, and recalculated the intervals. The [independent audit](tools/audit_frontier.py) checked all transcripts, program consistency and saved outcomes, then replayed the four main arms at 16 directly against the reference. [C99 verification](docs/v3-native.md) matched the primary Targeted and Predictive programs in both sensor representations on both architectures.

The evidence is specific to deterministic simulated memory, the supplied access histories and the chosen rule family. The reference itself solves all cases. Live scores, diagnostic searches and reproduced runs add no independent test samples. The [V1](VERDICT.md) and [V2](VERDICT-v2.md) outcomes stand unchanged.
