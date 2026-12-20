# Counterpoint V11 · Targeted replay under inspection

[Open the interactive lab](https://huggingface.co/spaces/Kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT) · [Download the full project](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/releases/download/v11/COUNTERPOINT-v11.zip) · [Get the controller tables](https://huggingface.co/Kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/tree/v11/controllers) · [Read the verdict](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/blob/v11/VERDICT-v11.md)

Counterpoint studies how a controller learns from a few paid answers. Pick a device in the lab, change the replay budget and follow the first disagreement between two controllers on the same job. The live practice mode and all eleven generations of experiments are included.

## What the experiments show

All buyers share the V5 predictor and its 840 weighted hypotheses. After 72 trusted setup answers, each replay buys two more terminal answers. The policies choose different questions. Each deployed CPT1 controller occupies 476 bytes.

- The [main study](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/blob/v11/PROTOCOL-v11.md) tested 16,384 fresh seeds and 1,081,344 unseen pairs across 42 families and 17 schedules.
- The [matched follow-up](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/blob/v11/docs/pooled/results.md) tested 65,536 additional seeds and 262,144 new pairs, each with and without two write inspections.
- With both inspections, Targeted passed all eight consistency checks against each of Guarded and Local at one and two replays. Without inspections, Pooled improved every mean and passed five of eight checks against Guarded and eight of eight against Local.

Most seeds tied. No comparison met the strict win or promotion criterion. The tests measure synthetic devices from known task families. They do not establish performance outside this benchmark.

## Choose a download

| Package | Contents |
| --- | --- |
| [Full V11 ZIP](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/releases/download/v11/COUNTERPOINT-v11.zip) | 79,273 files including the expanded V9 ledger, source, tests, recorded runs and viewers |
| [Offline demo](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/releases/download/v11/COUNTERPOINT-v11-demo.zip) | 78 files. Extract the whole archive and open `demo/paired.html` |
| [Compact evidence](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/releases/download/v11/COUNTERPOINT-v11-evidence.zip) | 310 files covering 528 comparisons. Start with `READ-EVIDENCE.md` |
| [Plan readers](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/releases/download/v11/COUNTERPOINT-v11-reader.zip) | 12 files including prepared examples and `READ-PLANS.md` |
| [Original Git history](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/releases/download/v11/COUNTERPOINT-v11-history.bundle) | All 54 original commits with the original IDs and uncompressed V9 file |
| [All archives](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/releases/tag/v11) | V1 through V11 including earlier offline packages |

[SHA-256 checksums](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/releases/download/v11/SHA256SUMS.txt) · [Archive sources and sizes](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/releases/download/v11/ARCHIVES.csv) · [Commit mapping](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/releases/download/v11/COMMITS.csv) · [Hugging Face mirror of V11 downloads](https://huggingface.co/Kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/tree/v11/releases)

## Verify a source checkout

Use Python 3.12 and LF line endings. **After cloning from GitHub or GitLab**, run this once at the repository root before testing or auditing historical runs.

```sh
python -B -S restore_v9.py
```

The Git mirrors store the 153,321,088-byte V9 selection ledger as `publication/selection-v9.json.gz` to fit the hosting limit. The restoration command verifies the compressed file, expands it to `runs/v9/selection.json` and checks the original receipt. It leaves an existing, different file untouched. The full V11 ZIP and the history bundle already contain the expanded file.

For the V11 release check and a quick study summary, run these from the project root.

```sh
python -B -S -m tools.check_sentinel_release --full --sha256 2a1b121868be3fb8aa1b733bca97e28e62f494a99e495edc7d8ca03c84990945
python -B -S -m tools.sentinel_summary
python -B -S -m tools.pooled_summary
```

These commands check file integrity and read the recorded comparisons. For full recomputation see [reproduction instructions](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/blob/v11/REPRODUCE.md) and [environment pins](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/blob/v11/requirements-v11.txt).

## Recreate the original release

The full, demo, reader and evidence ZIPs were built from original commit `7ff2effae4b45bf98aaf98493f786b36c9561cbf`. The original tip `b6bec5b812558dacdcb1957c2ff61cde1e719796` adds the delivery record. The [commit mapping](https://github.com/kai9987kai/SONAPSE-SUPERMIX-COUNTERPOINT/blob/v11/publication/COMMITS.csv) records each published equivalent. To work with the original history, download the bundle and compare its SHA-256 with `394ea008fcf6d6831c766a237d32ce6dd547df6a1801f2c2b79d62aa97f071dd`. Then run the following from its directory.

```sh
git clone -b codex/counterpoint COUNTERPOINT-v11-history.bundle counterpoint-original
cd counterpoint-original
python -B -S -m tools.package_sentinel --revision 7ff2effae4b45bf98aaf98493f786b36c9561cbf --out build/recreated-v11
```

The full V11 ZIP has SHA-256 `02586a57237bd29c2e95214603c35947d30c5605e23ec4c50e2602895c53fb53`. Automatic source downloads use the public Git layout. The named ZIPs preserve the original archive layout.
