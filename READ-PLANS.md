# Follow a prepared replay plan

A lab computer can choose V10's possible questions **before** connecting to a device. A second computer can follow the saved plan with Python's standard library. It needs the public connector diagram, the exact measurement schedule and a trusted copy of the plan for that setup. Each replay costs two real terminal answers. The device never has to run the planner.

This is an optional utility for Pulse, Blackout, Duplex, Rotary, Ring, Tile and Paired. It assumes a reliable drawing. An impossible answer stops the reader. A wrong drawing can also produce answers that look possible, so the reader cannot certify the wiring for you. The original benchmark uses its registered planner directly.

## Try the example

Use Python 3.12 from the extracted directory containing [prepared_replay.py](prepared_replay.py). The small reader package and the full project use the same commands. The [enclosed plan](examples/v10/prepared-pulse-11004.json) uses development seed 11004, Pulse and port order 6, 5, 4, 8. The long value below is the digest of the original plan bytes, including the final line break. Keep the digest from the trusted preparation separately. It checks for changes and cannot authenticate an unknown sender.

In PowerShell, enter the following.

~~~powershell
$plan = 'examples/v10/prepared-pulse-11004.json'
$pin = '6ed241170a7a3d83ba7010394f857d1029984a51626cbc8a3d7596e925e2a098'
python -B -S -m prepared_replay $plan --seed 11004 --panel pulse --trusted-layout --sha256 $pin
~~~

The first coordinate is `[17, 5, 2]` and the input word is `[1, 3, 4, 5, 0, 7, 9]`. Only tick 4 uses the device port. All other events are trusted. Read only the terminal action. Enter 1 for LEFT, 2 for RIGHT or 3 for UNKNOWN. These values match the benchmark's answer interface.

This simulated device returned 2, 2, 1 and 1. The commands below resume after the first answer and export the two checkpoints. Use new file names each time. The reader refuses to overwrite an existing controller.

~~~powershell
python -B -S -m prepared_replay $plan --seed 11004 --panel pulse --trusted-layout --sha256 $pin --answers 2
python -B -S -m prepared_replay $plan --seed 11004 --panel pulse --trusted-layout --sha256 $pin --answers 22 --out one.cpt
python -B -S -m prepared_replay $plan --seed 11004 --panel pulse --trusted-layout --sha256 $pin --answers 221
python -B -S -m prepared_replay $plan --seed 11004 --panel pulse --trusted-layout --sha256 $pin --answers 2211 --out two.cpt
~~~

| Answers so far | Hypotheses remaining | Next coordinate | Available controller |
|---|---:|---|---|
| None | 840 | 17, 5, 2 | None |
| 2 | 480 | 14, 4, 2 | None |
| 22 | 240 | 4, 5, 2 | 1 replay |
| 221 | 180 | 12, 6, 2 | None |
| 2211 | 108 | Complete | 2 replays |

Both controllers are 476-byte CPT1 files in **physical port order**. The campaign translates them into a common alphabet using the withheld wiring only when scoring. Their raw hashes will differ from the scoring hashes when that translation changes the table.

## Follow your own plan

Use the full project to prepare a plan. Supply the trusted setup callback `anchor(word)`, which returns an integer terminal answer. It will be called exactly 72 times. The following code assumes an existing anchor and known public seed and panel.

~~~python
from hashlib import sha256
from pathlib import Path
from prepared_replay import prepare

data = prepare(anchor, seed, panel, trusted_layout=True)
with Path("device-plan.json").open("xb") as output:
    output.write(data)
pin = sha256(data).hexdigest()
~~~

The plan holds the setup answers, public port order, questions, counts and possible deployments. It contains no record of which device is installed. On the reader, keep the real answer prefix with the plan identity. The reader has no mutable cursor, so reloading it never repeats an earlier purchase.

~~~python
from pathlib import Path
from prepared_replay import Plan

plan = Plan(Path("device-plan.json").read_bytes(), pin, seed, panel, trusted_layout=True)
answers = []
for _ in range(2):
    request = plan.step(answers)
    answers.append(device(request.coordinate))
one_replay = plan.step(answers).cpt1
~~~

Here `device((state, port, probe))` is the same callback that a normal fit would use. To advance from one replay to two, keep those two answers and repeat just the loop with the same plan and device. The four-answer limit is intentional. Use the full project's normal fit interface for four or eight replays, an unknown layout, or a different acquisition policy.
