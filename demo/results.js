"use strict";

function campaign(data) {
  const el = id => document.getElementById(id);
  const contrast = data.contrast;
  const peer = contrast.comparator;
  const names = {
    plain: "Plain", predictive: "Predictive", uniform: "Uniform", targeted: "Targeted",
    rule: "Two-slot rule", synthesis: "Exact synthesis", reference: "Reference",
    all_edges: "All screened edges", reactive: "Reactive", window4: "Last four",
    ngram: "4-gram lookup", shuffled: "Shuffled labels", gru: "GRU float", int8: "GRU int8 weights",
    teacher_targeted: "GRU → Targeted", teacher_predictive: "GRU → Predictive"
  };
  const percent = n => (100 * n).toFixed(1) + "%";
  const points = n => (n > 0 ? "+" : "") + (100 * n).toFixed(1) + " pp";
  const avg = xs => xs.reduce((a, b) => a + b, 0) / xs.length;
  const make = (parent, tag, text, cls) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    parent.append(node);
    return node;
  };
  const checks = contrast.checks;
  const full = contrast.targeted.every(x => x === 1) && contrast.baseline.every(x => x === 1);
  el("findingText").textContent = full
    ? "Targeted and " + names[peer] + " solved every held-out pair on every seed. With both at 100%, the required ten-point gain was impossible."
    : "Mean held-out success was " + percent(avg(contrast.targeted)) + " for Targeted and " +
      percent(avg(contrast.baseline)) + " for " + names[peer] + ".";
  el("status").textContent = contrast.result.toUpperCase();
  if (contrast.result !== "pass") el("status").style.color = "#ffbca1";
  el("comparison").textContent = "Targeted minus " + names[peer];
  el("difference").textContent = points(contrast.mean_gain);
  el("interval").textContent = contrast.ci95.map(points).join(" to ");
  el("gates").textContent = [
    [checks.gain, "Gain ≥10 pp"], [checks.interval, "Lower bound >0"],
    [checks.absolute, "Success ≥90%"], [checks.id, "Familiar loss ≤2 pp"]
  ].map(([met, label]) => (met ? "✓ " : "✕ ") + label).join("    ");
  el("receipt").textContent = "receipt.json · SHA-256 " + data.receipt;
  const methods = ["targeted", peer, ...data.methods.filter(m => m !== peer)];
  make(el("legend"), "span", "Targeted", "primary");
  make(el("legend"), "span", names[peer], "peer");

  function bar(parent, pair, cls) {
    const [wins, n] = pair;
    const row = make(parent, "div", undefined, "bar " + cls);
    const track = make(row, "div");
    make(track, "i").style.width = 100 * wins / n + "%";
    make(row, "code", percent(wins / n));
    row.title = wins + " / " + n + " pairs";
    row.setAttribute("aria-label", row.title);
  }
  function draw() {
    const cohort = Number(el("cohort").value);
    const stats = method => data.scores[method].map(row =>
      cohort ? row[cohort] : [row[2][0] + row[3][0], row[2][1] + row[3][1]]);
    const rate = method => avg(stats(method).map(([wins, n]) => wins / n));
    const bytes = method => {
      const values = data.scores[method].map(row => row[0]);
      const lo = Math.min(...values), hi = Math.max(...values);
      return values[0] === null ? "—" : (lo === hi ? lo : lo + "–" + hi) + " B";
    };
    const n = stats("targeted")[0][1];
    el("sample").textContent = n + " pairs shared across " + data.seeds.length +
      " seeds · Canonical input · Gate above stays fixed";
    for (const id of ["bySeed", "size", "controls", "sensors"]) el(id).replaceChildren();
    const unknown = m => percent(avg(data.scores[m].map(row => row[4][0] / row[4][1])));
    el("unknown").textContent = "When a slot was missing, correct abstention fell from " +
      unknown("targeted") + " at 242 B to " + unknown("targeted_6") + " at 164 B on 288 separate questions.";
    const blind = avg(data.blind.map(rows => {
      const [wins, count] = cohort ? rows[cohort - 1] : [rows[1][0] + rows[2][0], rows[1][1] + rows[2][1]];
      return wins / count;
    }));
    for (const [label, score] of [["Known mapping", rate("targeted")], ["Calibrated", rate("targeted")],
                                  ["Old mapping", blind]]) {
      const row = make(el("sensors"), "div", undefined, "controlRow");
      make(row, "span", label);
      make(row, "code", "52 B adapter");
      bar(row, [Math.round(score * n * data.seeds.length), n * data.seeds.length], "other");
      row.lastChild.title = percent(score) + " mean across seeds";
      row.lastChild.setAttribute("aria-label", row.lastChild.title);
    }
    const decoded = data.decoders.fit1;
    el("mapping").textContent = "The same 242-byte targeted table ran on the second vocabulary. With two labeled examples per event, the new decoder matched the known mapping on all " +
      decoded.correct.toLocaleString("en-US") + " test inputs. The original decoder mapped " +
      data.decoders.blind1.correct + " correctly. Some final answers still matched despite the decoding errors.";
    data.seeds.forEach((seed, i) => {
      const row = make(el("bySeed"), "div", undefined, "seed");
      make(row, "code", seed);
      const pair = make(row, "div");
      bar(pair, stats("targeted")[i], "primary");
      bar(pair, stats(peer)[i], "peer");
    });

    const suffixes = ["_4", "_6", ""];
    const header = make(el("size"), "div", undefined, "sizeRow head");
    make(header, "span", "Method");
    suffixes.forEach(s => make(header, "code", bytes("targeted" + s)));
    methods.forEach(method => {
      const row = make(el("size"), "div", undefined, "sizeRow");
      make(row, "span", names[method]);
      suffixes.forEach(s => {
        const score = rate(method + s);
        const cell = make(row, "code", percent(score), "sizeCell");
        cell.style.setProperty("--pct", 100 * score + "%");
      });
    });
    for (const m of ["targeted", peer, ...data.controls]) {
      const row = make(el("controls"), "div", undefined, "controlRow");
      make(row, "span", names[m]);
      make(row, "code", bytes(m));
      const totals = stats(m);
      const score = rate(m);
      bar(row, [totals.reduce((s, pair) => s + pair[0], 0), n * totals.length],
          m === "targeted" ? "primary" : m === peer ? "peer" : "other");
      row.lastChild.title = percent(score) + " mean across " + totals.length + " seeds";
      row.lastChild.setAttribute("aria-label", row.lastChild.title);
    }
  }
  el("cohort").onchange = draw;
  draw();

  const choices = el("method");
  for (const method of [...methods, ...data.controls]) {
    for (const suffix of ["", "_6", "_4"]) {
      if (!data.failures[method + suffix]) continue;
      const name = names[method] + (suffix ? " · " + suffix.slice(1) + " states" :
        methods.includes(method) ? " · full table" : "");
      choices.add(new Option(name, method + suffix));
    }
  }
  const events = ["SET_A0", "SET_A1", "SET_B0", "SET_B1", "DRAFT_A0", "DRAFT_A1",
                  "DRAFT_B0", "DRAFT_B1", "DISTRACTOR", "QUERY_A", "QUERY_B", "QUERY_XOR", "RESET"];
  const actions = ["WAIT", "LEFT", "RIGHT", "UNKNOWN"];
  let item, pos, first, total, timer;
  function show(step) {
    pos = step;
    el("seek").value = step + 1;
    el("position").textContent = "Step " + (step + 1) + " / " + total +
      (step === first ? " · First error" : "");
    el("play").textContent = timer ? "Pause" : step === total - 1 ? "Replay" : "Play";
    [el("left"), el("right")].forEach((node, i) => {
      node.replaceChildren();
      const [actual, error] = item.actual[i];
      const expected = item.expected[i];
      const atEnd = step === total - 1;
      node.classList.toggle("error", error === step || (atEnd && actual !== expected));
      make(node, "h3", "History " + "AB"[i]);
      make(node, "strong", events[item.words[i][step]]);
      make(node, "p", error === step ? "First incorrect action" : error < 0 ? "No recorded error" :
        (error > step ? "Correct so far" : "First error at step " + (error + 1)));
      make(node, "p", "Answer at step " + total + " · " + actions[actual] + " · Expected " + actions[expected]);
    });
  }
  function jump(step) {
    clearInterval(timer);
    timer = null;
    show(step);
  }
  function choose() {
    item = data.failures[choices.value];
    if (!item) {
      el("case").textContent = "No failed held-out pairs in the listed methods.";
      return;
    }
    first = Math.min(...item.actual.map(pair => pair[1]).filter(i => i >= 0));
    total = item.words[0].length;
    el("seek").max = total;
    el("caseName").textContent = "Seed " + item.seed + " · " + item.cell + " · Pair ID " + item.index;
    jump(first);
  }
  choices.onchange = choose;
  el("seek").oninput = event => jump(Number(event.target.value) - 1);
  el("end").onclick = () => jump(total - 1);
  el("error").onclick = () => jump(first);
  el("play").onclick = () => {
    if (timer) return jump(pos);
    timer = setInterval(() => pos === total - 2 ? jump(total - 1) : show(pos + 1), 350);
    show(pos === total - 1 ? 0 : pos);
  };
  choose();
  el("missing").hidden = true;
  el("results").hidden = false;
}

if (globalThis.CPT_RESULTS) campaign(globalThis.CPT_RESULTS);
