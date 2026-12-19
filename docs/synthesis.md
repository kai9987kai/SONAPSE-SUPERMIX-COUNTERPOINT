# Exact bounded synthesis

**Nine states suffice and eight cannot work.** This comparator pays for a larger labelled experiment than the matched replay methods. It is excluded from validation selection. Its result applies to deterministic controllers with a fixed initial state, all 13 canonical inputs available at every step, one immediate action per input and no side channel.

## Evidence and search

1. Start each experiment at the empty history. Use nine access words, comprising the empty word, each single write, and each A write followed by each B write. Extend every word by each of the 13 events and ask for its terminal action. Also ask three independent questions of each extended word by appending QUERY_A, QUERY_B or QUERY_XOR. The teacher returns only the last action. The solver receives neither slot contents nor reference state IDs.
2. This costs 9 × 13 × 4 = **468 terminal labels**, including repeated calls, against 189 in the matched screen. There are 444 distinct words, 1,443 input ticks and 118 prefixes with outgoing labels. Each word has length at most four. These experiments require no held-out episodes or random seeds.
3. At each bound from one to nine, assign state IDs to labelled prefixes in parent-first order, trying each previously used ID and at most one fresh ID. This enumerates partitions up to renaming. The empty prefix gets ID zero. Reject an assignment if an output for that state and input would conflict with an existing output, or if the assigned child ID would conflict with an existing transition from the same state and input. Every deterministic machine consistent with the experiments induces such an assignment.
4. All nine anchors have different immediate answer triples. No pair can share an ID. At nine IDs, every ID therefore has an anchor with all 13 actions and labelled children, and every child has a unique matching answer triple. All 117 transition cells are constrained. This last property is specific to this canonical experiment. A different task could need longer probes or additional access words.
5. The independent checker explores the product of the candidate and separately coded task semantics. It reaches nine pairs and finds no differing output. This is the step that extends the finite observation fit to arbitrary finite input streams. A unit test flips an observed successor answer while preserving a valid signature. Search can still fit the edited observations, but the checker returns SET_A0, DISTRACTOR, QUERY_A as a shortest mismatch.

## Limits and reproduction

The search stops at the first model or exhaustion through nine states. No time cutoff or external solver is used. A process interruption supplies no evidence of infeasibility. At bounds 1–8 the searches exhausted 2, 3, 4, 5, 6, 7, 8 and 9 nodes respectively. The ninth reached a model in 119 nodes. Across bounds this gives 163 recursive visits including roots and 748 attempted assignments including immediate rejections. The resulting CPT1 file is 242 bytes. Python solver memory is offline training cost.

On a Snapdragon X Plus with Windows 11 build 28120, CPython 3.12.10 AMD64, a single warm-up followed by 500 single-call timings gave **2.389 ms median, 4.238 ms p95** by nearest rank. This measures label acquisition plus search, excluding process launch, independent checking, serialization and native inference. Timing is descriptive and excluded from deterministic diagnostics.

Run from the repository root with standard-library Python.

```sh
python -m unittest discover -s tests -p test_synthesis.py -v
python -c "from counterpoint.synthesis import solve; from tools.verify_witness import check_candidate; t,d=solve(); print(d,check_candidate(t))"
python -c "import timeit; from counterpoint.synthesis import solve; solve(); t=sorted(timeit.repeat(solve,number=1,repeat=500)); print(1000*t[249],1000*t[474])"
```
