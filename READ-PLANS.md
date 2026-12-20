# Follow a prepared replay plan

Choose a reader that matches the plan. All three work with Python 3.12 and the standard library. The preparation step uses the full project. Read only the terminal answer on each purchase, and keep the answer history if you pause. The digest needs to come from the trusted setup process. A digest supplied by an unknown sender alongside a plan cannot establish its origin.

## Follow-up · Pooled for jobs without inspections

Use [prepared_pooled.py](prepared_pooled.py) on a **trusted** Pulse or Blackout drawing when you want the Pooled buyer for uninspected jobs. Choose the buyer before collecting answers. The policy can trade partial accuracy between different public menus. Exact Guarded and Local recoveries are protected at one and two replays on supported devices. This option does not change the older readers or the default buyer.

The [development example](examples/v11/pooled-blackout-31019.json) uses Blackout seed 31019 with public order 6, 5, 8, 4. Reproduce this particular device with the recorded prefix 21, then 2122.

~~~powershell
$plan = 'examples/v11/pooled-blackout-31019.json'
$pin = 'ee20c1ee273e98ec379819b62da8acec697cbaec299b6ca23351c2eb8b57dd00'
$setup = @($plan, '--seed', '31019', '--panel', 'blackout', '--trusted-layout', '--sha256', $pin)
python -B -S -m prepared_pooled @setup
python -B -S -m prepared_pooled @setup --answers 21 --out pooled-one.cpt
python -B -S -m prepared_pooled @setup --answers 2122 --out pooled-two.cpt
~~~

In this case the surviving hypotheses shrink from 840 to 420 and then 144. The first surviving maximum stays the same on the second replay. Both physical programs therefore have the same digest. New evidence can reduce uncertainty while leaving the installed controller unchanged. The sample labels are specific to this simulated device.

In the full project you can prepare a plan from the 72 trusted answers and pass it to the offline reader. The trusted setup comes from the caller and is checked against the study. Each step gives the physical coordinate, input word and one-based device tick. Ask only that physical question. Keep the same plan and append that one terminal answer to the prefix.

~~~python
from hashlib import sha256
from prepared_pooled import prepare, Plan

data = prepare(anchor, seed, "blackout", trusted_layout=True)
pin = sha256(data).hexdigest()
plan = Plan(data, pin, seed, "blackout", trusted_layout=True)
answers = []
for i in range(4):
    question = plan.step(answers)
    answers.append(device(question.coordinate))
    if len(answers) in (2, 4):
        physical_cpt1 = plan.step(answers).cpt1
~~~

For a connected run without saving a plan, call `pooled.replay.fit(anchor, device, seed, (1, 2), "blackout", trusted_layout=True)` in the full project. It returns the two physical tables and a transcript. The normal V11 reader below supports more schedules.

To keep the shared replay API, select the follow-up explicitly.

~~~python
from targeted_replay import fit

tables, log = fit(anchor, device, seed, (1, 2), "blackout",
                  trusted_layout=True, workload="pooled")
first = tables[1]["targeted"]
second = tables[2]["targeted"]
assert log["registered_arms"] == {"targeted": "pooled"}
~~~

The default here buys only Pooled. Pass `(1,)` for two paid answers or `(1, 2)` for four on the same path. To run a separate comparison, pass `arms=("targeted", "guarded")`. That uses 72 setup calls once and four paid answers **per buyer** at budget two. In this mode `inspected` selects V11 Targeted. The other comparison names are `standard`, `local`, `mean` and `balanced`. Each trial needs a stable device with the same initial state for each new question. The [API check](docs/pooled/adapter.json) replays every pilot device and the first and last device in each held-out block.

## V11 · Choose a workload before asking the device

[prepared_sentinel.py](prepared_sentinel.py) has two paths in one file. Use `inspected` for tasks with two early register checks and `standard` for tasks without those checks. Choose the forecast before collecting answers. A response to one question cannot be reused for a different question. Keep the same forecast across both budgets. Each replay buys two additional answers.

The [V11 example](examples/v11/prepared-pulse-27058.json) is from the development study, with Pulse seed 27058 and port order 8, 6, 4, 5. Try the following in PowerShell from the extracted project or reader directory. Leave off `--out` to inspect a step without writing a file.

~~~powershell
$plan = 'examples/v11/prepared-pulse-27058.json'
$pin = 'daedb7bd159a9debea55822a108f30c11418a79e59803e14ac5b343283423f62'
$setup = @($plan, '--seed', '27058', '--panel', 'pulse', '--trusted-layout', '--sha256', $pin)
python -B -S -m prepared_sentinel @setup --workload inspected
python -B -S -m prepared_sentinel @setup --workload inspected --answers 1
python -B -S -m prepared_sentinel @setup --workload inspected --answers 11 --out inspected-one.cpt
python -B -S -m prepared_sentinel @setup --workload inspected --answers 1132 --out inspected-two.cpt
~~~

Each line gives the next coordinate, the input events and the one-based device tick. Only that tick uses a device port. The other events have their trusted meanings. The answer digits are 1 for LEFT, 2 for RIGHT and 3 for UNKNOWN. At two and four answers you can write a 476-byte CPT1 controller. For this example the surviving set falls from 840 to 220 to 60. The final program is the first surviving maximum. Several hypotheses can remain even when the deployed controller behaves exactly like the device.

To compare the other path, start a **separate** trial on the same simulated device.

~~~powershell
python -B -S -m prepared_sentinel @setup --workload standard --answers 1
python -B -S -m prepared_sentinel @setup --workload standard --answers 11 --out standard-one.cpt
python -B -S -m prepared_sentinel @setup --workload standard --answers 1122 --out standard-two.cpt
~~~

After the first 1, the inspected path asks for `[10, 6, 2]` and the standard path asks for `[17, 4, 2]`. The different paths are why those two second answers, even when equal, cost one call each in separate trials.

### Prepare one V11 plan

This step needs the full project and the registered trusted setup. Pass your `anchor(word)` function, a schedule and a seed. Verify that the public connector order in the plan matches the device and the schedule. Supported schedules are Pulse, Blackout, Duplex, Rotary, Eclipse, Outage, Ring, Tile and Paired. The code checks the 72 setup answers. A valid-looking prefix cannot prove a diagram correct. An unsupported answer or invalid digest stops the reader.

~~~python
from hashlib import sha256
from pathlib import Path
from prepared_sentinel import prepare, Plan

data = prepare(anchor, seed, panel, trusted_layout=True)
with Path("both-workloads.json").open("xb") as f:
    f.write(data)
pin = sha256(data).hexdigest()
plan = Plan(data, pin, seed, panel, workload="inspected", trusted_layout=True)
answers = []
for _ in range(2):
    request = plan.step(answers)
    answers.append(device(request.coordinate))
one_replay = plan.step(answers).cpt1
~~~

Here `device((state, port, probe))` returns one terminal action. Preparing the paths uses no device calls. The selected checkpoint contains the controller in **device** coordinates. In contrast, exported archived comparisons use a common event order for scoring. To continue through four or eight replays use the full project's `targeted_replay.fit` with a workload argument.

## V10 · Use the earlier planner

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
