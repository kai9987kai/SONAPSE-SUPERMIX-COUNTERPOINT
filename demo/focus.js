"use strict";

function showFocus(data) {
  const {seeds, budgets, arms, cells, scores, exact, primary, contrast, decision, selection, receipt} = data;
  const required = [primary,8];
  const tasks = ["relay","rearm","recovery","masked"];
  const earlier = cells.filter(c => !tasks.includes(c));
  const method = {
    targeted: "Minimizes expected next-state errors using the joint predictor and extra weight on edits that consume the guard.",
    weighted: "V3 Weighted selects questions by disagreement among rules for one output at a time.",
    frontier: "V3 Targeted favors questions that remove early competing rules.",
    predictive: "The original V2 baseline samples screened transitions without replacement.",
    random: "Shuffled individual questions with the V3 conditional predictor.",
    joint: "Uses weighted disagreement with the original joint model weights.",
    matched: "Uses weighted disagreement with the same acquisition weights and predictor as Targeted.",
    refit: "Reuses Weighted’s questions with the same joint predictor as Targeted.",
    prior: "V3 Prior uses Random’s questions and favors simpler rules when fitting."
  };
  const labels = {id:"Single edit",unknown:"Missing value",chain:"Chain",interrupt:"Interruption",
    transfer:"Transfer",cascade:"Cascade",relay:"Relay",rearm:"Rearm",recovery:"Recovery",masked:"Masked"};
  const $ = id => document.getElementById(id);
  function add(parent, tag, text = "", cls = "") {
    const node = document.createElement(tag);
    node.className = cls;
    node.textContent = text;
    parent.append(node);
    return node;
  }
  const title = key => key[0].toUpperCase() + key.slice(1);
  const pct = x => (x*100).toFixed(2) + "%";
  const points = x => (x > 0 ? "+" : "") + (x*100).toFixed(x && Math.abs(x) < .00005 ? 5 : 2);
  const pp = x => points(x) + " pp";
  const range = r => points(r[0]) + " to " + pp(r[1]);
  const tone = x => x > 0 ? "pos" : x < 0 ? "neg" : "";
  const sum = xs => xs.reduce((a,b) => a+b,0);
  const tally = rows => [rows.filter(r => r.d>0).length,rows.filter(r => !r.d).length,rows.filter(r => r.d<0).length];
  const fmt = n => n.toLocaleString("en-US");
  const replay = b => b + (b === 1 ? " replay" : " replays");
  const n = scores[seeds[0]][primary].targeted.relay.groups;
  const programs = function*() {
    for (const s of seeds) for (const b of budgets) for (const a of arms)
      yield [s,b,a,scores[s][b][a],exact[s][b][a]];
  };
  const count = (s,b,a,group,m) => m === "exact" ? +exact[s][b][a] :
    sum(group.map(c => scores[s][b][a][c][m]));

  function verify() {
    if (typeof decision.consistent !== "boolean" || typeof decision.promotion !== "boolean" ||
        !Number.isInteger(n) || n < 1 || !arms.includes(selection)) throw Error("Incomplete campaign.");
    for (const [,,,rows,equivalent] of programs()) {
      if (typeof equivalent !== "boolean") throw Error("Missing equivalence result.");
      for (const c of cells) {
        const r = rows[c];
        if (r.groups !== n || !Number.isInteger(r.complete) || !Number.isInteger(r.successes) ||
            r.complete < 0 || r.complete > r.successes || r.successes > n ||
            (equivalent && r.complete !== n)) throw Error("Invalid pair counts.");
      }
    }
    const denom = n * tasks.length;
    for (const b of Object.keys(contrast)) for (const peer of arms.filter(a => a !== "targeted")) {
      const r = contrast[b][peer];
      const values = a => seeds.map(s => count(s,b,a,tasks,"complete"));
      const x = values("targeted"), y = values(peer);
      const diffs = x.map((v,i) => v-y[i]);
      const total = denom * seeds.length;
      if (sum(x)/total !== r.targeted || sum(y)/total !== r.baseline || sum(diffs)/total !== r.gain ||
          diffs.some((d,i) => d/denom !== r.per_seed[i]) ||
          tally(diffs.map(d => ({d}))).join() !== [r.wins,r.ties,r.losses].join()) throw Error("Contrast mismatch.");
    }
  }

  function headline() {
    $("context").textContent = "Targeted vs Weighted · " + seeds.length + " training seeds";
    $("hash").textContent = receipt;
    for (const [id,key] of [["consistency","consistent"],["promotion","promotion"]]) {
      $(id).textContent = title(id) + (decision[key] ? " passed" : " missed");
      $(id).classList.toggle("pos", decision[key]);
    }
    for (const b of required) {
      const r = contrast[b].weighted, card = add($("highlights"),"article");
      add(card,"h3",replay(b) + " · " + (153+2*b) + " paid labels");
      const stats = add(card,"div","","metricRow");
      add(stats,"strong",pp(r.gain),tone(r.gain));
      add(stats,"span",pct(r.targeted) + " vs " + pct(r.baseline));
      add(card,"code","Joint 95% interval " + range(r.crossed95));
      const stripe = add(card,"div","","split"), outcomes = add(card,"div","","outcomes");
      for (const [value,word] of [[r.wins,"win"],[r.ties,"tie"],[r.losses,"loss"]]) {
        add(stripe,"i").style.width = (100 * value / seeds.length) + "%";
        add(outcomes,"span",value + " " + word + (value === 1 ? "" : word === "loss" ? "es" : "s"));
      }
    }
    for (const b of [1,2,...required]) {
      const m = contrast[b].matched, row = add($("matched"),"div",replay(b));
      row.dataset.budget = b;
      add(row,"strong",pp(m.gain),tone(m.gain));
      add(row,"small",m.wins + " W · " + m.ties + " T · " + m.losses + " L");
      row.title = "Targeted minus Matched · Joint 95% interval " + range(m.crossed95);
    }
    const losses = sum(budgets.map(b => seeds.filter(s => count(s,b,"targeted",tasks,"complete") <
      count(s,b,"matched",tasks,"complete")).length));
    $("seeLosses").hidden = !losses;
    $("seeLosses").textContent = "Inspect " + losses + (losses === 1 ? " loss" : " losses");
    const best = contrast[primary][selection];
    $("answer").textContent = (decision.consistent ? "Targeted passed" : "Targeted missed") +
      " the consistency requirement across Weighted and Predictive at both budgets. Promotion required a 10 pp lead over " +
      title(selection) + ", the validation winner. The gap at " + replay(primary) + " was " + pp(best.gain) +
      ". These results apply to this synthetic task.";
    const wins = Math.ceil(seeds.length*0.8);
    $("requirements").textContent = "Each comparison needs at least " + wins +
      " strict seed wins, positive mean gains on Relay, Rearm, Recovery and Masked, and a joint 95% interval above zero. All four comparisons must pass.";
    const item = (parent,label,shown,ok) => add(parent,"code",label + " " + shown,ok ? "" : "miss");
    for (const b of required) for (const peer of ["weighted","predictive"]) {
      const r = contrast[b][peer], pass = decision.gates[b][peer];
      const row = add($("tests"),"div","","gate");
      const worst = Math.min(...tasks.map(c => r.by_cell[c]));
      add(row,"strong",b + " · " + title(peer) + (pass ? " passed" : " missed"),pass ? "pos" : "miss");
      item(row,"Wins",r.wins,r.wins >= wins);
      item(row,"Lowest task gain",pp(worst),worst > 0);
      item(row,"Joint lower bound",pp(r.crossed95[0]),r.crossed95[0] > 0);
    }
    $("promotionRule").textContent = "Promotion also requires programs of at most 512 bytes, at least 90% clean pairs at " + replay(primary) +
      ", at least 10 pp gain, a positive pairs-only lower bound and no more than 2 pp loss on either familiar task. The validation winner is " + title(selection) + ".";
    for (const peer of new Set(["weighted","predictive","random",selection])) {
      const r = contrast[primary][peer], row = add($("guards"),"div","","gate");
      const worst = Math.min(r.by_cell.id,r.by_cell.unknown);
      add(row,"strong",title(peer));
      item(row,"Clean",pct(r.targeted),r.targeted+1e-12 >= .90);
      item(row,"Gain",pp(r.gain),r.gain+1e-12 >= .1);
      item(row,"Pairs lower bound",pp(r.ci95[0]),r.ci95[0] > 0);
      item(row,"Worst familiar",pp(worst),worst+1e-12 >= -.02);
    }
  }

  function intervals() {
    const b = Number($("focal").value);
    $("intervals").replaceChildren();
    for (const peer of arms.filter(a => a !== "targeted")) {
      const r = contrast[b][peer];
      const row = add($("intervals"),"div","","bounds");
      const label = add(row,"div");
      add(label,"strong",title(peer) + " · " + pp(r.gain),tone(r.gain));
      const requiredTest = required.includes(b) && ["weighted","predictive"].includes(peer);
      add(label,"small",(requiredTest ? "Required" : "Diagnostic") + " · " +
        (decision.gates[b][peer] ? "passed" : "missed"));
      for (const [key,name] of [["ci95","Pairs only"],["seed95","Seeds only"],["crossed95","Both"]]) {
        const item = add(row,"div");
        add(item,"small",name);
        add(item,"code",range(r[key]));
      }
    }
  }

  let budget, seed, filter, chart, metric, peer, group, denominator, summary, rows;
  const active = () => summary.find(d => d.b === budget);
  const matches = r => filter === "all" || filter === (r.d > 0 ? "win" : r.d < 0 ? "loss" : "tie");
  const taskName = () => metric === "exact" ? "All possible inputs" : $("task").selectedOptions[0].text;
  function recalculate() {
    metric = $("metric").value;
    peer = $("peer").value;
    const task = $("task").value;
    group = task === "primary" ? tasks : task === "secondary" ? earlier : [task];
    denominator = metric === "exact" ? 1 : group.length*n;
    $("task").disabled = metric === "exact";
    $("scope").textContent = (metric === "exact" ?
      "Exact means the controller matches the reference on every possible input history. Task filters do not apply." :
      fmt(denominator) + " pairs per seed. Each task has equal weight. A win means more successful pairs for Targeted.") +
      " The verdict above stays fixed.";
    summary = budgets.map(b => {
      const pairs = seeds.map(s => {
        const x = count(s,b,"targeted",group,metric), y = count(s,b,peer,group,metric);
        return {s,b,x,y,d:x-y};
      });
      const avg = k => sum(pairs.map(r => r[k]))/(seeds.length*denominator);
      return {b,pairs,x:avg("x"),y:avg("y"),d:avg("d"),tally:tally(pairs)};
    });
    $("exportLoss").disabled = !summary.some(r => r.tally[2]);
    render();
  }

  function drawChart() {
    const gap = chart === "gap";
    for (const id of ["gap","rates"]) $(id).setAttribute("aria-pressed",id === chart);
    for (const id of ["legend","curve","budgets","grid","scale","lossBar"]) $(id).replaceChildren();
    add($("legend"),"span",gap ? "Targeted leads" : "Targeted","pos");
    add($("legend"),"span",title(peer) + (gap ? " leads" : ""),"neg");
    const peak = Math.max(...summary.map(r => Math.abs(r.d)));
    const step = peak <= .01 ? .0025 : peak <= .1 ? .025 : peak <= .4 ? .1 : .25;
    const bound = gap ? Math.max(1,Math.ceil(peak/(2*step))) * 2*step : 1;
    const lo = gap ? -bound : 0;
    const y = x => 100 * (bound - x)/(bound-lo);
    for (let i=0;i<=4;i++) {
      const value = bound - (bound-lo)*i/4;
      const label = +(value*100).toFixed(2) + (gap ? "" : "%");
      add($("scale"),"span",label).style.top = (i*25) + "%";
      add($("grid"),"span","",Math.abs(value)<1e-10 ? "zero" : "").style.top = (i*25) + "%";
    }
    const keys = gap ? ["d"] : ["x","y"];
    // Offset coincident marks slightly so two perfect rates remain visible.
    const offset = (r,key) => gap || Math.abs(r.x-r.y) > .075 ? 0 : key === "x" ? -9 : 9;
    for (const key of keys) {
      const line = document.createElementNS("http://www.w3.org/2000/svg","polyline");
      line.setAttribute("points",summary.map((r,i) => (i+.5)*800/budgets.length + offset(r,key) + "," + y(r[key])*2).join(" "));
      line.setAttribute("stroke",key === "d" ? "#58707a" : key === "x" ? "var(--teal)" : "var(--indigo)");
      $("curve").append(line);
    }
    summary.forEach((r,i) => {
      const btn = add($("budgets"),"button");
      btn.setAttribute("aria-pressed",r.b === budget);
      btn.title = replay(r.b) + " · Targeted " + pct(r.x) + " vs " + title(peer) + " " + pct(r.y) +
        " · " + pp(r.d) + " · W / T / L " + r.tally.join(" / ");
      btn.setAttribute("aria-label",btn.title);
      for (const key of keys) {
        const cls = key === "d" ? tone(r.d) : key === "x" ? "pos" : "neg";
        const dot = add(btn,"i","",cls);
        dot.style.top = y(r[key]) + "%";
        dot.style.left = (50 + offset(r,key)) + "%";
      }
      add(add(btn,"strong",r.b),"small",points(r.d),tone(r.d));
      const losses = add($("lossBar"),"button",r.tally[2] + "L");
      losses.disabled = !r.tally[2];
      losses.title = "Inspect " + r.tally[2] + " seed losses at " + replay(r.b);
      losses.setAttribute("aria-label",losses.title);
      losses.onclick = () => {
        budget = r.b; filter = "loss"; seed = null; $("every").checked = false;
        render();
        $("seedHeading").scrollIntoView({block:"start"});
      };
      btn.onclick = () => {
        budget = r.b;
        $("every").checked = false;
        render();
        $("budgets").children[i].focus({preventScroll:true});
      };
    });
    const r = active();
    if (contrast[budget]) { $("focal").value = budget; intervals(); }
    $("numbers").replaceChildren();
    for (const [label,value,cls] of [["Targeted",pct(r.x),"pos"],[title(peer),pct(r.y),"neg"],
          ["Mean gain",pp(r.d),tone(r.d)],["Wins / ties / losses",r.tally.join(" / "),""]])
      add(add($("numbers"),"div",label),"strong",value,cls);
    let note = replay(budget) + " · " + taskName() + " · " + seeds.length + " seeds. Gains are percentage points (pp) over " + title(peer) + ".";
    if (metric === "complete" && group === tasks && contrast[budget]?.[peer])
      note += " Joint 95% interval " + range(contrast[budget][peer].crossed95) + ".";
    $("budgetNote").textContent = note;
  }

  function ledger() {
    const purchases = data.probes?.[seed], length = 2 * budget;
    $("ledger").hidden = !purchases?.targeted || !purchases[peer] || !rows.length;
    if ($("ledger").hidden) return;
    $("ledgerTitle").textContent = "Paid questions · Seed " + seed + " · " + replay(budget) + " · Targeted vs " + title(peer);
    if (!$("ledger").open) return;
    const first = purchases.targeted.slice(0,length), second = purchases[peer].slice(0,length);
    const same = first.map(([word],i) => word === second[i][0]);
    const prefix = same.includes(false) ? same.indexOf(false) : length;
    const changes = same.filter(v => !v).length;
    $("purchaseNote").textContent = "After 153 shared labels, each method bought " + length +
      " more answers. " + (prefix ? "They started with " + prefix + " identical " + (prefix === 1 ? "question." : "questions.") :
      "Their first questions differed.") + " Shading marks the " + changes + " of " + length +
      " positions where the questions differed. Answers are the recorded terminal labels.";
    $("probePeer").textContent = title(peer);
    $("probes").replaceChildren();
    const csv = ["seed,replays,peer,label_number,targeted_input,targeted_answer,peer_input,peer_answer,same_question"];
    first.forEach((pair,j) => {
      csv.push([seed,budget,peer,154+j,...pair,...second[j],+same[j]].join(","));
      if ($("different").checked && same[j]) return;
      const item = add($("probes"),"div","","purchase" + (same[j] ? "" : " distinct"));
      add(item,"span",154+j);
      for (const [word,answer] of [pair,second[j]]) {
        const col = add(item,"div");
        add(col,"code",word);
        add(col,"b",answer);
      }
    });
    if (!$("probes").children.length) add($("probes"),"p","All questions agree in order.","sub");
    $("orders").scrollTop = 0;
    $("exportProbes").onclick = () => download("questions-" + seed + "-" + budget + "-" + peer,csv);
  }

  function choose(i, focus) {
    const row = rows[i];
    const changed = budget !== row.b;
    seed = row.s;
    budget = row.b;
    if (changed) { drawChart(); rank(); }
    const list = $("seedList"), old = list.querySelector("[aria-pressed=true]"), btn = list.children[i];
    if (old) { old.tabIndex = -1; old.setAttribute("aria-pressed",false); }
    btn.tabIndex = 0;
    btn.setAttribute("aria-pressed",true);
    const offset = btn.getBoundingClientRect().top - list.getBoundingClientRect().top;
    if (offset < 0 || offset+btn.offsetHeight > list.clientHeight)
      list.scrollTop += offset - list.clientHeight/2 + btn.offsetHeight/2;
    if (focus) btn.focus({preventScroll:true});
    $("seed").value = seed;
    const m = metric === "exact" ? "complete" : metric;
    $("picked").textContent = replay(budget) + " · " + title(peer) + " · " + pp(row.d/denominator) +
      ". Counts show " + (m === "complete" ? "clean pairs" : "pairs with two correct final answers") +
      " out of " + fmt(n) + " per task.";
    $("breakdown").replaceChildren();
    const headers = add($("breakdown"),"div","","cell");
    for (const h of ["Task","Targeted","Peer","Δ pp"]) add(headers,"span",h);
    for (const c of [...tasks,...earlier]) {
      const r = add($("breakdown"),"div","","cell" + (metric !== "exact" && group.includes(c) ? " focus" : ""));
      const a = scores[seed][budget].targeted[c][m], b = scores[seed][budget][peer][c][m];
      add(r,"span",labels[c]); add(r,"code",a); add(r,"code",b);
      add(r,"code",points((a-b)/n),tone(a-b));
    }
    const exactness = a => title(a) + (exact[seed][budget][a] ? " matches the reference on every input." : " differs on at least one input.");
    $("equivalence").textContent = exactness("targeted") + " " + exactness(peer);
    const fragment = "#v4=" + [seed,budget,peer].join(",");
    $("launch").href = "live.html" + fragment;
    const example = row.d < 0 || (row.d === 0 && exact[seed][budget][peer]) ? "peer" : "target";
    $("example").href = "live.html?example=" + example + fragment;
    $("example").textContent = "Look for a " + (example === "peer" ? title(peer) : "Targeted") + " win";
    $("example").hidden = exact[seed][budget].targeted && exact[seed][budget][peer];
    ledger();
  }

  function listSeeds() {
    const all = $("every").checked;
    $("seedHeading").textContent = "Targeted vs " + title(peer);
    $("seedNote").textContent = "Lowest gains first. Select a row or use the up and down keys to inspect it.";
    for (const btn of $("filters").children) btn.setAttribute("aria-pressed",btn.value === filter);
    rows = (all ? summary.flatMap(r => r.pairs) : active().pairs).filter(matches).sort((a,b) => a.d-b.d || a.s-b.s || a.b-b.b);
    const list = $("seedList"), frag = document.createDocumentFragment();
    rows.forEach((r,i) => {
      const btn = add(frag,"button","","seedRow");
      btn.tabIndex = -1;
      btn.setAttribute("aria-pressed",false);
      btn.dataset.index = i;
      for (const value of [r.s,r.b,pct(r.x/denominator),pct(r.y/denominator)]) add(btn,"span",value);
      add(btn,"strong",points(r.d/denominator),tone(r.d));
    });
    list.replaceChildren(frag);
    $("shown").textContent = fmt(rows.length) + " of " + fmt(seeds.length * (all ? budgets.length : 1)) +
      " rows · " + (all ? "All budgets" : replay(budget)) + ". Positive gains favor Targeted.";
    $("inspect").hidden = !rows.length;
    if (!rows.length) {
      $("ledger").hidden = true;
      add(list,"p","No matching seeds. Try a different outcome or include every budget.","sub");
      return;
    }
    choose(Math.max(0,rows.findIndex(r => r.s === seed && r.b === budget)),false);
  }

  function rank() {
    $("rankTitle").textContent = replay(budget) + " · " + taskName() + " · " + $("metric").selectedOptions[0].text;
    $("ranking").replaceChildren();
    const means = Object.fromEntries(arms.map(a =>
      [a,sum(seeds.map(s => count(s,budget,a,group,metric)))/(seeds.length*denominator)]));
    for (const a of [...arms].sort((a,b) => means[b]-means[a])) {
      const targeted = a === "targeted";
      const row = add($("ranking"),targeted ? "div" : "button","","method " + (targeted ? "pos" : a === peer ? "neg" : ""));
      row.dataset.arm = a;
      add(row,"strong",title(a));
      add(add(row,"span"),"i").style.width = (means[a]*100) + "%";
      add(row,"code",pct(means[a]));
      add(row,"code",targeted ? "—" : pp(means.targeted-means[a]));
      add(row,"code",seeds.filter(s => exact[s][budget][a]).length + "/" + seeds.length);
      add(row,"small",method[a]);
      if (!targeted) {
        row.setAttribute("aria-pressed",peer === a);
        row.onclick = () => {
          $("peer").value = a;
          recalculate();
          $("ranking").querySelector("[aria-pressed=true]").focus({preventScroll:true});
        };
      }
    }
  }
  function render() { drawChart(); rank(); listSeeds(); }
  function reset(comparator = "weighted") {
    seed = seeds[0]; budget = primary; filter = "all"; chart = "gap";
    $("peer").value = comparator; $("task").value = "primary"; $("metric").value = "complete";
    $("different").checked = false;
    $("every").checked = false;
    recalculate();
  }
  function download(key, lines) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([lines.join("\r\n") + "\r\n"],{type:"text/csv;charset=utf-8"}));
    a.download = "counterpoint-v4-" + key + "-" + receipt.slice(0,10) + ".csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href),1000);
  }
  verify();
  headline();
  for (const b of budgets.filter(b => contrast[b])) $("focal").add(new Option(replay(b),b));
  $("focal").onchange = intervals;
  for (const a of arms) if (a !== "targeted") $("peer").add(new Option(title(a),a));
  for (const c of [...tasks,...earlier]) $("task").add(new Option(labels[c],c));
  for (const s of seeds) $("seed").add(new Option(s,s));
  for (const id of ["peer","metric","task"]) $(id).onchange = recalculate;
  for (const id of ["gap","rates"]) $(id).onclick = () => { chart = id; drawChart(); };
  for (const btn of $("filters").children) btn.onclick = () => { filter = btn.value; seed = null; listSeeds(); };
  $("every").onchange = listSeeds;
  $("ledger").ontoggle = ledger;
  $("different").onchange = ledger;
  $("seedList").onclick = event => {
    const btn = event.target.closest("button");
    if (btn) choose(Number(btn.dataset.index),true);
  };
  $("seedList").onkeydown = event => {
    const i = Number(event.target.dataset.index);
    if (event.key === "ArrowUp" || event.key === "ArrowDown") {
      event.preventDefault();
      choose(Math.min(rows.length-1,Math.max(0,i + (event.key === "ArrowUp" ? -1 : 1))),true);
    }
  };
  $("seed").onchange = () => {
    seed = Number($("seed").value);
    const i = rows.findIndex(r => r.s === seed && r.b === budget);
    if (i !== -1) choose(i,false);
    else { filter = "all"; listSeeds(); }
  };
  $("reset").onclick = () => reset();
  $("compareMatched").onclick = () => {
    reset("matched");
    $("peer").focus({preventScroll:true});
    $("peer").closest("section").scrollIntoView({block:"start"});
  };
  $("seeLosses").onclick = () => {
    reset("matched");
    filter = "loss"; seed = null; $("every").checked = true;
    listSeeds();
    $("seedHeading").scrollIntoView({block:"start"});
  };
  $("export").onclick = () => {
    const csv = ["seed,replays,method,cell,groups,complete,successes,exact"];
    for (const [s,b,a,byCell,e] of programs()) for (const c of cells) {
      const r = byCell[c];
      csv.push([s,b,a,c,r.groups,r.complete,r.successes,+e].join(","));
    }
    download("scores",csv);
  };
  $("exportLoss").onclick = () => {
    const csv = ["seed,replays,peer,task,metric,denominator,targeted,baseline,gain_pp"];
    const task = metric === "exact" ? "all" : $("task").value;
    for (const {pairs} of summary) for (const {s,b,x,y,d} of pairs) if (d < 0)
      csv.push([s,b,peer,task,metric,denominator,x,y,100*d/denominator].join(","));
    download("losses",csv);
  };
  $("issue").hidden = true;
  $("panel").hidden = false;
  reset();
}

try {
  showFocus(globalThis.CP_FOCUS);
} catch (error) {
  document.getElementById("panel").hidden = true;
  const issue = document.getElementById("issue");
  issue.hidden = false;
  issue.textContent = "Cannot display this campaign. Check that focus-data.js comes from the same V4 bundle.";
  console.error(error);
}
