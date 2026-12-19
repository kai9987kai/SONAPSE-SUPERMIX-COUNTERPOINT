"use strict";
function showReport(data, report) {
  if (!data || data.receipt !== report.receipt) throw Error("Model and report versions differ.");
  const $ = id => document.getElementById(id);
  const make = (parent, tag, text = "", cls = "") => {
    const el = document.createElement(tag);
    el.textContent = text;
    el.className = cls;
    parent.append(el);
    return el;
  };
  const pct = n => (100*n).toFixed(2) + "%";
  const pts = n => (n > 0 ? "+" : "") + (100*n).toFixed(2);
  const avg = xs => xs.reduce((a,b) => a+b,0)/xs.length;
  const title = x => x[0].toUpperCase() + x.slice(1);
  const names = Object.keys(data.models[data.seeds[0]][data.primary]);
  const tint = x => x > 0 ? "var(--teal)" : "var(--indigo)";
  const primary = report.contrast.primary;
  $("hash").textContent = data.receipt;
  $("verdict").textContent = primary.result === "pass" ? "Primary gate met" : "Promotion gate missed";
  const stat = (label, value) => make(make($("hero"),"div",label),"strong",value);
  stat("Targeted",pct(avg(primary.targeted)));
  stat("Predictive",pct(avg(primary.baseline)));
  stat("Difference",pts(primary.gain) + " pp");
  const wins = primary.per_seed.filter(x => x > 0).length;
  const ties = primary.per_seed.filter(x => x === 0).length;
  $("summary").textContent = "Across 1,152 held-out pairs, Targeted led on " + wins +
    " seeds, tied on " + ties + " and trailed on " + (data.seeds.length-wins-ties) +
    ". Its average stayed below the 90% requirement. Allowing the seed panel to vary puts zero inside the interval.";
  for (const [key, label] of [["ci95","Pairs only"],["crossed95","Pairs and seeds"]]) {
    make($("intervals"),"span",label + " · 95% interval  " + primary[key].map(pts).join(" to ") + " pp");
  }
  names.filter(m => m !== "targeted").forEach(m => $("peer").add(new Option(title(m),m)));
  data.seeds.forEach(s => $("pick").add(new Option(s,s)));
  const decode = x => Array.from(x.match(/../g), h => parseInt(h,16));
  const groups = report.words.map(([cell,i,x,y],k) => ({cell,i,number:k+1,words:[decode(x),decode(y)]}));
  let budget = data.primary, active, links = [], selected;
  const cells = () => $("cell").value === "all" ? ["chain","interrupt","transfer"] : [$("cell").value];
  const rate = (seed,b,arm) => avg(cells().map(c => {
    const row = report.scores[seed][b][arm][c];
    return row[$("metric").value]/row.groups;
  }));
  const mean = (b,arm) => avg(data.seeds.map(s => rate(s,b,arm)));
  const count = b => data.seeds.map(s => rate(s,b,"targeted") - rate(s,b,$("peer").value));
  function render() {
    const peer = $("peer").value;
    const n = groups.filter(g => cells().includes(g.cell)).length;
    $("description").textContent = "Choose a replay budget. Gains are percentage points over " + title(peer) +
        ". Filters affect the charts and pair explorer below.";
    $("budgets").replaceChildren();
    for (const b of data.budgets) {
      const btn = make($("budgets"),"button",b + " replays");
      btn.setAttribute("aria-pressed", b === budget);
      const delta = avg(count(b));
      make(btn,"code",pts(delta) + " pp").style.color = tint(delta);
      make(btn,"small",153+2*b + " labels");
      btn.onclick = () => { budget=b; render(); };
    }
    $("comparison").textContent = "Targeted minus " + title(peer) + " in percentage points. Pick a row to see its pairs.";
    const diffs = count(budget);
    const bound = Math.max(10, Math.ceil(Math.max(...diffs.map(Math.abs))*10)*10);
    $("seeds").replaceChildren();
    data.seeds.forEach((s,i) => {
      const row = make($("seeds"),"button","","difference");
      row.setAttribute("aria-pressed", String(s) === $("pick").value);
      const delta = diffs[i];
      make(row,"code",s);
      const bar = make(make(row,"div"),"i");
      const width = Math.abs(delta)*5000/bound;
      bar.style.width = width + "%";
      bar.style.left = (delta < 0 ? 50-width : 50) + "%";
      bar.style.background = tint(delta);
      make(row,"code",pts(delta));
      row.title = "Targeted " + pct(rate(s,budget,"targeted")) + " · " + title(peer) + " " + pct(rate(s,budget,peer));
      row.onclick = () => { $("pick").value=s; render(); $("pick").scrollIntoView({block:"center"}); };
    });
    const w = diffs.filter(v => v>0).length, l = diffs.filter(v => v<0).length;
    $("sensitivity").textContent = w + " wins · " + (diffs.length-w-l) + " ties · " + l +
      " losses. Axis spans ±" + bound + " pp.";
    $("denominator").textContent = n.toLocaleString("en-US") + " shared pairs per seed · " + data.seeds.length +
      " seeds · " + budget + " replays";
    $("ranks").replaceChildren();
    for (const m of names.slice().sort((a,b) => mean(budget,b)-mean(budget,a))) {
      const r = mean(budget,m);
      const row = make($("ranks"),"div","","bar");
      make(row,"span",title(m));
      const bar = make(make(row,"div"),"i");
      bar.style.width = r*100+"%";
      bar.style.background = m === "targeted" ? tint(1) : m === peer ? tint(-1) : "#78919a";
      make(row,"code",pct(r));
    }
    $("winner").textContent = title(report.selection) + " led eligible controls on validation. Shortest is a separate targeting variant. The top panel always uses Predictive.";
    inspect();
  }

  // Evaluate one history with no case metadata or outcomes passed to the model.
  function run(program, word, truth) {
    let state=0, first=-1, y;
    const ys=[];
    for (let i=0; i<word.length; i++) {
      const at=8+26*state+2*word[i];
      state=program[at]; y=program[at+1]; ys.push(y);
      if (truth && first<0 && y !== truth[i]) first=i;
    }
    return {ys,first};
  }

  function inspect() {
    const peer = $("peer").value, seed=$("pick").value;
    const progs=data.models[seed][budget], all=cells(), whole=$("metric").value === "complete";
    const totals={win:0,loss:0,both:0,none:0};
    const names=["targeted",peer];
    active = [];
    for (const g of groups) {
      if (!all.includes(g.cell)) continue;
      const truth = g.words.map(w => run(data.reference,w).ys);
      const predictions = names.map(m => g.words.map((w,i) => run(progs[m],w,truth[i])));
      const [a,b] = predictions.map(pair => pair.every((r,i) =>
        whole ? r.first < 0 : r.ys.at(-1) === truth[i].at(-1)));
      const outcome = a ? (b ? "both":"win") : (b ? "loss":"none");
      totals[outcome]++;
      active.push({g,truth,predictions,outcome});
    }
    for (const [i,arm] of names.entries()) {
      if (Math.round(rate(seed,budget,arm)*active.length) !== totals.both+totals[i ? "loss":"win"]) {
        throw Error("Archived counts do not match the controller. Rebuild the demo.");
      }
    }
    $("distribution").textContent = "Seed " + seed + " · " + totals.win + " targeted only · " +
      totals.loss + " " + peer + " only · " + totals.both + " both pass · " + totals.none + " both miss";
    comparePrograms(progs,peer,seed);
    filter();
  }
  function comparePrograms(progs,peer,seed) {
    const examples=LiveEngine.distinguish(data.reference,progs.targeted,progs[peer]);
    const labels=["Targeted",title(peer)];
    const winner=examples[0]?0:1;
    $("claim").textContent=examples.every(Boolean) ? "Each method can solve a history the other misses."
      : examples.some(Boolean) ? labels[winner]+" solves every history "+labels[1-winner]+" solves, plus others."
      : "Both methods solve exactly the same set of histories.";
    $("scope").textContent="Seed "+seed+" · "+budget+" replays · "+labels.join(" vs ")+
      ". This check uses every action in a single history. It ignores the task, pair and metric filters.";
    $("witnesses").replaceChildren();
    examples.forEach((word,i) => {
      const row=make($("witnesses"),"div");
      make(row,"strong",labels[i]+" alone passes");
      if (!word) {
        make(row,"p","No such history exists for these tables.","caption");
        return;
      }
      make(row,"code",word.map(x=>data.events[x]).join(" → "));
      const control=word.map((x,j)=>j===word.length-1 ? x : 12);
      const example={seed,budget:String(budget),peer,number:0,tick:word.length-1,words:[word,control]};
      make(row,"a","Replay "+word.length+" ticks →").href="live.html#case="+encodeURIComponent(JSON.stringify(example));
    });
  }
  function filter() {
    links = active.filter(item => $("filter").value === "any" || $("filter").value === item.outcome);
    const choices = $("pair");
    choices.replaceChildren();
    links.forEach(({g},i) => choices.add(new Option(title(g.cell)+" "+(g.i+1)+" · #"+g.number,i)));
    if (!links.length) choices.add(new Option("No matching pairs",""));
    choices.disabled=!links.length;
    $("case").hidden=!links.length;
    if (links.length) choose();
  }
  function choose() {
    const {g,truth,predictions}=links[Number($("pair").value)];
    $("diagnosis").replaceChildren();
    const peer=$("peer").value;
    const whole=$("metric").value==="complete";
    const answers = pair => pair.map(ys => data.actions[ys.at(-1)]).join(" / ");
    let tick=g.words[0].length-1;
    predictions.forEach((pair,i) => {
      const first=Math.min(...pair.map(r=>r.first<0 ? Infinity : r.first));
      const pass=whole ? !isFinite(first) : pair.every((r,j)=>r.ys.at(-1)===truth[j].at(-1));
      if (whole) tick=Math.min(tick,first);
      const panel=make($("diagnosis"),"div","",pass?"":"miss");
      make(panel,"strong",(i ? title(peer) : "Targeted")+" · "+(pass?"Pass":"Fail"));
      make(panel,"p","Final answers · "+answers(pair.map(r=>r.ys)));
      make(panel,"p","Expected · "+answers(truth));
      if (isFinite(first)) {
        const j=pair.findIndex(r=>r.first===first);
        make(panel,"p","First error · "+(first+1)+" · History "+"AB"[j]+" · "+data.events[g.words[j][first]]);
        make(panel,"p",data.actions[pair[j].ys[first]]+" instead of "+data.actions[truth[j][first]]);
      } else make(panel,"p","Both histories passed every tick.");
    });
    selected={seed:$("pick").value,budget:String(budget),peer,words:g.words,number:g.number,tick};
    $("open").href="live.html#case="+encodeURIComponent(JSON.stringify(selected));
  }
  function download(file, body, type) {
    const a=document.createElement("a");
    a.download=file;
    a.href=URL.createObjectURL(new Blob([body],{type}));
    a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  }
  $("save").onclick = () => {
    const {seed,budget,peer,number}=selected;
    const m=data.models[seed][budget];
    const tables={reference:data.reference, targeted:m.targeted, [peer]:m[peer]};
    download("pending-"+seed+"-"+number+".json", JSON.stringify({
      ...selected,format:"counterpoint.live.v2",stream:0,tables}),"application/json");
  };
  $("download").onclick = () => {
    const lines=[["seed","replays","labels","cell","method","groups","both_correct","complete_pairs"]];
    for (const seed of data.seeds) for (const c of cells()) for (const arm of names) {
      const r=report.scores[seed][budget][arm][c];
      lines.push([seed,budget,153+2*budget,c,arm,r.groups,r.successes,r.complete]);
    }
    download("counterpoint-v2-"+budget+"-"+$("cell").value+".csv", lines.map(r=>r.join(",")).join("\n")+"\n","text/csv");
  };
  const safe = fn => () => {try {fn();} catch (e) {fail(e);} };
  for (const id of ["pick","cell","peer","metric"]) $(id).onchange=safe(render);
  $("pair").onchange=safe(choose);
  $("filter").onchange=safe(filter);
  $("reset").onclick=safe(()=>{
    for (const id of ["cell","metric","pick","filter"]) $(id).selectedIndex=0;
    $("peer").value="predictive"; budget=data.primary; render();
  });
  render();
  $("app").hidden=false; $("problem").hidden=true;
}
function fail(e) {
  document.getElementById("app").hidden=true;
  const p=document.getElementById("problem");
  p.hidden=false; p.textContent=e.message;
}
try { showReport(globalThis.CP_LIVE,globalThis.CP_REPORT); } catch(e) {fail(e);}
