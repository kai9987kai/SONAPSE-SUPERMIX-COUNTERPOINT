"use strict";

function showBalance(library) {
  const $ = id => document.getElementById(id);
  const {panels,replication,practice} = library;
  const params = new URLSearchParams(location.search);
  const legacy = params.get("suite")==="replication";
  const suites = [
    {label:"Two jobs",data:panels,url:"balance.html",names:library.families},
    {label:"V9 replication",data:replication,url:"balance.html?suite=replication",names:library.prior}
  ];
  const pct = n => (100*n).toFixed(2)+"%";
  const points = n => (n>0 ? "+" : "")+(100*n).toFixed(2);
  const title = s => s[0].toUpperCase()+s.slice(1);
  function append(node,tag,text,cls="") {
    const el = document.createElement(tag);
    el.textContent = text;
    el.className = cls;
    node.append(el);
    return el;
  }

  // Render the eight fixed, equally required comparisons before switching the
  // explorer to the chosen suite. Keep both schedules visible together.
  let passed = 0, strict = 0, majorityTies = 0;
  for (const [j,suite] of suites.entries()) {
    const column = append($("suiteGrid"),"div","");
    const labels = append(column,"div","","suite-head");
    append(labels,"strong",suite.label);
    append(labels,"span",j ? "120–127 ticks" : "241–255 ticks");
    for (const panel of ["pulse","blackout"]) for (const b of [1,2]) {
      const data = suite.data[panel], row = data.contrast[b].local;
      const gate = data.decision.gates[b].local;
      const acceptable = row.crossed95[0]>0 && suite.names.every(c => row.by_cell[c]>0) &&
        gate.informative >= .10*panels[panel].seeds.length && gate.win_share>=.80 &&
        gate.win_lower95>.50 && gate.loss_upper95<=.05;
      if (Boolean(acceptable)!==gate.consistent) throw Error("Inconsistent Local decision");
      passed += Number(gate.consistent);
      strict += Number(gate.strict);
      majorityTies += Number(row.ties*2>row.wins+row.ties+row.losses);
      const link = append(column,"a","","suite-result");
      link.href = suite.url+(j?"&":"?")+"budget="+b+"#"+panel;
      link.onclick = event => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        if (Boolean(j)!==legacy) {
          location.href = link.href;
          return;
        }
        if (displayed===panel) active(b);
        else {
          pending = b;
          location.hash = panel;
        }
      };
      append(link,"span",title(panel)+" · "+b+(b===1 ? " replay" : " replays"));
      append(link,"code",points(row.gain)+" pp",row.gain>0 ? "pos" : "");
      append(link,"span",gate.consistent ? "Pass" : "Miss",gate.consistent ? "pass" : "miss");
      link.title = "Crossed 95% interval "+row.crossed95.map(points).join(" to ")+" pp · "+
        row.wins+" wins, "+row.ties+" ties, "+row.losses+" losses";
    }
  }
  $("bothFlag").textContent = passed+" of 8 passed";
  $("strictSummary").textContent = (majorityTies===8 ? "Most of the 4,096 seeds tied in every comparison. " : "")+
    "The stricter test counts wins across all seeds. "+strict+" of 8 passed it.";
  $("bothFlag").className = passed===8 ? "pass" : "miss";
  $("suiteSummary").textContent = suites[Number(legacy)].names.map(title).join(" · ")+" · 8,192 pairs each";
  $(legacy ? "repeat" : "jobs").setAttribute("aria-current","page");
  if (legacy) {
    library.families = library.prior;
    for (const [key,panel] of Object.entries(panels)) Object.assign(panel,replication[key]);
  }

  // The bundle carries integral per-controller counts. Rebuild both vectors
  // using the original order, including every repeated program and every tie.
  const totals = library.scores.map(row => library.families.reduce((n,c) => n+row[c].complete,0));
  for (const panel of Object.values(panels)) {
    const pairs = panel.n*library.families.length;
    for (const [b,peers] of Object.entries(panel.contrast)) for (const [peer,r] of Object.entries(peers)) {
      const diff = panel.seeds.map(s => {
        const row = panel.models[s][b];
        return totals[row.targeted]-totals[row[peer]];
      });
      const total = diff.reduce((n,x)=>n+x,0);
      r.per_seed = diff.map(x => x/pairs);
      r.leave_one_out = diff.map(x => (total-x)/(pairs*(diff.length-1)));
    }
  }

  let pending = Number(params.get("budget"));
  let displayed,active,restored = false;

  // The physical assignment is revealed by the evaluator. Keep this purely
  // descriptive breakdown separate from the registered, seed-weighted gate.
  const wiringKey = (data,s) => [4,5,6,8].map(i => data.bindings[s][i]).join(" ");
  let selectedWiring;
  function wiringStudy(data,reset) {
    const groups = new Map();
    for (const s of data.seeds) {
      const key = wiringKey(data,s);
      if (!groups.has(key)) groups.set(key,[]);
      groups.get(key).push(s);
    }
    const choose = key => {
      selectedWiring = key;
      $("filter").querySelector('[value="wiringGroup"]').textContent = "Wiring · "+key;
    };
    const buttons = $("wireBudget").querySelectorAll("button");
    function draw(b) {
      buttons.forEach(btn => btn.setAttribute("aria-pressed",Number(btn.value)===b));
      const node = $("wireRows");
      node.replaceChildren();
      const rows = Array.from(groups,([key,seeds]) => {
        let wins = 0, losses = 0, net = 0;
        for (const s of seeds) {
          const ids = data.models[s][b];
          const gap = totals[ids.targeted]-totals[ids.local];
          wins += Number(gap>0);
          losses += Number(gap<0);
          net += gap;
        }
        const n = seeds.length, gain = net/(n*data.n*library.families.length);
        return {key,wins,losses,ties:n-wins-losses,n,gain};
      }).sort((a,b) => a.gain-b.gain || a.key.localeCompare(b.key));
      if (!selectedWiring) choose(rows[0].key);
      const atRisk = rows.filter(r => r.losses>0);
      const equal = rows.reduce((s,r) => s+r.gain,0)/rows.length;
      $("wireGain").textContent = "Equal weight per wiring · "+points(equal)+" pp";
      $("wireNote").textContent = rows.reduce((n,r)=>n+r.losses,0)+" losing seeds across "+
        atRisk.length+" of "+rows.length+" observed wirings. The registered test weights each seed equally.";
      for (const {key,wins,ties,losses,n,gain} of rows) {
        const button = append(node,"button","");
        button.value = key;
        append(button,"strong",key);
        append(button,"code",points(gain)+" pp",gain>0?"pos":gain<0?"neg":"");
        append(button,"span",n+" seeds · "+wins+" wins · "+ties+" ties · "+losses+" losses");
        button.onclick = () => {
          choose(key);
          reset(b,"wiringGroup","local");
          $("selection").scrollIntoView({block:"start"});
        };
      }
    }
    selectedWiring = null;
    buttons.forEach(button => button.onclick=()=>draw(Number(button.value)));
    draw(1);
  }

  function onPanel(data,{reset,add,pp,tone}) {
    displayed = data.panel;
    wiringStudy(data,reset);
    $("jobs").href = "balance.html#"+data.panel;
    $("repeat").href = "balance.html?suite=replication#"+data.panel;
    active = b => {
      reset(b,"all","local");
      $("fixed").scrollIntoView({block:"start"});
    };
    if (data.budgets.includes(pending)) {
      const b = pending, seed = Number(params.get("seed"));
      const valid = (id,fallback) => Array.from($(id).options).some(o=>o.value===params.get(id))
        ? params.get(id) : fallback;
      // Only a fresh navigation can carry a selected seed. Switching panels
      // within this document should restore the usual panel defaults.
      const restore = !restored && params.has("seed") && data.seeds.includes(seed);
      const peer = valid("peer","local"), task = valid("task","primary"), metric = valid("metric","complete");
      pending = null;
      requestAnimationFrame(()=>{
        if (displayed!==data.panel) return;
        if (!restore) return active(b);
        reset(b,"all",peer,task,{seed,metric});
        $("inspector").scrollIntoView({block:"start"});
      });
    }
    restored = true;
    const grid = $("guardedRows");
    grid.replaceChildren();
    for (const b of [1,2]) {
      const r = data.contrast[b].guarded;
      const button = add(grid,"button");
      add(button,"strong",b===1?"1 replay":"2 replays");
      add(button,"span","Targeted "+pct(r.targeted)+" · Guarded "+pct(r.baseline));
      add(button,"code",pp(r.gain),tone(r.gain));
      button.onclick = () => {
        reset(b,"all","guarded");
        $("peer").closest(".controlsV5").scrollIntoView({block:"center"});
      };
    }
  }

  function onFit(leaders,fit,actual,data,seed) {
    const [count,plans] = library.plans[data.plans[seed]];
    const grid = $("planGrid");
    grid.replaceChildren();
    $("planNote").textContent = count+" joint deployment "+(count===1 ? "map met" : "maps met")+
      " the constraints. The plan below uses the public diagram and hypothetical answers.";
    const head = append(grid,"div","");
    for (const title of ["Device","1 replay","2 replays"]) append(head,"strong",title);
    for (const [t,x,a,y,b,first,second] of plans) {
      const row = append(grid,"div","",actual===t?"observed":"");
      append(row,"strong","#"+(t+1)+(actual===t?" ✓":""));
      for (const [start,end,gains] of [[x,a,first],[y,b,second]]) {
        const cell = append(row,"div","");
        append(cell,"span","#"+(start+1)+" → #"+(end+1));
        const n = gains.reduce((s,d)=>s+d,0);
        append(cell,"code",points(n/practice.pairs)+" pp",n>0?"pos":n<0?"neg":"");
        cell.title = practice.banks.map((bank,i)=>title(bank)+" "+points(gains[i]/4096)+" pp").join(" · ");
      }
    }
    const commands = ["ARM","CANCEL","SWAP","IDLE"];
    const roles = commands.map(cmd => leaders[fit][leaders[actual].indexOf(cmd)]);
    const relative = roles.map(r => [4,5,6,8][commands.indexOf(r)]).join(",");
    const hits = practice.agreements[relative];
    $("fitRank").textContent = "After revealing the device, the current leader maps ARM to "+roles[0]+
      " and SWAP to "+roles[2]+". Below is its agreement with that device on each practice workload. "+
      "During training, Targeted considered all four possible devices.";
    const bars = $("practiceBars");
    bars.replaceChildren();
    practice.banks.forEach((bank,i) => {
      const row = append(bars,"div","");
      append(row,"span",title(bank));
      const track = append(row,"div","");
      const rate = hits[i]*practice.banks.length/practice.pairs;
      append(track,"i","").style.width = 100*rate+"%";
      append(row,"code",pct(rate));
    });
  }

  showDelta(library,{version:10,onPanel,onFit,
    primaryFilters:{wiringGroup:"Selected wiring"},
    filter:(_key,data) => s => wiringKey(data,s)===selectedWiring,
    descriptions:{
      targeted:"Plans four questions on all supported wirings using a separate practice bank. Keeps every exact Local recovery on a valid drawing at one and two replays.",
      guarded:"V9 Targeted. Plans four questions and gives priority to correct ARM and SWAP ports."
    },
    rule:"Winning consistency requires at least 80% of changed seeds, a lower win bound above 50% and an upper loss bound of at most 5% overall. The full result requires all eight Pulse and Blackout checks across both suites."});
}
