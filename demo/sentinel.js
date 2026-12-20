"use strict";

function startSentinel(facts,library) {
  const R = globalThis.SentinelRegistry(library);
  if (facts?.receipt !== library.receipt || facts?.version !== 11) throw Error("Mismatched V11 receipts.");
  const $ = id => document.getElementById(id);
  const add = (parent,tag,text="",cls="") => {
    const el = document.createElement(tag);
    el.className = cls;
    el.textContent = text;
    parent.append(el);
    return el;
  };
  const count = n => n.toLocaleString("en-US");
  const title = s => s[0].toUpperCase()+s.slice(1);
  const pct = (n,places=2) => (100*n).toFixed(places)+"%";
  const diff = (n,d=3) => {
    if (n===0) return "0";
    const sign = n>0 ? "+" : "−";
    const mag = Math.abs(n*100);
    return sign+(mag<10**(-d) ? "<"+(10**(-d)).toFixed(d) : mag.toFixed(d));
  };
  const range = pair => diff(pair[0])+" to "+diff(pair[1])+" pp";
  const tint = n => n>0 ? "pass-text" : n<0 ? "low-text" : "";
  const labels = {long:"Long · checks",short:"Short · checks",double:"Two jobs",single:"One job"};
  const method = arm => arm==="targeted" ? "Targeted" : title(arm);
  const options = (key,pairs) => {
    $(key).replaceChildren();
    for (const [value,label] of pairs) $(key).add(new Option(label,value));
  };
  const params = new URLSearchParams(location.search);
  const ui = {suite:params.get("suite"),panel:params.get("panel"),seed:+params.get("seed"),
              peer:params.get("peer"),budget:Number(params.get("budget")),focus:"targeted"};
  if (!Object.hasOwn(labels,ui.suite)) ui.suite="long";
  if (!R.schedule.includes(ui.panel)) ui.panel="pulse";
  if (![1,2].includes(ui.budget)) ui.budget=1;
  if (!R.seeds.includes(ui.seed)) ui.seed=null;
  $("hold").checked=params.get("hold")==="1";
  for (const id of ["firstCheck","secondCheck"]) {
    const value=params.get(id);
    if (value!==null && /^(100|[1-9]?[0-9])$/.test(value)) $(id).value=value;
  }
  $("mixture").open=params.has("firstCheck") && !!facts.components?.[ui.suite];
  const section = () => facts.suites[ui.suite];
  ui.focus = params.get("workload")==="standard" ? "standard" :
             params.get("workload")==="inspected" ? "targeted" : section().focus;
  const current = () => section().panels[ui.panel][ui.budget][ui.focus+"-"+ui.peer];
  const scale = ["long","short","double","single"];
  const ordinary = ["pulse","blackout"];
  const scoreboard = (s,p,b) => facts.suites[s].panels[p][b][facts.suites[s].focus+"-guarded"];
  let totals,indices,curve,toastTimer;
  const query = () => new URLSearchParams({suite:ui.suite,panel:ui.panel,budget:ui.budget,
      seed:ui.seed,peer:ui.peer,hold:$("hold").checked ? 1 : 0,workload:ui.focus==="standard" ? "standard" : "inspected",
      ...($("mixture").open && !$("mixture").hidden ?
        {firstCheck:$("firstCheck").value,secondCheck:$("secondCheck").value} : {})});
  const permalink = () => location.href.split(/[?#]/)[0]+"?"+query();
  const notify = text => {
    $("notice").textContent=text; $("notice").hidden=false;
    clearTimeout(toastTimer);
    toastTimer=setTimeout(()=>{$("notice").hidden=true;},3600);
  };
  const download = (name,content,type) => {
    const url = URL.createObjectURL(new Blob([content],{type}));
    const a = document.createElement("a");
    a.href=url; a.download=name; a.click();
    setTimeout(()=>URL.revokeObjectURL(url),2000);
  };
  const csv = (name,rows) => download(name+".csv",rows.map(r=>r.join(",")).join("\r\n")+"\r\n","text/csv");
  function overview() {
    const passes=[];
    for (let block=0; block<2; block++) {
      const suites=scale.slice(block*2,block*2+2);
      const card=add($("overview"),"article","","matrix");
      const head=add(card,"div","","band");
      add(head,"h2",block ? "Original workloads" : "Inspected writes");
      const total=add(head,"strong","","tally");
      add(card,"p",block ? "Standard forecasts no checks on fresh V9 and V10 jobs." :
          "Targeted anticipates two checks before the final job.");
      const grid=add(card,"div","","grid");
      add(grid,"small","Replays");
      let n=0;
      for (const p of ordinary) for (const b of [1,2]) add(grid,"small",title(p)+" "+b);
      for (const s of suites) {
        add(grid,"b",labels[s].split(" ·")[0]);
        for (const p of ordinary) for (const b of [1,2]) {
          const r=scoreboard(s,p,b), yes=r.gate.consistent;
          if (yes) n++;
          const cell=add(grid,"button","","cell "+(yes ? "yes" : "no"));
          cell.textContent=(yes ? "✓ " : "× ")+diff(r.gain,2);
          cell.title=labels[s]+" · "+title(p)+" · "+b+(b===1 ? " replay" : " replays")+
              " · "+diff(r.gain)+" pp · "+(yes ? "Passed" : "Missed");
          cell.setAttribute("aria-label",cell.title);
          cell.dataset.key=[s,p,b].join("/");
          cell.onclick=()=>{
            Object.assign(ui,{suite:s,panel:p,budget:b,focus:facts.suites[s].focus,peer:"guarded"});
            render();
            if ($("detail").getBoundingClientRect().top>innerHeight*.6) $("detail").scrollIntoView();
          };
        }
      }
      passes.push(n);
      total.textContent=n+" / 8";
      total.classList.add(n===8 ? "pass-text" : "low-text");
    }
    const meta = library.mode==="development" ? "Development only · " : "Held out · ";
    $("design").textContent=meta+count(R.n)+" seeds · "+count(facts.cases)+" pairs · "+count(R.schedule.length)+" schedules";
    $("lede").textContent="The new policy passed "+passes[0]+" of 8 checks with register inspections and "+
      passes[1]+" of 8 on the original jobs. Each test compares the same devices at one or two replays.";
  }
  function filters() {
    $("suite").value=ui.suite; $("panel").value=ui.panel;
    $("workload").value=ui.focus==="standard" ? "standard" : "inspected";
    const candidates=ui.focus===section().focus ? R.arms.filter(a=>a!==ui.focus) : ["guarded","local"];
    if (!candidates.includes(ui.peer)) ui.peer="guarded";
    options("peer",candidates.map(a=>[a,method(a)]));
    $("peer").value=ui.peer;
    for (const b of $("budgets").children) b.setAttribute("aria-pressed",+b.value===ui.budget);
    for (const cell of document.querySelectorAll(".cell")) {
      cell.setAttribute("aria-pressed",ui.focus===section().focus && ui.peer==="guarded" &&
        [ui.suite,ui.panel,ui.budget].join("/")===cell.dataset.key);
    }
    const description=facts.schedule[ui.panel] || "No connector drawing. Drawing-based selectors use Myopic.";
    const align=ui.focus===section().focus ? "" : "Forecast mismatch. Only Guarded and Local were tested for this setting. ";
    $("context").textContent=align+description+" "+count(section().cases)+" pairs in this comparison.";
  }
  function comparison() {
    const r=current(),g=r.gate;
    $("compareLabel").textContent=method(ui.focus)+" vs "+method(ui.peer);
    $("gate").textContent=g.consistent ? "Passed" : "Missed";
    $("gate").className="pill "+(g.consistent ? "yes" : "no");
    $("gain").textContent=diff(r.gain)+" ";
    $("gain").className="gain "+tint(r.gain);
    add($("gain"),"small","pp");
    $("interval").textContent="Crossed 95% interval · "+range(r.crossed95);
    $("rates").replaceChildren();
    for (const [name,value] of [[ui.focus,r.targeted],[ui.peer,r.baseline]]) {
      const item=add($("rates"),"div");
      add(item,"span",method(name));
      add(item,"strong",pct(value,3));
    }
    $("familyBars").replaceChildren();
    const max=Math.max(1e-8,...Object.values(r.by_cell).map(Math.abs));
    for (const c of section().families) {
      const n=r.by_cell[c];
      const line=add($("familyBars"),"div","","family");
      add(line,"span",title(c));
      const axis=add(line,"div","","axis");
      const bar=add(axis,"i","",n<0 ? "negative" : "");
      const width=49*Math.abs(n)/max;
      bar.style.width=width+"%"; bar.style.left=(n<0 ? 50-width : 50)+"%";
      add(line,"code",diff(n),tint(n));
    }
    $("share").replaceChildren(); $("key").replaceChildren();
    const numbers=[r.wins,r.ties,r.losses];
    $("share").setAttribute("aria-label",r.wins+" wins, "+r.ties+" ties, "+r.losses+" losses");
    numbers.forEach((amount,i)=>{
      const block=add($("share"),"i");
      block.style.width=100*amount/R.n+"%";
      const tag=add($("key"),"span");
      const dot=add(tag,"i");
      for (const e of [dot,block]) e.style.setProperty("--tone",["#108371","#d4dfdc","#bc542e"][i]);
      add(tag,"b",count(amount)+" "+["wins","ties","losses"][i]);
      tag.append(" · "+pct(amount/R.n,1));
    });
    const pctWin=g.win_share==null ? "No changed seeds" : pct(g.win_share,1)+" wins among changed seeds";
    $("shareText").textContent=pctWin+". Exact recoveries rose on "+count(r.exact_counts.wins)+
      " seeds and fell on "+count(r.exact_counts.losses)+".";
    const checks=[[Object.values(r.by_cell).every(x=>x>0),"Gains in all four families"],
      [r.crossed95[0]>0,"Crossed lower endpoint above zero"],
      [10*g.informative>=R.n,count(g.informative)+" changed seeds · need "+count(Math.ceil(R.n/10))],
      [g.win_share>=.8,pctWin+" · need 80%"],
      [g.win_lower95>.5,"Win lower bound "+(g.win_lower95==null ? "unavailable" : pct(g.win_lower95))+" · above 50%"],
      [g.loss_upper95<=.05,"Loss upper bound "+pct(g.loss_upper95)+" · at most 5%"]];
    $("why").textContent="Consistency requirements · "+checks.filter(x=>x[0]).length+" of 6 met";
    $("tests").replaceChildren();
    for (const [pass,text] of checks) add($("tests"),"div",(pass?"✓ ":"× ")+text,pass?"pass-text":"low-text");
    $("strict").textContent="Strict test "+(g.strict?"passed":"missed")+". It requires wins on 80% of all seeds, including ties in the denominator. "+
      "The registered one-replay promotion test for "+method(section().focus)+" on "+title(ui.panel)+
      (section().decisions[ui.panel].promotion ? " passed." : " missed.");
    $("extraCI").textContent="Pair-only interval "+range(r.ci95)+". Seed-only interval "+range(r.seed95)+
       ". Based on "+count(facts.draws)+" paired draws. Bounds for the win and loss rates are one-sided at 95%.";
  }

  function replication() {
    const key=[ui.suite,ui.panel,ui.budget,ui.focus,ui.peer].join("/");
    const data=facts.replication?.rows[key];
    $("repeat").hidden=!data;
    if (!data) return;
    if (data.full.gain!==current().gain) throw Error("Replication and main comparisons disagree.");
    const passes=Number(data.first.passed)+Number(data.second.passed);
    $("repeatNote").textContent=passes+" of 2 halves met all six criteria. These checks use "+
      count(facts.replication.draws)+" new paired resamples. Gains and bounds are percentage points.";
    $("repeats").replaceChildren();
    const head=add(add($("repeats"),"thead"),"tr");
    for (const text of ["Seeds","Pairs","Gain","Crossed 95%","Adjusted lower","Consistency"]) add(head,"th",text);
    const body=add($("repeats"),"tbody");
    for (const part of ["first","second","full"]) {
      const row=add(body,"tr"),v=data[part],s=facts.replication.sets[part];
      add(row,"td",part==="full" ? "All seeds" : s.first+"–"+s.last);
      add(row,"td",count(v.pairs));
      add(row,"td",diff(v.gain),tint(v.gain));
      add(row,"td",range([v.crossed_lower,v.crossed_upper]));
      add(row,"td",diff(v.bonferroni_lower),tint(v.bonferroni_lower));
      add(row,"td",v.passed?"Passed":"Missed",v.passed?"pass-text":"low-text");
    }
  }

  function scores() {
    const data=section();
    totals=R.tables.map((_,idx)=>data.families.reduce((sum,c)=>sum+facts.scores[c][idx],0));
    indices=R.seeds.map(seed=>R.row(ui.panel,seed,ui.budget));
    const values=R.arms.map(()=>[0,0,0,0]);
    R.budgets.forEach((b,k)=>{
      for (const seed of R.seeds) {
        const row=R.row(ui.panel,seed,b);
        for (let j=0;j<R.arms.length;j++) values[j][k]+=totals[row[j]];
      }
    });
    curve=values.map(row=>row.map(n=>n/(data.cases*R.n)));
    const r=current();
    if (Math.abs(curve[R.arms.indexOf(ui.focus)][ui.budget-1]-r.targeted)>1e-12 ||
        Math.abs(curve[R.arms.indexOf(ui.peer)][ui.budget-1]-r.baseline)>1e-12) {
      throw Error("Controller counts disagree with the sealed comparisons.");
    }
    $("methods").replaceChildren();
    const head=add(add($("methods"),"thead"),"tr");
    add(head,"th","Method");
    for (const b of R.budgets) add(head,"th",b+" "+(b===1?"replay":"replays"));
    const body=add($("methods"),"tbody");
    for (const arm of [ui.focus,ui.peer,...R.arms.filter(x=>x!==ui.focus && x!==ui.peer)]) {
      const row=add(body,"tr","",arm===ui.focus?"chosen":arm===ui.peer?"rival":"");
      add(row,"td",method(arm));
      curve[R.arms.indexOf(arm)].forEach((v,k)=>add(row,"td",pct(v),R.budgets[k]===ui.budget?"active":""));
    }
    $("curveNote").textContent=title(ui.panel)+" · "+labels[ui.suite]+
      ". Complete pairs averaged over all seeds. Only the first two budgets have consistency tests.";
    const leader=facts.selected[ui.panel].winner[section().focus];
    $("selection").textContent="The strongest one-replay comparator on familiar validation jobs was "+
      method(leader)+" when excluding "+method(section().focus)+". This choice was recorded before the test.";
    const bound=facts.ceiling[ui.panel]?.[ui.budget];
    $("sensitivity").hidden=!bound;
    if (bound) {
      const row=bound.suites[ui.suite], cap=row.bound;
      const projected=row.all_orientations[ui.focus+"-guarded"];
      $("bound").replaceChildren();
      add($("bound"),"p","Over "+count(4*R.n)+" hypothetical placements, Guarded was exact on "+
        count(bound.guarded_exact)+". The maximum possible exact count was "+count(bound.max_exact)+".");
      add($("bound"),"p",method(ui.focus)+" against Guarded yielded "+count(projected.wins)+" wins, "+
          count(projected.ties)+" ties and "+count(projected.losses)+" losses. The change in accuracy was "+
          diff(projected.gain)+" pp.");
      if (row.scores) {
        const v=row.scores;
        const upper=k=>diff((v[k]-v.guarded)/v.seed_placement_pairs)+" pp";
        add($("bound"),"p","Even a buyer given all workload scores can add at most "+upper("protected")+
            " over Guarded while keeping each exact recovery at both budgets. Without that protection, the upper bound is "+
            upper("relaxed")+". These ceilings optimize this budget alone.");
      }
      add($("bound"),"p","The upper bound on changed outcomes with an 80% win share is "+pct(cap.expected_changed_ceiling)+
        (cap.population_can_meet_coverage ? ". This leaves the 10% requirement open." :
        ". This falls below the 10% requirement on these evenly weighted placements."));
      if (cap.max_win_share_at_10!==undefined) {
        add($("bound"),"p",cap.max_win_share_at_10===null ?
          "Even allowing losses, no plan reaches 10% changed placements under this model." :
          "Requiring at least 10% changed placements instead gives an upper bound of "+
          pct(cap.max_win_share_at_10)+" wins among changes. The test requires at least 80%.");
      }
    }
  }
  function prepareMix() {
    const mix=$("mixture"), programs=facts.components?.[ui.suite];
    mix.hidden=!programs;
    if (mix.hidden) return;
    const make=globalThis.SentinelMix(programs,indices,R.arms.indexOf(ui.focus),R.arms.indexOf(ui.peer));
    const source=[make(0,0),make(100,0),make(100,100)], official=current();
    for (const key of ["gain","wins","ties","losses"]) {
      if (source[2][key]!==official[key]) throw Error("Two-check replay differs from the published scores.");
    }
    $("mixScope").textContent=title(ui.panel)+" · "+labels[ui.suite]+" · "+ui.budget+
      (ui.budget===1 ? " replay. " : " replays. ")+"Change the inspection frequency with the forecast held fixed.";
    const headers=["Workload",method(ui.focus),method(ui.peer),"Change (pp)","Wins","Ties","Losses"];
    const names=["No checks","One check","Two checks","Your mix"];
    const update=()=>{
      const sample=make(+$("firstCheck").value,+$("secondCheck").value);
      $("firstValue").textContent=sample.first+"%";
      $("secondCheck").disabled=sample.first===0;
      $("secondValue").textContent=sample.first ? sample.second+"%" : "—";
      $("mixBand").replaceChildren();
      for (const w of sample.weights) add($("mixBand"),"span").style.width=w/100+"%";
      $("mixShares").textContent=sample.weights.map((w,i)=>names[i]+" "+(w/100)+"%").join("   ·   ");
      $("mixResult").textContent=method(ui.focus)+" vs "+method(ui.peer)+"   "+diff(sample.gain)+" pp";
      $("mixResult").className=tint(sample.gain);
      const rows=[...source,sample];
      $("mixRows").replaceChildren();
      const head=add(add($("mixRows"),"thead"),"tr");
      for (const h of headers) add(head,"th",h);
      const body=add($("mixRows"),"tbody");
      rows.forEach((r,i)=>{
        const tr=add(body,"tr","",i===3?"chosen":"");
        for (const x of [names[i],pct(r.buyer,3),pct(r.peer,3),diff(r.gain),count(r.wins),count(r.ties),count(r.losses)]) {
          add(tr,"td",x);
        }
      });
      $("exportMix").onclick=()=>csv(filename()+"-mix",[
        ["suite","panel","budget","buyer","peer","workload","none_pct","one_pct","both_pct",
          "buyer_rate","peer_rate","gain_pp","wins","ties","losses","receipt"],
        ...rows.map((r,i)=>[ui.suite,ui.panel,ui.budget,ui.focus,ui.peer,names[i],...r.weights.map(w=>w/100),
          r.buyer,r.peer,100*r.gain,r.wins,r.ties,r.losses,facts.receipt])]);
    };
    $("firstCheck").oninput=$("secondCheck").oninput=update;
    update();
  }
  function seedPair(seed,budget=ui.budget) {
    const row=budget===ui.budget ? indices[seed-R.first] : R.row(ui.panel,seed,budget);
    return [ui.focus,ui.peer].map(arm=>row[R.arms.indexOf(arm)]);
  }
  function trajectory(seed) {
    return R.budgets.map(budget=>{
      const codes=seedPair(seed,budget), complete=codes.map(k=>totals[k]);
      return {budget,codes,complete,gain:(complete[0]-complete[1])/section().cases};
    });
  }
  const sign = seed => {
    const [a,b]=seedPair(seed);
    return Math.sign(totals[a]-totals[b]);
  };
  function inspect(seed) {
    if (!R.seeds.includes(seed)) return;
    ui.seed=seed;
    $("seed").value=seed;
    $("openLive").href=$("liveTop").href=R.liveHref(ui);
    try { history.replaceState(null,"",permalink()); } catch { /* Local file URLs can be read-only. */ }
    const [a,b]=seedPair(seed), n=section().cases;
    const status=totals[a]===totals[b] ? "Tie" : totals[a]>totals[b] ? "Win" : "Loss";
    $("seedInfo").textContent=status+" · "+method(ui.focus)+" completed "+count(totals[a])+" of "+count(n)+
      " pairs and "+method(ui.peer)+" completed "+count(totals[b])+". "+
      (a===b ? "Both methods used the same controller." : "A seed win can still include individual lost pairs.")+
      ($("hold").checked ? " Seed pinned." : " New comparisons start at the first changed seed, if any.");
    $("trajectory").replaceChildren();
    for (const item of trajectory(seed)) {
      const tile=add($("trajectory"),"div","",ui.budget===item.budget ? "active" : "");
      add(tile,"small",item.budget+(item.budget===1?" replay":" replays"));
      add(tile,"strong",diff(item.gain,2)+" pp",tint(item.gain));
      add(tile,"small",item.complete.map(count).join(" vs ")+" pairs");
    }
    $("exportTable").textContent=method(ui.focus)+" CPT1 ↓";
    $("exportPeer").textContent=method(ui.peer)+" CPT1 ↓";
    $("examples").replaceChildren();
    for (const side of ["win","loss"]) {
      const saved=R.example(ui.suite,a,b,side);
      const tile=add($("examples"),"article");
      const winner=side==="win" ? ui.focus : ui.peer;
      const loser=side==="win" ? ui.peer : ui.focus;
      add(tile,"h3","Only "+method(winner)+" completes the pair");
      if (!saved) {
        add(tile,"p","No such pair for these two controllers in this workload.");
        continue;
      }
      add(tile,"p",title(saved.cell)+" · Pair "+count(saved.number)+" · "+method(loser)+
          " first fails at tick "+(saved.tick+1)+" of "+saved.words[0].length+".");
      add(tile,"a","Inspect this pair ↗").href=R.liveHref(ui,saved);
    }
    showPurchases();
  }

  let traceScript,decoded,request=0;
  async function purchaseData(panel) {
    if (!traceScript) traceScript=new Promise((resolve,reject)=>{
      const script=document.createElement("script");
      script.src="sentinel-traces.js";
      script.onload=resolve;
      script.onerror=()=>reject(Error("Missing the local question logs."));
      document.head.append(script);
    });
    await traceScript;
    const data=globalThis.CP_TRACES_V11;
    if (data?.receipt!==facts.receipt) throw Error("Mismatched question log.");
    if (!globalThis.DecompressionStream) throw Error("Open in a browser with gzip stream support to view the purchase log.");
    if (decoded?.panel===panel) return decoded.buffer;
    const bytes=Uint8Array.from(atob(data.logs[panel]), c=>c.charCodeAt(0));
    const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    const buffer=new DataView(await new Response(stream).arrayBuffer());
    if (buffer.byteLength!==41*4*R.n) throw Error("Incomplete question log.");
    decoded={panel,buffer};
    return buffer;
  }
  async function showPurchases() {
    const ticket=++request;
    if (!$("purchases").open) return;
    $("probes").replaceChildren();
    $("probeNote").textContent="Reading the saved questions…";
    try {
      const data=await purchaseData(ui.panel);
      if (request!==ticket) return;
      const at=i=>data.getUint32((41*(ui.seed-R.first)+i)*4,true);
      const order=Array.from({length:4},(_,k)=>(at(0) >>> (10+4*k))&15);
      $("probeNote").textContent=(order[0]?"Port order "+order.join(" · ")+". ":"No drawing. ")+
        (at(0)&1023)+" hypotheses after setup. Each line marks the device command in bold and gives its terminal answer.";
      for (const arm of [ui.focus,ui.peer]) {
        const col=add($("probes"),"article");
        add(col,"h3",method(arm));
        const list=add(col,"ol");
        for (let k=0;k<ui.budget*2;k++) {
          const v=at(1+4*R.arms.indexOf(arm)+k), code=v&511;
          const s=Math.floor(code/27), e=Math.floor(code%27/3), j=code%3;
          const item=add(list,"li",library.actions[(v>>>9)&3]+" · "+(v>>>11)+" remaining");
          const line=add(item,"code");
          const names=arr=>arr.map(x=>library.events[x]).join(" ");
          line.append(names(facts.access[s])+" ");
          add(line,"b",library.events[e]); line.append(" "+names(facts.probes[j]));
        }
      }
    } catch (error) {
      if (ticket===request) $("probeNote").textContent=error.message;
    }
  }
  function render(keep=false) {
    filters(); comparison(); replication(); scores(); prepareMix();
    for (const b of $("jump").children) b.disabled=!R.seeds.some(s=>sign(s)===+b.value);
    inspect((keep || $("hold").checked) && ui.seed!==null ? ui.seed : (R.seeds.find(s=>sign(s)!==0) || R.first));
  }
  $("jump").onclick=e=>{
    const button=e.target.closest("button");
    if (!button) return;
    for (let k=1;k<=R.n;k++) {
      const seed=R.first+(ui.seed-R.first+k)%R.n;
      if (sign(seed)===+button.value) { inspect(seed); return; }
    }
  };
  $("hold").onchange=()=>inspect(ui.seed);
  $("seed").min=R.first; $("seed").max=R.seeds.at(-1);
  $("seed").onchange=()=>{
    if ($("seed").reportValidity()) inspect(+$("seed").value);
  };
  $("seed").onkeydown=e=>{ if (e.key==="Enter") $("seed").onchange(); };
  $("suite").onchange=e=>{ ui.suite=e.target.value; ui.focus=section().focus; render(); };
  $("workload").onchange=e=>{ ui.focus=e.target.value==="standard" ? "standard" : "targeted"; render(true); };
  for (const key of ["panel","peer"]) $(key).onchange=e=>{ ui[key]=e.target.value; render(); };
  $("budgets").onclick=e=>{
    const b=e.target.closest("button");
    if (b) { ui.budget=+b.value; render(); }
  };
  $("purchases").ontoggle=showPurchases;
  const syncMix=()=>{
    try { history.replaceState(null,"",permalink()); } catch { /* Local file URLs can be read-only. */ }
  };
  $("mixture").ontoggle=syncMix;
  $("firstCheck").onchange=$("secondCheck").onchange=syncMix;
  $("copy").onclick=async()=>{
    try { await navigator.clipboard.writeText(permalink()); notify("Comparison link copied"); }
    catch { window.prompt("Copy the comparison link",permalink()); }
  };
  const filename=()=>["v11",ui.panel,ui.suite,ui.focus,ui.peer,ui.budget].join("-");
  $("exportTable").onclick=()=>{
    const raw=Uint8Array.from(R.tables[seedPair(ui.seed)[0]]);
    download(filename()+"-"+ui.seed+".cpt",raw,"application/octet-stream");
  };
  $("exportPeer").onclick=()=>{
    const raw=Uint8Array.from(R.tables[seedPair(ui.seed)[1]]);
    download(filename()+"-"+ui.seed+"-"+ui.peer+".cpt",raw,"application/octet-stream");
  };
  $("exportSeed").onclick=()=>{
    const [a,b]=seedPair(ui.seed);
    const obj={...ui,receipt:facts.receipt,programs:[a,b],complete:[totals[a],totals[b]],
      pairs:section().cases,trajectory:trajectory(ui.seed),win:R.example(ui.suite,a,b,"win"),loss:R.example(ui.suite,a,b,"loss")};
    download(filename()+"-"+ui.seed+".json",JSON.stringify(obj,null,2)+"\n","application/json");
  };
  $("exportCsv").onclick=()=>{
    const rows=[["seed","panel","suite","budget","method","peer","program","peer_program",
                 "complete","peer_complete","pairs","gain_pp","outcome"]];
    for (const seed of R.seeds) {
      const [a,b]=seedPair(seed);
      rows.push([seed,ui.panel,ui.suite,ui.budget,ui.focus,ui.peer,a,b,totals[a],totals[b],
        section().cases,100*(totals[a]-totals[b])/section().cases,["loss","tie","win"][sign(seed)+1]]);
    }
    csv(filename()+"-seeds",rows);
  };
  $("exportCurve").onclick=()=>{
    const rows=[["panel","suite","method",...R.budgets.map(b=>"accuracy_"+b)]];
    R.arms.forEach((a,k)=>rows.push([ui.panel,ui.suite,a,...curve[k]]));
    csv(filename()+"-accuracy",rows);
  };
  options("suite",Object.entries(labels));
  options("panel",R.schedule.map(s=>[s,title(s)]));
  $("source").textContent=count(facts.ticks)+" evaluation ticks · Receipt SHA-256 "+facts.receipt;
  overview();
  render(true);
  $("loading").hidden=true; $("study").hidden=false;
}

try { startSentinel(globalThis.CP_RESULTS_V11,globalThis.CP_MODELS_V11); }
catch (error) {
  document.getElementById("loading").textContent="This page needs the matching local V11 study files. "+error.message;
}
