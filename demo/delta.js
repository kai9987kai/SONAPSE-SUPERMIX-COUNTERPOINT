"use strict";

function showDelta(library, options = {}) {
  const version = options.version || 9;
  const $ = id => document.getElementById(id);
  const {panels,leaders,trajectories} = library;
  // Each registry entry stores one paid path and its candidate counts.
  // Keep seed and arm identities even when they reference the same path.
  for (const panel of Object.values(panels)) {
    panel.probes = {};
    panel.remaining = {};
    for (const s of panel.seeds) {
      const paths = panel.probes[s] = {}, counts = panel.remaining[s] = {};
      for (const a of panel.arms) {
        [paths[a],counts[a]] = trajectories[panel.traces[s][a]];
      }
    }
  }
  const ports = [4,5,6,8];
  const commands = ["ARM","CANCEL","SWAP","IDLE"];
  const role = {
    pulse:"Primary comparison",blackout:"Replication",duplex:"Transfer",rotary:"Transfer",
    ring:"V8 Ring",tile:"V8 Tile",paired:"V8 Paired",stress:"Unreliable diagram",
    scan:"V7 Scan",fixture:"V7 Fixture",open:"V7 Open",burst:"V7 Burst",
    static:"V7 Static",shuffled:"V7 Shuffled",cold:"V7 Cold"
  };
  const descriptions = {
    targeted:"Plans four answers. For each wiring that fits the diagram, it must match Local or improve the command ranking at both checkpoints. That protects every exact recovery.",
    local:"Plans two answers at a time to recover as many diagram-compatible programs as possible.",
    myopic:"Plans two answers at a time to recover as many leading programs as possible. Ignores the diagram.",
    ...options.descriptions
  };
  const armed = "Q2 and Q4 must read the flag in an armed state. Q1 and Q3 are unrestricted. ";
  const windowNote = {pulse:armed,rotary:armed,duplex:armed,
    blackout:"Q1 and Q2 are unrestricted. Q3 and Q4 can read only registers. "};
  const found = (data,seed) => leaders.findIndex(row =>
    ports.every((port,i) => data.bindings[seed][port] === row[i]));
  const supported = (data,seed,i) => Boolean(data.plausible[seed] & (1<<i));
  const pct = x => (100*x).toFixed(2) + "%";
  const primaryFilters = {
    ...options.primaryFilters,
    partialWin:"Both inexact · Targeted wins",
    partialTie:"Different, inexact · Tied",
    partialLoss:"Both inexact · Local wins"
  };

  // A win on the held-out histories does not establish exact recovery.
  function partialGroups(data,b) {
    const total = library.families.length*data.n;
    const groups = {partialWin:new Set(),partialTie:new Set(),partialLoss:new Set()};
    let contribution = 0, kept = 0, available = 0;
    data.seeds.forEach(s => {
      const {targeted,local} = data.models[s][b];
      if (data.exact[local]) {
        available++;
        if (data.exact[targeted]) kept++;
      }
      if (targeted === local || data.exact[targeted] || data.exact[local]) return;
      const d = library.families.reduce((sum,c) =>
        sum + data.scores[targeted][c].complete - data.scores[local][c].complete,0);
      contribution += d;
      groups[d > 0 ? "partialWin" : d < 0 ? "partialLoss" : "partialTie"].add(s);
    });
    return {groups,gain:contribution/(total*data.seeds.length),kept,available};
  }
  function filter(key,data,budget) {
    if (options.primaryFilters?.[key]) return options.filter(key,data,budget);
    const seeds = partialGroups(data,budget).groups[key];
    return s => seeds.has(s);
  }

  function partialStudy(data,{add,reset,pp,tone}) {
    const table = $("partialRows"), links = $("caseLinks");
    table.replaceChildren();
    links.replaceChildren();
    const header = add(table,"div");
    for (const title of ["Budget","Targeted wins","Ties","Local wins","Contribution"]) add(header,"span",title);
    const checkpoints = [];
    for (const b of [1,2]) {
      const {groups,gain,kept,available} = partialGroups(data,b);
      const row = add(table,"div"), label = b === 1 ? "1 replay" : "2 replays";
      add(row,"strong",label);
      checkpoints.push(available ? kept + " of " + available + " at " + label : "none to protect at " + label);
      for (const [key,seeds] of Object.entries(groups)) {
        const btn = add(row,"button",seeds.size,key === "partialWin" ? "pos" : key === "partialLoss" ? "neg" : "");
        btn.value = key;
        btn.disabled = !seeds.size;
        btn.setAttribute("aria-label",label + " · " + primaryFilters[key] + " · " + seeds.size + " seeds");
        btn.onclick = () => {
          reset(b,key);
          $("selection").scrollIntoView({block:"start"});
        };
      }
      add(row,"code",pp(gain),tone(gain));
      for (const kind of ["win","loss"]) {
        const partial = kind === "win" ? groups.partialWin : groups.partialLoss;
        const available = s => data.examples[s][b][kind];
        const seed = [...partial].find(available) ?? data.seeds.find(available);
        if (seed === undefined) continue;
        const item = available(seed);
        const who = kind === "win" ? "Targeted" : "Local";
        const context = partial.has(seed) ? " · Both inexact" : "";
        const link = add(links,"a",label+context+" · Only "+who+" solved this pair ↗",kind === "win" ? "pos" : "neg");
        link.href = "live.html?archive="+encodeURIComponent(item.key)+"#v"+version+"="+[seed,b,"local",data.panel].join(",");
        link.title = "Seed "+seed+" · Pair "+item.number+" · Tick "+(item.tick+1);
      }
    }
    links.hidden = !links.children.length;
    $("protectionNote").textContent = "Across all seeds, Targeted retained these exact Local outcomes — " +
      checkpoints.join(" and ") + ".";
  }

  function onPanel(data,helpers) {
    partialStudy(data,helpers);
    options.onPanel?.(data,helpers);
    const {add,reset,pp,tone} = helpers;
    const diagram = data.layout[data.seeds[0]].length > 0;
    const note = $("layoutNote");
    if (data.panel === "stress") {
      const fits = data.seeds.filter(s => supported(data,s,found(data,s))).length;
      note.textContent = "The drawing fits " + fits + " of " + data.seeds.length +
        " devices by chance. The planner cannot see this check. A misleading drawing can cost exact recoveries.";
    } else if (diagram) {
      note.textContent = "Targeted and Local use the same diagram. It narrows planning to four of 24 possible wirings. Myopic ignores it. All three deploy the first leading program consistent with the answers.";
    } else {
      note.textContent = "Without a diagram, Targeted and Local use Myopic’s rule. These seven V7 conditions check that fallback.";
    }
    const effect = b => pp(data.contrast[b].local.baseline - data.contrast[b].myopic.baseline);
    $("controlNote").textContent = "Local’s gain over Myopic is " + effect(1) +
      " at one replay and " + effect(2) + " at two. Select a gain to inspect Targeted against either control.";
    const grid = $("controlRows");
    grid.replaceChildren();
    const heading = add(grid,"div");
    for (const key of ["Budget","Targeted","Local","Myopic","vs Local","vs Myopic"]) add(heading,"span",key);
    for (const b of [1,2]) {
      const row = add(grid,"div");
      const label = b === 1 ? "1 replay" : "2 replays";
      const {myopic,local} = data.contrast[b];
      add(row,"strong",label);
      for (const x of [local.targeted,local.baseline,myopic.baseline]) add(row,"code",pct(x));
      for (const [peer,r,title] of [["local",local,"Local"],["myopic",myopic,"Myopic"]]) {
        const button = add(row,"button",pp(r.gain),tone(r.gain));
        button.value = peer;
        button.dataset.title = title;
        button.setAttribute("aria-label",label+" · Targeted vs "+title+" · "+pp(r.gain));
        button.title = "95% joint interval · " + r.crossed95.map(pp).join(" to ");
        button.onclick = () => {
          reset(b,"all",peer);
          $("peer").focus({preventScroll:true});
          $("peer").closest(".controlsV5").scrollIntoView({block:"center"});
        };
      }
    }
  }

  function onStage(data,seed,{name,mask,fit,actual,add}) {
    const layout = data.layout[seed];
    $("connector").hidden = !layout.length;
    if (!layout.length) return;
    const fits = supported(data,seed,actual);
    $("fitStatus").textContent = fits ? "Device fits" : "Device outside diagram";
    $("fitStatus").className = fits ? "pos" : "miss";
    const order = layout.map(p => commands[ports.indexOf(p)]);
    const groups = ["pulse","blackout","tile"].includes(data.panel) ? "Rows" :
      ["duplex","paired"].includes(data.panel) ? "Socket pairs" : "Ring order";
    const parts = groups === "Ring order" ? [order] : [order.slice(0,2),order.slice(2)];
    $("portNote").textContent = groups + " · " + parts.map(p => p.join(" → ")).join(" / ") +
      ". The four rows below show possible commands in that physical order. The device is revealed here after training.";
    const grid = $("layoutRows");
    grid.replaceChildren();
    const head = add(grid,"div");
    for (const key of ["ID",...order,"Status"]) add(head,"span",key);
    let remaining = 0;
    leaders.forEach((assignment,i) => {
      if (!supported(data,seed,i)) return;
      const alive = Boolean(mask & (1<<i));
      if (alive) remaining++;
      const row = add(grid,"div","",alive ? "alive" : "removed");
      add(row,"strong","#"+(i+1));
      for (const port of layout) add(row,"code",assignment[ports.indexOf(port)]);
      const status = [];
      if (i === actual) status.push("True");
      if (i === fit) status.push("First");
      add(row,"span",status.join(" · ") || (alive ? "Possible" : "Out"));
    });
    $("fitNote").textContent = name + " · " + remaining + " of 4 supported wirings survive. " +
      (supported(data,seed,fit) ? "The first surviving leader fits the diagram." :
      "The first surviving leader falls outside the diagram. The predictor keeps every leader consistent with the answers.");
    if (options.onFit) {
      options.onFit(leaders,fit,actual,data,seed);
      return;
    }
    const matches = cmd => leaders[fit][leaders[actual].indexOf(cmd)] === cmd;
    const rank = fit === actual ? "all commands correct" : !matches("ARM") ? "ARM misplaced" :
      !matches("SWAP") ? "ARM correct, SWAP misplaced" : "ARM and SWAP correct, two others misplaced";
    $("fitRank").textContent = "The planner prioritizes ARM, then SWAP, then the full wiring. " +
      "At this step, the leading assignment has " + rank + ". The clean-pair test scores the full histories.";
  }

  const repeated = panels.pulse.decision.consistent && panels.blackout.decision.consistent;
  showPrism(library,{version,fixed:"local",role,descriptions,onPanel,onStage,primaryFilters,filter,windowNote,
    auditNote:" The first table in this report separates wins from losses when neither controller is exact.",
    rule:options.rule || "A replicated result requires both Pulse and Blackout. " +
         (repeated ? "Both passed consistency." : "At least one missed consistency.") +
         " Conditions share test pairs and training seeds."});
}
