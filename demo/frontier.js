"use strict";

function showFrontier(data) {
  const {seeds, budgets, primary, arms, cells, n, scores, contrast, selection, receipt, decision} = data;
  const shifts = ["chain", "interrupt", "transfer"];
  const tasks = {
    id: "Single edit", unknown: "Missing value", chain: "Chain", interrupt: "Interruption",
    transfer: "Transfer", cascade: "Cascade"
  };
  const descriptions = {
    targeted: "Selects individual questions that challenge the first plausible rules and their replacements.",
    predictive: "V2 baseline. Samples screened transitions without replacement, then predicts missing answers.",
    previous: "V2 Targeted. Gives priority to prediction errors on screened transitions.",
    random: "Shuffles the same individual questions available to Targeted.",
    uncertainty: "Asks where the remaining plausible rules disagree most, giving each rule equal weight.",
    weighted: "Asks where rules disagree most, giving simple rules more weight.",
    paired: "Applies the new targeting score to the two missing answers on each screened transition together.",
    prior: "Uses Random’s questions and favors simpler rules when fitting the model.",
    shortest: "Prioritizes short questions about observed prediction errors.",
    adaptive: "Updates uncertainty after each pair of answers on screened transitions.",
    coverage: "Balances replay counts across event types."
  };
  const $ = id => document.getElementById(id);
  function add(parent, tag, value = "", cls = "") {
    const el = document.createElement(tag);
    el.textContent = value;
    el.className = cls;
    parent.append(el);
    return el;
  }
  const name = key => key[0].toUpperCase() + key.slice(1);
  const sum = xs => xs.reduce((a, b) => a + b, 0);
  const pct = x => (100 * x).toFixed(2) + "%";
  const points = x => (x > 0 ? "+" : "") + (100 * x).toFixed(2);
  const pp = x => points(x) + " pp";
  const sign = x => x > 0 ? "pos" : x < 0 ? "neg" : "";
  const total = (s, b, arm, group, metric) =>
    sum(group.map(c => scores[s][b][arm][c][metric]));
  const mean = (b, arm, group, metric) =>
    sum(seeds.map(s => total(s,b,arm,group,metric))) / (seeds.length * group.length * n);
  const tally = xs => [xs.filter(d => d > 0).length, xs.filter(d => d === 0).length, xs.filter(d => d < 0).length];
  const rows = function*() {
    for (const seed of seeds) for (const budget of budgets)
      for (const arm of arms) for (const cell of cells)
        yield [seed, budget, arm, cell, scores[seed][budget][arm][cell]];
  };

  // Compare integer totals before rounding. Equal cell sizes give each task equal weight.
  const main = contrast.primary;
  function validate() {
    if (!Number.isInteger(n) || n < 1 || typeof decision.consistent !== "boolean" ||
        typeof decision.promotion !== "boolean" || !budgets.includes(primary) ||
        !arms.includes(selection) || !cells.includes("cascade") ||
        !shifts.every(c => cells.includes(c))) throw Error("Incomplete report");
    for (const [,,,,r] of rows()) {
      if (r.groups !== n || !Number.isInteger(r.complete) || !Number.isInteger(r.successes) ||
          r.complete < 0 || r.complete > r.successes || r.successes > n) throw Error("Invalid pair counts");
    }
    for (const [r, peer] of [[main,"predictive"],[contrast.pool,"random"],[contrast.strongest,selection]]) {
      const diff = (s, group) => total(s,primary,"targeted",group,"complete") - total(s,primary,peer,group,"complete");
      const diffs = seeds.map(s => diff(s,shifts));
      if (peer !== r.comparator || diffs.some((d,i) => d / (shifts.length*n) !== r.per_seed[i]) ||
          tally(diffs).join() !== [r.wins,r.ties,r.losses].join() ||
          mean(primary,"targeted",shifts,"complete") !== r.targeted ||
          mean(primary,peer,shifts,"complete") !== r.baseline ||
          cells.some(c => sum(seeds.map(s => diff(s,[c]))) / (seeds.length*n) !== r.by_cell[c]) ||
          sum(diffs) / (seeds.length*shifts.length*n) !== r.gain) throw Error("Contrast mismatch");
    }
  }

  function headline() {
    $("fixed").textContent = "Primary test · " + primary + " replays · " + seeds.length + " seeds";
    $("hash").textContent = receipt;
    for (const [id, label, pass] of [["consistency","Consistency",decision.consistent],
                                    ["promotion","Promotion",decision.promotion]]) {
      $(id).textContent = label + (pass ? " passed" : " missed");
      $(id).classList.toggle("pass", pass);
    }
    $("targeted").textContent = pct(main.targeted);
    $("baseline").textContent = pct(main.baseline);
    $("gain").textContent = pp(main.gain);
    for (const [key, label] of [["wins","wins"],["ties","ties"],["losses","losses"]]) {
      add($("stripe"),"i").style.width = (main[key] / seeds.length * 100) + "%";
      add($("tally"),"span",main[key] + " " + (main[key] === 1 ? {wins:"win",ties:"tie",losses:"loss"}[key] : label));
    }
    const passed = decision.by_design;
    const explanation = passed.primary === passed.pool
      ? "Targeted " + (passed.primary ? "passed" : "failed") + " both consistency checks, against Predictive and Random."
      : "Targeted passed the consistency check against " + (passed.primary ? "Predictive" : "Random") +
        " and failed against " + (passed.primary ? "Random" : "Predictive") + ". Both checks must pass.";
    $("interpretation").textContent = "Each seed faced " + (n * shifts.length).toLocaleString("en-US") +
      " held-out pairs. Gains vs Predictive by task · " + shifts.map(c => tasks[c] + " " + pp(main.by_cell[c])).join(", ") +
      ". " + explanation;
    const ranges = [["Pairs only",main.ci95],["Seeds only",main.seed95],["Pairs and seeds",main.crossed95]];
    const values = [main.gain, ...ranges.flatMap(([,r]) => r)];
    const margin = Math.max(.001, .1 * (Math.max(...values) - Math.min(...values)));
    const start = Math.floor((Math.min(...values) - margin)*100)/100;
    const stop = Math.ceil((Math.max(...values) + margin)*100)/100;
    const position = v => (100*(v-start)/(stop-start)) + "%";
    $("intervals").style.setProperty("--mid",position(main.gain));
    for (const v of [start,stop]) add($("bounds"),"span",Math.round(v*100) + " pp");
    for (const [label, [lo,hi]] of ranges) {
      const row = add($("intervals"), "div", "", "interval");
      add(row, "span", label);
      const rail = add(row, "div", "", "rail");
      const line = add(rail, "i", "", lo <= 0 && hi >= 0 ? "crosses" : "");
      line.style.left = position(lo);
      line.style.width = (100 * (hi-lo)/(stop-start)) + "%";
      add(rail, "b").style.left = position(main.gain);
      add(row,"code",points(lo) + " to " + points(hi));
    }
    $("uncertainty").textContent = "Resampling pairs and training seeds together " +
      (main.crossed95[0] > 0 ? "keeps the whole interval above zero." :
       main.crossed95[1] < 0 ? "keeps the whole interval below zero." : "leaves a tie within the interval.");
    const pool = contrast.pool;
    $("pool").textContent = pp(pool.gain);
    $("poolNote").textContent = "Targeted vs Random · " + pool.wins + " W · " + pool.ties + " T · " +
      pool.losses + " L. The joint 95% interval spans " + points(pool.crossed95[0]) + " to " + pp(pool.crossed95[1]) + ".";
    const winner = contrast.strongest;
    $("best").textContent = pp(winner.gain);
    $("competitor").textContent = "Targeted vs " + name(selection) + " · " + winner.wins +
      " W · " + winner.ties + " T · " + winner.losses + " L. Joint 95% interval " +
      points(winner.crossed95[0]) + " to " + pp(winner.crossed95[1]) +
      ". Promotion requires a mean gain of at least 10 pp.";
    const cascade = arm => mean(primary,arm,["cascade"],"complete");
    $("cascade").textContent = pp(cascade("targeted") - cascade("predictive"));
    $("cascadeNote").textContent = "Three active edits and a cancellation. Targeted " + pct(cascade("targeted")) +
      " vs Predictive " + pct(cascade("predictive")) + ". Scored separately from the primary test.";
  }

  function requirements() {
    for (const key of ["primary", "pool"]) {
      const r = contrast[key], passed = decision.by_design[key];
      const row = add($("criteria"),"article");
      add(row,"strong",name(r.comparator) + (passed ? " passed" : " missed"),passed ? "pass" : "miss");
      add(row,"code",pct(r.wins / seeds.length) + " wins");
      add(row,"code","Lowest task gain " + pp(Math.min(...shifts.map(c => r.by_cell[c]))));
      add(row,"code","Joint lower bound " + pp(r.crossed95[0]));
    }
    const item = (row, label, value, check) => add(row,"code",label + " " + value,check ? "" : "miss");
    for (const key of ["primary","pool","strongest"]) {
      const r = contrast[key], worst = Math.min(r.by_cell.id,r.by_cell.unknown);
      const row = add($("guardrails"),"article");
      add(row,"strong",key === "strongest" ? name(selection) + " (validation)" : name(r.comparator));
      item(row,"Clean",pct(r.targeted),r.targeted+1e-12 >= .90);
      item(row,"Gain",pp(r.gain),r.gain+1e-12 >= .10);
      item(row,"Pairs lower bound",pp(r.ci95[0]),r.ci95[0] > 0);
      item(row,"Worst familiar",pp(worst),worst+1e-12 >= -.02);
    }
  }

  let budget = primary, seed = seeds[0];
  function render(reveal = false) {
    const peer = $("peer").value, metric = $("metric").value, cell = $("cell").value;
    const group = cell === "primary" ? shifts : [cell];
    const denominator = group.length * n;
    const count = (s,b,a) => total(s,b,a,group,metric);
    const gain = (s,b) => count(s,b,"targeted") - count(s,b,peer);
    const label = name(peer);
    $("scope").textContent = "Below, each gain is Targeted minus " + label +
      " in percentage points. Each replay adds two labels to the initial 153. The primary result above stays fixed.";
    const bySeed = seeds.map(s => {
      const values = budgets.map(b => gain(s,b));
      return {s, values, flips: Math.min(...values) < 0 && Math.max(...values) > 0};
    });
    $("budgets").replaceChildren();
    budgets.forEach((b,i) => {
      const values = bySeed.map(r => r.values[i]);
      const d = sum(values) / (denominator * seeds.length);
      const [w,t,l] = tally(values);
      const btn = add($("budgets"),"button",b + " replays");
      btn.setAttribute("aria-pressed", b === budget);
      add(btn,"strong",pp(d),sign(d));
      add(btn,"small",w + " W · " + t + " T · " + l + " L");
      btn.onclick = () => {
        budget = b;
        render(true);
        $("budgets").children[i].focus({preventScroll:true});
      };
    });

    const filter = $("filter").value;
    const filtered = bySeed.filter(r => {
      const d = r.values[budgets.indexOf(budget)];
      return filter === "all" || (filter === "flips" ? r.flips : filter === (d > 0 ? "wins" : d < 0 ? "losses" : "ties"));
    });
    if (filtered.length && !filtered.some(r => r.s === seed)) seed = filtered[0].s;
    $("seed").replaceChildren();
    $("matrix").replaceChildren();
    const scale = Math.max(1, ...bySeed.flatMap(r => r.values.map(Math.abs)));
    $("reversals").textContent = "Showing " + filtered.length + " of " + seeds.length +
      " seeds · " + bySeed.filter(r => r.flips).length + " budget reversals (↕) across all seeds.";
    if (!filtered.length) add($("matrix"),"p","No seeds match this filter. Choose another group or reset the filters.","caption");
    for (const {s,values,flips} of filtered) {
      $("seed").add(new Option(s,s));
      const row = add($("matrix"),"div","","matrixRow");
      const id = add(row,"span",s,s === seed ? "current" : "");
      if (flips) add(id,"small","↕","reverse").title = "Budget reversal";
      budgets.forEach((b,i) => {
        const d = values[i] / denominator;
        const btn = add(row,"button",points(d),sign(d));
        btn.setAttribute("aria-pressed", b === budget && s === seed);
        btn.tabIndex = b === budget && s === seed ? 0 : -1;
        btn.title = "Seed " + s + " · " + b + " replays · Targeted " + pct(count(s,b,"targeted")/denominator) +
          " vs " + label + " " + pct(count(s,b,peer)/denominator) + " · " + pp(d);
        btn.setAttribute("aria-label",btn.title);
        const alpha = 0.07 + 0.24 * Math.abs(values[i]) / scale;
        btn.style.background = d === 0 ? "#f0f2f2" : "rgba(" + (d > 0 ? "21,168,124," : "135,106,231,") + alpha + ")";
        btn.onclick = () => {
          seed = s;
          if (budget !== b && filter !== "flips") $("filter").value = "all";
          budget = b;
          render(true);
          $("matrix").querySelector("[aria-pressed=true]").focus({preventScroll:true});
        };
      });
    }
    $("detail").hidden = $("extremes").hidden = filtered.length === 0;
    if (filtered.length) {
      const sorted = [...filtered].sort((a,b) => a.values[budgets.indexOf(budget)] - b.values[budgets.indexOf(budget)]);
      const mid = (sorted.length-1)/2;
      const value = i => sorted[i].values[budgets.indexOf(budget)] / denominator;
      $("median").textContent = "Median " + pp((value(Math.floor(mid)) + value(Math.ceil(mid)))/2);
      for (const [id,i] of [["low",0],["high",sorted.length-1]]) {
        $(id).textContent = name(id) + " " + pp(value(i));
        $(id).title = "Inspect seed " + sorted[i].s + " at " + budget + " replays";
        $(id).onclick = () => { seed = sorted[i].s; render(true); };
      }
      $("seed").value = seed;
      const active = $("matrix").querySelector("[aria-pressed=true]");
      if (reveal) {
        const container = $("matrix");
        const y = active.getBoundingClientRect().top - container.getBoundingClientRect().top;
        if (y < 0 || y + active.offsetHeight > container.clientHeight)
          container.scrollTop += y - container.clientHeight/2 + active.offsetHeight/2;
      }
      $("selection").textContent = budget + " replays · " + denominator.toLocaleString("en-US") +
        " pairs · " + $("metric").selectedOptions[0].text;
      $("individual").replaceChildren();
      for (const arm of ["targeted",peer])
        add(add($("individual"),"div",name(arm)),"strong",pct(count(seed,budget,arm)/denominator));
      const d = gain(seed,budget) / denominator;
      add(add($("individual"),"div","Gain"),"strong",pp(d),sign(d));
      $("cells").replaceChildren();
      const headers = add($("cells"),"div","","cell");
      for (const h of ["Task","Targeted","Peer","Δ pp"]) add(headers,"span",h);
      for (const c of cells) {
        const r = add($("cells"),"div","","cell" + (group.includes(c) ? " focus" : ""));
        const a = scores[seed][budget].targeted[c][metric];
        const b = scores[seed][budget][peer][c][metric];
        add(r,"span",tasks[c]);
        add(r,"code",a);
        add(r,"code",b);
        add(r,"code",points((a-b)/n),sign(a-b));
      }
      $("note").textContent = "Correct pairs out of " + n.toLocaleString("en-US") + " per task. Peer is " +
        label + ". Shaded rows count toward this selection.";
      $("launch").href = "live.html#v3=" + [seed,budget,peer].join(",");
    }
    $("methodHeading").textContent = budget + " replays · " + $("cell").selectedOptions[0].text +
      " · " + $("metric").selectedOptions[0].text;
    const means = Object.fromEntries(arms.map(a => [a,mean(budget,a,group,metric)]));
    $("ranks").replaceChildren();
    for (const arm of [...arms].sort((a,b) => means[b]-means[a])) {
      const ref = arm === "targeted";
      const row = add($("ranks"),ref ? "div" : "button","", "rank " + (ref ? "pos" : peer === arm ? "neg" : ""));
      row.dataset.arm = arm;
      add(row,"strong",name(arm));
      add(add(row,"div","","bar"),"i").style.width = (100 * means[arm]) + "%";
      add(row,"code",pct(means[arm]));
      add(row,"code",ref ? "—" : pp(means.targeted - means[arm]));
      add(row,"small",descriptions[arm]);
      if (!ref) {
        row.setAttribute("aria-pressed",peer === arm);
        row.onclick = () => {
          $("peer").value = arm;
          render(true);
          $("ranks").querySelector("[aria-pressed=true]").focus({preventScroll:true});
        };
      }
    }
  }
  function reset() {
    budget = primary;
    seed = seeds[0];
    $("peer").value = "predictive";
    $("cell").value = "primary";
    $("metric").value = "complete";
    $("filter").value = "all";
    render(true);
  }
  validate();
  headline();
  requirements();
  for (const arm of arms) if (arm !== "targeted") $("peer").add(new Option(name(arm),arm));
  for (const c of cells) $("cell").add(new Option(tasks[c],c));
  for (const x of ["Seed",...budgets]) add($("axis"),"strong",x);
  for (const id of ["peer","cell","metric","filter"]) $(id).onchange = () => render(true);
  $("seed").onchange = () => { seed = Number($("seed").value); render(true); };
  $("reset").onclick = reset;
  $("matrix").onkeydown = e => {
    if (e.target.tagName !== "BUTTON") return;
    const button = e.target, row = button.parentElement;
    const col = [...row.children].indexOf(button);
    const next = {
      ArrowUp: row.previousElementSibling?.children[col],
      ArrowDown: row.nextElementSibling?.children[col],
      ArrowLeft: button.previousElementSibling,
      ArrowRight: button.nextElementSibling
    };
    if (Object.hasOwn(next,e.key)) {
      e.preventDefault();
      if (next[e.key]?.tagName === "BUTTON") next[e.key].click();
    }
  };
  $("export").onclick = () => {
    const csv = ["seed,replays,method,cell,groups,complete,successes"];
    for (const [s,b,a,c,r] of rows()) csv.push([s,b,a,c,r.groups,r.complete,r.successes].join(","));
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv.join("\r\n") + "\r\n"],{type:"text/csv;charset=utf-8"}));
    a.download = "counterpoint-v3-" + receipt.slice(0,10) + ".csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href),1000);
  };
  $("issue").hidden = true;
  $("panel").hidden = false;
  reset();
}

try {
  showFrontier(globalThis.CP_FRONTIER);
} catch (error) {
  document.getElementById("panel").hidden = true;
  const issue = document.getElementById("issue");
  issue.hidden = false;
  issue.textContent = "Cannot display this report. Check that frontier-data.js comes from the matching sealed run.";
  console.error(error);
}
