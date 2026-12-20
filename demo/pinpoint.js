"use strict";

// V5 through V10 use the same per-seed explorer. The fixed decision, labels
// and data schema are selected before rendering any interactive filters.
function showPinpoint(library, experiment = {}) {
  const {fixed = "matched", version = 5} = experiment;
  const core = experiment.families || ["braid","burst","latch","partial"];
  const names = {id:"Single edit", unknown:"Missing value", interrupt:"Interruption"};
  const shared = experiment.shared || {standard:153,lean:99};
  const descriptions = experiment.descriptions || {
    targeted:"Chooses questions by looking ahead up to two answers and comparing entire candidate programs.",
    matched:"V4 Matched. Uses weighted disagreement with the V4 joint predictor.",
    previous:"V4 Targeted. Chooses questions to reduce expected next-state errors.",
    refit:"Uses Matched’s questions with the new whole-program predictor.",
    entropy:"Chooses questions by weighted disagreement among the same candidate programs as Targeted.",
    random:"Uses randomly ordered questions with the new predictor.",
    steer:"Uses Targeted’s questions with the earlier joint predictor.",
    weighted:"V3 Weighted. Estimates disagreement separately for each output.",
    predictive:"V2 Predictive. Shuffles screened transitions and predicts the missing answers."
  };
  const $ = id => document.getElementById(id);
  function add(parent, tag, value = "", cls = "") {
    const el = document.createElement(tag);
    el.className = cls;
    el.textContent = value;
    parent.append(el);
    return el;
  }
  const title = s => names[s] || s[0].toUpperCase() + s.slice(1).replaceAll("_"," ");
  const sum = values => values.reduce((x,y) => x+y,0);
  const fmt = n => n.toLocaleString("en-US");
  const cost = b => b + (b === 1 ? " replay" : " replays");
  const labels = b => shared[panel] + 2*b;
  const pct = n => n == null ? "n/a" : (n*100).toFixed(2) + "%";
  const points = n => (n > 0 ? "+" : "") + (n*100).toFixed(n && Math.abs(n)<.00005 ? 5 : 2);
  const pp = n => points(n) + " pp";
  const range = a => points(a[0]) + " to " + pp(a[1]);
  const tone = d => d>0 ? "pos" : d<0 ? "neg" : "";
  const outcomes = ["win","tie","loss"];
  const outcome = d => d>0 ? "win" : d<0 ? "loss" : "tie";
  const exactGroup = (x,y) => x ? (y ? "both" : "first") : (y ? "second" : "neither");
  const tally = rows => outcomes.map(k => rows.filter(r => r.result === k).length);
  const plural = (n,k) => n + " " + k + (n === 1 ? "" : k === "loss" ? "es" : "s");
  const peers = () => data.arms.filter(a => a !== "targeted");
  const earlier = () => data.cells.filter(c => !core.includes(c));
  const id = (s,b,a) => data.models[s][b][a];
  const score = (s,b,a,c) => data.scores[id(s,b,a)][c];
  const exact = (s,b,a) => data.exact[id(s,b,a)];
  const exactTotal = (b,a) => data.seeds.filter(s => exact(s,b,a)).length;
  const link = (s,b,a) => "#v" + version + "=" + [s,b,a,panel].join(",");
  const mixed = (s,b) => {
    const cases = data.examples?.[s]?.[b];
    return !!(cases?.win && cases.loss);
  };
  let data, panel, budget, seed, peer, metric, tasks, stats, visible;

  // Use integer differences to classify ties, including when group sizes differ.
  const gcd = (x,y) => y ? gcd(y,x%y) : x;
  function measure(group,m) {
    if (m === "exact") return {den:1,count:(s,b,a) => +exact(s,b,a)};
    const sizes = group.map(c => score(data.seeds[0],data.primary,"targeted",c).groups);
    const common = sizes.reduce((x,y) => x*y/gcd(x,y),1);
    const weights = sizes.map(n => common/n);
    const count = (s,b,a) => sum(group.map((c,i) => score(s,b,a,c)[m] * weights[i]));
    return {den:common*group.length,count};
  }
  function compare(b,other,{den,count}) {
    const rows = data.seeds.map(s => {
      const x = count(s,b,"targeted"), y = count(s,b,other);
      return {s,x,y,d:x-y,result:outcome(x-y),eq:exactGroup(exact(s,b,"targeted"),exact(s,b,other))};
    });
    const average = key => sum(rows.map(row => row[key]))/(den*data.seeds.length);
    return {rows,den,wtl:tally(rows),targeted:average("x"),baseline:average("y"),gain:average("d")};
  }
  function verify() {
    const {seeds,arms,cells,models,decision,selection,receipt} = data;
    if (!seeds.length || !arms.includes(selection) || !receipt ||
        !["consistent","strict","promotion"].every(k => typeof decision[k] === "boolean"))
      throw Error("Incomplete campaign.");
    const sizes = cells.map(c => score(seeds[0],data.primary,"targeted",c).groups);
    const checked = new Set();
    for (const s of seeds) for (const b of data.budgets) for (const a of arms) {
      const key = models[s][b][a];
      if (checked.has(key)) continue;
      checked.add(key);
      if (!Number.isInteger(key) || typeof data.exact[key] !== "boolean") throw Error("Missing table.");
      cells.forEach((c,i) => {
        const {groups,complete,successes} = data.scores[key][c];
        if (groups !== sizes[i] || ![groups,complete,successes].every(Number.isInteger) || groups < 1 ||
            complete < 0 || complete > successes || successes > groups || (data.exact[key] && complete !== groups))
          throw Error("Invalid score.");
      });
    }
    const m = measure(core,"complete");
    for (const b of [1,2]) for (const peer of peers()) {
      const r = data.contrast[b][peer], t = compare(b,peer,m);
      if (r.gain !== t.gain || r.targeted !== t.targeted || r.baseline !== t.baseline ||
          [r.wins,r.ties,r.losses].join() !== t.wtl.join() ||
          r.per_seed.some((v,i) => v !== t.rows[i].d/t.den)) throw Error("Contrast mismatch.");
    }
  }

  function stripe(parent,values,onSelect) {
    const bar = add(parent,"div","","stripe"), row = add(parent,"div","","outcome");
    values.forEach((n,i) => {
      add(bar,"i").style.width = 100*n/data.seeds.length + "%";
      const k = outcomes[i];
      if (!onSelect) {
        add(row,"span",n + " " + k[0].toUpperCase(),tone(1-i));
        return;
      }
      const btn = add(row,"button",plural(n,k),tone(1-i));
      btn.disabled = !n;
      btn.onclick = () => onSelect(k);
      btn.title = "Inspect " + plural(n,k);
    });
  }
  function headline() {
    const {decision,contrast,seeds,selection} = data, n = seeds.length;
    for (const key of ["snapshots","flags","tests","checks"]) $(key).replaceChildren();
    $("context").textContent = "Targeted vs " + title(fixed) + " · " + fmt(n) + " seeds";
    $("hash").textContent = data.receipt;
    $("lab").href = "live.html" + link(seeds[0],data.primary,fixed);
    for (const [key,label] of [["consistent",version === 5 ? "V5 test" : "Consistency"],["strict","Strict test"],["promotion","Promotion"]])
      add($("flags"),"strong",label + (decision[key] ? " passed" : " missed"),decision[key] ? "pos" : "miss");
    for (const b of [1,2]) {
      const r = contrast[b][fixed];
      const card = add($("snapshots"),"article");
      const top = add(card,"div","","summaryRow");
      add(top,"h3",cost(b));
      add(top,"span",labels(b) + " paid labels","total");
      const rates = add(card,"div","","rates");
      for (const [a,rate,cls] of [["targeted",r.targeted,"pos"],[fixed,r.baseline,"neg"]]) {
        const box = add(rates,"div",title(a));
        add(box,"strong",pct(rate),cls);
        add(box,"small",exactTotal(b,a) + "/" + n + " exact");
      }
      const gain = add(rates,"div","Clean-pair gain");
      add(gain,"strong",pp(r.gain),tone(r.gain));
      add(gain,"small","Percentage points");
      stripe(card,[r.wins,r.ties,r.losses],k => {
        reset(b,k);
        $("selection").scrollIntoView({block:"start"});
      });
      const untied = r.wins+r.losses;
      add(card,"p",pct(r.wins/n) + " wins overall · " +
        (untied ? pct(r.wins/untied) + " among " + untied + " non-ties" : "All seeds tied"),"shares");
      add(card,"span","Joint 95% interval " + range(r.crossed95),"range");
      experiment.trials?.(card,r,add);
    }
    if (experiment.summary) {
      experiment.summary(data,{reset,add,pp,tone,title});
    } else {
      $("entropy").replaceChildren();
      for (const b of [1,2]) {
        const r = contrast[b].entropy, row = add($("entropy"),"div",cost(b));
        add(row,"strong",pp(r.gain),tone(r.gain));
        add(row,"small",r.wins + " W · " + r.ties + " T · " + r.losses + " L");
        row.title = "Targeted minus Entropy · Joint 95% interval " + range(r.crossed95);
      }
    }
    const best = contrast[1][selection];
    $("claim").textContent = "Consistency checks wins among non-ties and limits losses across all seeds. The strict test requires " +
      Math.ceil(.8*n) + " wins out of " + n + " at each budget. Promotion required a 10 pp lead over " +
      title(selection) + ", the validation winner. The one-replay gain was " + pp(best.gain) + ".";
    const both = seeds.filter(s => mixed(s,1));
    $("mixed").hidden = !both.length;
    $("pairNote").textContent = "A seed win can include individual pair losses. At one replay, each method solved a pair the other missed on " + both.length + " seeds.";
    if (both.length) $("mixedSeeds").textContent = "Inspect " + both.length + " seeds · Start at " + both[0] + " ↓";
    $("rule").textContent = "Both tests require a positive mean gain on each of the four scored families and a positive lower bound when resampling pairs and seeds together. Consistency needs at least 10% non-ties. Both budgets must pass. " +
      (experiment.rule || "The primary panel is Standard. Lean removes 54 initial labels for a separate stress test.");
    for (const b of [1,2]) {
      const r = contrast[b][fixed], g = decision.gates[b][fixed];
      const block = add($("tests"),"div");
      add(block,"h3",cost(b) + " · " + title(fixed));
      const test = (key,value,pass) => {
        const row = add(block,"div","","gate");
        add(row,"span",key);
        add(row,"code",value,pass ? "pos" : "miss");
      };
      test(version === 5 ? "V5 test" : "Consistency",g.consistent ? "Passed" : "Missed",g.consistent);
      test("Non-tied seeds ≥ 10%",g.informative + "/" + n,10*g.informative >= n);
      test("Wins among non-ties ≥ 80%",pct(g.win_share),g.win_share >= .8);
      test("95% lower bound on that share > 50%",pct(g.win_lower95),g.win_lower95 > .5);
      test("95% upper bound on all losses ≤ 5%",pct(g.loss_upper95),g.loss_upper95 <= .05);
      const min = Math.min(...core.map(c => r.by_cell[c]));
      test("Smallest family gain > 0",pp(min),min > 0);
      test("Joint 95% lower bound > 0",pp(r.crossed95[0]),r.crossed95[0] > 0);
      test("Wins among all seeds ≥ 80%",r.wins + "/" + n,r.wins >= .8*n);
      test("All-seed test",g.strict ? "Passed" : "Missed",g.strict);
    }
    $("promotion").textContent = "Promotion requires consistency, programs of at most 512 bytes and at least 90% clean pairs at one replay. Against " + title(fixed) + ", Random and the validation winner it also requires a 10 pp gain, a positive pairs-only lower bound and no more than 2 pp loss on either familiar family.";
    for (const a of new Set([fixed,"random",selection])) {
      const r = contrast[1][a], worst = Math.min(r.by_cell.id,r.by_cell.unknown);
      const row = add($("checks"),"div","","gate");
      add(row,"strong",title(a));
      add(row,"code","Clean " + pct(r.targeted),r.targeted + 1e-12 >= .9 ? "" : "miss");
      add(row,"code","Gain " + pp(r.gain),r.gain + 1e-12 >= .1 ? "" : "miss");
      add(row,"code","Lower bound " + pp(r.ci95[0]),r.ci95[0] > 0 ? "" : "miss");
      add(row,"code","Worst familiar " + pp(worst),worst + 1e-12 >= -.02 ? "" : "miss");
    }
  }

  function intervals() {
    const b = $("focal").value;
    $("bounds").replaceChildren();
    for (const a of peers()) {
      const r = data.contrast[b][a], row = add($("bounds"),"div","","interval");
      const label = add(row,"div");
      add(label,"strong",title(a) + " · " + pp(r.gain),tone(r.gain));
      add(label,"small",r.wins + " W · " + r.ties + " T · " + r.losses + " L");
      for (const [key,text] of [["ci95","Pairs"],["seed95","Seeds"],["crossed95","Pairs and seeds"]]) {
        const part = add(row,"div");
        add(part,"small",text);
        add(part,"code",range(r[key]));
      }
    }
  }
  function rank(m) {
    const rates = Object.fromEntries(data.arms.map(a =>
      [a,sum(data.seeds.map(s => m.count(s,budget,a)))/(m.den*data.seeds.length)]));
    $("rankingTitle").textContent = cost(budget) + " · " + $("metric").selectedOptions[0].text +
      (metric === "exact" ? "" : " · " + $("task").selectedOptions[0].text);
    $("methods").replaceChildren();
    for (const a of [...data.arms].sort((a,b) => rates[b]-rates[a])) {
      const main = a === "targeted";
      const row = add($("methods"),main ? "div" : "button","","method " + (main ? "pos" : a === peer ? "neg" : ""));
      row.dataset.method = a;
      add(row,"strong",title(a));
      add(add(row,"span","","comparisonBar"),"i").style.width = 100*rates[a] + "%";
      add(row,"code",pct(rates[a]));
      add(row,"code",main ? "—" : pp(rates.targeted-rates[a]));
      add(row,"code",exactTotal(budget,a) + "/" + data.seeds.length);
      add(row,"small",descriptions[a]);
      if (!main) {
        row.setAttribute("aria-pressed",a === peer);
        row.onclick = () => {
          $("peer").value = a;
          render();
          $("methods").querySelector("[aria-pressed=true]").focus({preventScroll:true});
        };
      }
    }
  }

  function render() {
    peer = $("peer").value;
    experiment.controls?.(data,budget,peer);
    metric = $("metric").value;
    const task = $("task").value;
    tasks = task === "primary" ? core : task === "secondary" ? earlier() : [task];
    const canInspectPairs = peer === fixed && metric === "complete" && tasks === core && budget <= 2 && !!data.examples;
    $("filter").querySelector('[value="mixed"]').disabled = !canInspectPairs;
    if (!canInspectPairs && $("filter").value === "mixed") $("filter").value = "all";
    $("task").disabled = metric === "exact";
    const m = measure(tasks,metric);
    stats = Object.fromEntries(data.budgets.map(b => [b,compare(b,peer,m)]));
    $("scope").textContent = "Targeted minus " + title(peer) + " in percentage points. " +
      (metric === "exact" ? "Exactness applies to the complete controller." :
       fmt(sum(tasks.map(c => score(data.seeds[0],budget,peer,c).groups))) + " pairs per seed. Each family has equal weight.") +
      " Filters leave the fixed verdict unchanged.";
    $("budgets").replaceChildren();
    data.budgets.forEach((b,i) => {
      const r = stats[b], btn = add($("budgets"),"button",cost(b));
      btn.setAttribute("aria-pressed",b === budget);
      add(btn,"strong",pp(r.gain),tone(r.gain));
      add(btn,"small",pct(r.targeted) + " vs " + pct(r.baseline));
      stripe(btn,r.wtl);
      btn.onclick = () => {
        budget = b;
        render();
        $("budgets").children[i].focus({preventScroll:true});
      };
    });
    drawMatrix();
    drawExact();
    rank(m);
    if (budget <= 2) $("focal").value = budget;
    intervals();
    filterRows();
  }

  function drawMatrix() {
    const matrix = $("matrix");
    matrix.replaceChildren();
    add(matrix,"strong","1 → 2");
    for (const k of outcomes) add(matrix,"strong",title(k),tone(1-outcomes.indexOf(k)));
    let stable = 0;
    for (const x of outcomes) {
      add(matrix,"strong",title(x),tone(1-outcomes.indexOf(x)));
      for (const y of outcomes) {
        const count = stats[1].rows.filter((r,i) => r.result === x && stats[2].rows[i].result === y).length;
        if (x === y) stable += count;
        const btn = add(matrix,"button",count);
        const color = y === "win" ? "19,165,118" : y === "loss" ? "134,98,216" : "125,149,160";
        btn.style.background = "rgba(" + color + "," + (.06+.44*Math.sqrt(count/data.seeds.length)) + ")";
        btn.disabled = !count;
        btn.title = title(x) + " to " + y + " · " + count + " seeds";
        btn.setAttribute("aria-label",btn.title);
        btn.value = x + "-" + y;
        btn.onclick = () => applyFilter(btn.value);
      }
    }
    $("stability").textContent = stable + " seeds kept the same outcome. " + (data.seeds.length-stable) +
      " changed between a win, tie or loss. Outcomes are relative to " + title(peer) + ".";
  }
  function drawExact() {
    $("exactTitle").textContent = "Exact controllers · " + cost(budget);
    $("exactRows").replaceChildren();
    const rows = stats[budget].rows;
    for (const [key,text,cls] of [["both","Both exact",""],["first","Only Targeted","pos"],
          ["second","Only " + title(peer),"neg"],["neither","Neither exact",""]]) {
      const count = rows.filter(r => r.eq === key).length;
      const btn = add($("exactRows"),"button",text,cls);
      btn.value = key;
      btn.disabled = !count;
      add(add(btn,"span","","comparisonBar"),"i").style.width = (count*100/rows.length) + "%";
      add(btn,"code",count);
      btn.onclick = () => applyFilter(key);
    }
    const tied = rows.filter(r => !r.d);
    const [wins,ties,losses] = tally(rows.map(r => ({result:r.eq === "first" ? "win" : r.eq === "second" ? "loss" : "tie"})));
    $("equivalence").textContent = "Exactness alone · " + wins + " W · " + ties + " T · " + losses + " L. Of " +
      tied.length + " ties at the selected score, " + tied.filter(r => r.eq === "both").length + " had two exact models.";
  }

  function applyFilter(value) {
    $("filter").value = value;
    seed = null;
    filterRows();
    $("selection").scrollIntoView({block:"start"});
  }
  function filterRows() {
    const f = $("filter").value;
    for (const btn of document.querySelectorAll("#matrix button,#exactRows button"))
      btn.setAttribute("aria-pressed",btn.value === f);
    const extra = experiment.filter?.(f,data,budget);
    visible = stats[budget].rows.filter((r,i) => extra ? extra(r.s) : f === "all" || f === r.result || f === r.eq ||
      (f === "inexact" && !exact(r.s,budget,"targeted")) || (f === "mixed" && mixed(r.s,budget)) ||
      (f === "unresolved" && !r.d && r.eq !== "both") ||
      f === stats[1].rows[i].result + "-" + stats[2].rows[i].result).sort((a,b) => a.d-b.d || a.s-b.s);
    $("selection").textContent = title(peer) + " · " + cost(budget);
    $("filterNote").textContent = visible.length + " of " + data.seeds.length + " training seeds · " +
      title(panel) + ". Peer is " + title(peer) + ".";
    $("exportSeeds").disabled = $("inspector").hidden = !visible.length;
    const list = $("seedList"), frag = document.createDocumentFragment();
    visible.forEach((r,i) => {
      const btn = add(frag,"button","","seeds");
      btn.tabIndex = -1;
      btn.dataset.index = i;
      btn.setAttribute("aria-pressed",false);
      for (const v of [r.s,pct(r.x/stats[budget].den),pct(r.y/stats[budget].den)]) add(btn,"span",v);
      add(btn,"strong",points(r.d/stats[budget].den),tone(r.d));
    });
    list.replaceChildren(frag);
    if (!visible.length) {
      $("ledger").hidden = true;
      add(list,"p","No seeds match this filter. Choose another group or reset filters.","caption");
    } else choose(Math.max(0,visible.findIndex(r => r.s === seed)),false);
  }
  function choose(i,focus) {
    const r = visible[i], list = $("seedList"), btn = list.children[i];
    seed = r.s;
    $("seed").value = seed;
    const old = list.querySelector("[aria-pressed=true]");
    if (old) { old.setAttribute("aria-pressed",false); old.tabIndex = -1; }
    btn.tabIndex = 0;
    btn.setAttribute("aria-pressed",true);
    const offset = btn.getBoundingClientRect().top-list.getBoundingClientRect().top;
    if (offset < 0 || offset+btn.offsetHeight > list.clientHeight)
      list.scrollTop += offset-list.clientHeight/2+btn.offsetHeight/2;
    if (focus) btn.focus({preventScroll:true});
    const order = data.seeds.indexOf(seed);
    $("selectionNote").textContent = cost(budget) + " · " + pp(r.d/stats[budget].den) + " vs " + title(peer) +
      ". First to second replay · " + title(stats[1].rows[order].result) + " → " + title(stats[2].rows[order].result) +
      ". Counts below show " + (metric === "successes" ? "correct final pairs." : "clean pairs.");
    const m = metric === "exact" ? "complete" : metric;
    $("detail").replaceChildren();
    const header = add($("detail"),"div","","family header");
    for (const x of ["Task","Targeted","Peer","Δ pp"]) add(header,"span",x);
    for (const c of [...core,...earlier()]) {
      const x = score(seed,budget,"targeted",c), y = score(seed,budget,peer,c), d = x[m]-y[m];
      const row = add($("detail"),"div","","family" + (metric !== "exact" && tasks.includes(c) ? " focus" : ""));
      row.title = fmt(x.groups) + " pairs in " + title(c);
      add(row,"span",title(c)); add(row,"code",x[m]); add(row,"code",y[m]); add(row,"code",points(d/x.groups),tone(d));
    }
    const status = a => title(a) + (exact(seed,budget,a) ? " matches every input." : " differs on at least one input.");
    $("exactNote").textContent = status("targeted") + " " + status(peer);
    const route = link(seed,budget,peer);
    $("archived").replaceChildren();
    if (peer === fixed && metric === "complete" && tasks === core && budget <= 2) {
      const examples = data.examples?.[seed]?.[budget];
      for (const side of ["win","loss"]) {
        const item = examples?.[side];
        if (!item) continue;
        const label = side === "win" ? "Targeted" : title(fixed);
        const anchor = add($("archived"),"a",label + " only · " + title(item.cell) +
          " · Pair " + item.number + " · Tick " + (item.tick+1) + " ↗",side === "win" ? "pos" : "neg");
        anchor.href = "live.html?archive=" + encodeURIComponent(item.key) + route;
      }
    }
    $("archive").hidden = !$("archived").children.length;
    $("launch").href = "live.html" + route;
    if ($("seedPermalink")) {
      const url = new URL(location.href);
      for (const [key,value] of Object.entries({seed,budget,peer,task:$("task").value,metric}))
        url.searchParams.set(key,value);
      url.hash = panel;
      $("seedPermalink").href = url.href;
    }
    const side = r.d < 0 || r.eq === "second" ? "peer" : "target";
    $("example").hidden = r.eq === "both";
    $("example").href = "live.html?example=" + side + route;
    $("example").textContent = "Find a " + (side === "peer" ? title(peer) : "Targeted") + " win";
    ledger();
    experiment.trajectory?.(data,seed,budget,peer,{add,title});
    experiment.inspect?.(data,seed,budget,peer,{add,title});
  }

  function ledger() {
    const probes = data.probes?.[seed];
    $("ledger").hidden = !visible.length || !probes?.targeted || !probes[peer];
    if ($("ledger").hidden) return;
    $("ledgerHeading").textContent = "Purchased questions · " + title(panel) + " · Seed " + seed + " · " + cost(budget);
    if (!$("ledger").open) return;
    const prefix = shared[panel], csv = ["panel,seed,replays,peer,label,targeted_input,targeted_answer,peer_input,peer_answer"];
    const candidates = data.remaining?.[seed];
    const menus = experiment.menusFor?.(data,seed);
    if (candidates) csv[0] += ",targeted_before,targeted_after,peer_before,peer_after";
    if (menus) csv[0] += ",targeted_eligible,peer_eligible";
    const container = $("questions");
    container.replaceChildren();
    const head = add(container,"div","","question");
    for (const text of ["Label","Targeted",title(peer)]) add(head,"strong",text);
    let diffs = 0;
    for (let i=0; i<2*budget; i++) {
      const unpack = token => experiment.vocabulary ? experiment.vocabulary[token] : token;
      const x = unpack(probes.targeted[i]), y = unpack(probes[peer][i]), different = x[0] !== y[0];
      if (different) diffs++;
      const row = add(container,"div","","question" + (different ? " diff" : ""));
      add(row,"span",prefix+i+1);
      const line = [panel,seed,budget,peer,prefix+i+1,...x,...y];
      for (const [a,[word,answer]] of [["targeted",x],[peer,y]]) {
        const col = add(row,"div");
        add(col,"code",word); add(col,"b",answer);
        if (candidates) {
          const [before,after] = candidates[a].slice(i,i+2);
          add(col,"small",before + " → " + after + " possible programs","remaining");
          line.push(before,after);
          if (menus) add(col,"small",menus[a][i]+" eligible questions","remaining");
        }
      }
      if (menus) line.push(menus.targeted[i],menus[peer][i]);
      csv.push(line.join(","));
    }
    $("ledgerNote").textContent = prefix + " shared labels came first. Shading marks " + diffs +
      " of " + 2*budget + " positions with different questions." + (experiment.questionNote?.(panel,seed) || "");
    container.scrollTop = 0;
    $("exportProbes").onclick = () => download("questions-" + seed + "-" + budget + "-" + peer,csv);
  }
  function download(key, lines) {
    const a = document.createElement("a");
    const pieces = lines instanceof Blob ? [lines] : [lines.join("\r\n") + "\r\n"];
    a.href = URL.createObjectURL(new Blob(pieces,{type:"text/csv;charset=utf-8"}));
    a.download = "counterpoint-v" + version + "-" + panel + "-" + key + "-" + data.receipt.slice(0,10) + ".csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href),1000);
  }
  $("export").onclick = () => {
    // The full panel can contain over a million rows. Keep only a small
    // chunk of transient strings and let the browser manage the rest.
    const parts = [];
    const csv = ["panel,seed,replays,labels,method,table_id,cell,groups,complete,successes,exact"];
    const flush = () => {
      if (csv.length) parts.push(new Blob([csv.join("\r\n") + "\r\n"]));
      csv.length = 0;
    };
    for (const s of data.seeds) for (const b of data.budgets) for (const a of data.arms) {
      const key = id(s,b,a);
      for (const c of data.cells) {
        const r = data.scores[key][c];
        csv.push([panel,s,b,labels(b),a,key,c,r.groups,r.complete,r.successes,+data.exact[key]].join(","));
        if (csv.length >= 8192) flush();
      }
    }
    flush();
    download("scores",new Blob(parts));
  };
  $("exportSeeds").onclick = () => {
    const csv = ["panel,seed,replays,peer,task,metric,targeted_fraction,baseline_fraction,gain_pp,first,second,exact_targeted,exact_peer"];
    const task = metric === "exact" ? "all" : $("task").value;
    for (const {s,x,y,d} of visible) {
      const i = data.seeds.indexOf(s), den = stats[budget].den;
      csv.push([panel,s,budget,peer,task,metric,x/den,y/den,100*d/den,stats[1].rows[i].result,
        stats[2].rows[i].result,+exact(s,budget,"targeted"),+exact(s,budget,peer)].join(","));
    }
    download("seeds-" + budget + "-" + peer,csv);
  };
  function reset(b=data.primary,f="all",comparator=fixed,task="primary",selection={}) {
    seed = f === "all" ? (selection.seed ?? data.seeds[0]) : null;
    budget = b;
    $("peer").value = comparator;
    $("metric").value = selection.metric ?? "complete";
    $("task").value = task;
    $("filter").value = f;
    render();
  }
  function openPanel() {
    const requested = location.hash.slice(1);
    const next = keys.includes(requested) ? requested : keys[0];
    if (panel === next) return;
    panel = next;
    data = library[panel];
    for (const button of $("panels").querySelectorAll("button")) button.setAttribute("aria-pressed",button.value === panel);
    $("peer").replaceChildren(...peers().map(a => new Option(title(a),a)));
    $("seed").replaceChildren(...data.seeds.map(s => new Option(s,s)));
    headline();
    reset();
  }
  const keys = version === 5 ? ["standard","lean"] : Object.keys(library);
  for (const key of keys) {
    data = library[key];
    if (data.receipt !== library[keys[0]].receipt || data.panel !== key || data.version !== version)
      throw Error("Mixed campaign receipts.");
    verify();
  }
  experiment.tabs?.(library,{add,pp,title,tone});
  for (const k of [...core,...library[keys[0]].cells.filter(c => !core.includes(c))]) $("task").add(new Option(title(k),k));
  for (const x of outcomes) for (const y of outcomes) $("filter").add(new Option(title(x)+" → "+title(y),x+"-"+y));
  for (const btn of $("panels").querySelectorAll("button")) btn.onclick = () => { location.hash = btn.value; };
  window.addEventListener("hashchange",openPanel);
  $("focal").onchange = intervals;
  for (const id of ["peer","task","metric"]) $(id).onchange = render;
  $("reset").onclick = () => reset();
  $("mixedSeeds").onclick = () => {
    const first = data.seeds.find(s => mixed(s,1));
    reset(1,"mixed");
    choose(visible.findIndex(r => r.s === first),false);
    $("archive").scrollIntoView({block:"center"});
  };
  if ($("compareEntropy")) $("compareEntropy").onclick = () => {
    reset(data.primary,"all","entropy");
    $("peer").focus({preventScroll:true});
    $("peer").closest(".controlsV5").scrollIntoView({block:"start"});
  };
  $("filter").onchange = () => { seed = null; filterRows(); };
  $("seed").onchange = () => {
    seed = Number($("seed").value);
    const i = visible.findIndex(r => r.s === seed);
    if (i >= 0) choose(i,false);
    else { $("filter").value = "all"; filterRows(); }
  };
  $("seedList").onclick = e => {
    const btn = e.target.closest("button");
    if (btn) choose(Number(btn.dataset.index),true);
  };
  $("seedList").onkeydown = e => {
    if (e.key === "ArrowUp" || e.key === "ArrowDown") {
      e.preventDefault();
      choose(Math.max(0,Math.min(visible.length-1,Number(e.target.dataset.index) + (e.key === "ArrowUp" ? -1 : 1))),true);
    }
  };
  $("ledger").ontoggle = ledger;
  $("issue").hidden = true;
  $("report").hidden = false;
  openPanel();
}

const edition = document.body.dataset.edition;
try {
  if (edition === "10") showBalance(globalThis.CP_BALANCE);
  else if (edition === "9") showDelta(globalThis.CP_DELTA);
  else if (edition === "8") showApex(globalThis.CP_APEX);
  else if (edition === "7") showPrism(globalThis.CP_PRISM);
  else if (edition === "6") showHorizon(globalThis.CP_HORIZON);
  else showPinpoint(globalThis.CP_PINPOINT);
}
catch (error) {
  document.getElementById("report").hidden = true;
  const issue = document.getElementById("issue");
  issue.hidden = false;
  issue.textContent = "Cannot display this report. Check that " +
    (edition === "10" ? "balance-data.js matches the current V10" :
     edition === "9" ? "delta-data.js matches the current V9" :
     edition === "8" ? "apex-data.js matches the current V8" :
     edition === "7" ? "prism-data.js matches the current V7" :
     edition === "6" ? "horizon-data.js matches the current V6" : "pinpoint-data.js matches the current V5") + " campaign.";
  console.error(error);
}
