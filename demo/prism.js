"use strict";

function showPrism(library, options = {}) {
  const fixed = options.fixed || "peak";
  const {panels, menus, vocabulary} = library;
  const $ = id => document.getElementById(id);
  const descriptions = {
    targeted:"Plans the first four purchases together. For each leading program, it aims to match Peak’s choice of program or identify the correct one at both checkpoints.",
    peak:"Greedily maximizes Gini disagreement among the most probable programs. Weighted disagreement over all programs breaks ties.",
    entropy:"Maximizes weighted Gini disagreement over all compatible programs.",
    myopic:"Plans only within the current replay, looking ahead at most two answers.",
    random:"Buys the first eligible question in the seeded shuffle.",
    ...options.descriptions
  };
  const role = options.role || {scan:"Primary comparison",fixture:"Fixed sensor replication",
    open:"Schedule transfer",burst:"Screen transfer",static:"Unrestricted comparison",
    shuffled:"V6 Shuffled comparison",cold:"V6 Cold comparison"};

  function firstChange(data,seed,budget) {
    const {targeted,[fixed]:peer} = data.probes[seed];
    for (let i=0; i<2*budget; ++i) {
      if (vocabulary[targeted[i]][0] !== vocabulary[peer[i]][0]) return i+1;
    }
    return 0;
  }
  const groupName = index => index ? "Question " + index : "Same questions";
  const filterOptions = [];
  for (const [key,label] of Object.entries(options.primaryFilters || {})) {
    const option = new Option(label,key);
    filterOptions.push(option);
    $("filter").add(option);
  }
  for (let i=0; i<=4; ++i) {
    const option = new Option(i ? "First difference at Q" + i : groupName(i),"diff" + i);
    filterOptions.push(option);
    $("filter").add(option);
  }
  const audit = {same:"Same table",exact:"Different and exact",inexact:"Different and inexact"};
  for (const [key,label] of Object.entries(audit)) {
    const option = new Option(label,"audit-"+key);
    $("filter").add(option);
    filterOptions.push(option);
  }
  function tableGroup(data,seed,budget) {
    const {targeted,[fixed]:peer} = data.models[seed][budget];
    return targeted === peer ? "same" : data.exact[targeted] ? "exact" : "inexact";
  }
  function controls(data,budget,peer) {
    for (const option of filterOptions) {
      const later = option.value.startsWith("diff") && Number(option.value.slice(4)) > 2*budget;
      const outOfScope = options.primaryFilters?.[option.value] &&
        ($("metric").value !== "complete" || $("task").value !== "primary");
      option.disabled = peer !== fixed || budget > 2 || later || !!outOfScope;
      if (option.disabled && option.selected) $("filter").value = "all";
    }
  }
  function filter(value,data,budget) {
    if (value.startsWith("audit-")) return seed => tableGroup(data,seed,budget) === value.slice(6);
    if (value.startsWith("diff")) return seed => firstChange(data,seed,budget) === Number(value.slice(4));
    if (options.primaryFilters?.[value]) return options.filter(value,data,budget);
  }
  function onPanel(data,{add,reset,pp,tone}) {
    options.onPanel?.(data,{add,reset,pp,tone});
    const block = $("auditRows");
    block.replaceChildren();
    const header = add(block,"div");
    for (const text of ["Budget",...Object.values(audit)]) add(header,"span",text);
    let exceptions = 0, changes = 0;
    for (const b of [1,2]) {
      const row = add(block,"div");
      add(row,"strong",b === 1 ? "1 replay" : "2 replays");
      const counts = {same:0,exact:0,inexact:0};
      for (const s of data.seeds) counts[tableGroup(data,s,b)]++;
      exceptions += counts.inexact;
      changes += counts.exact + counts.inexact;
      for (const [key,count] of Object.entries(counts)) {
        const button = add(row,"button",count,key === "exact" ? "pos" : key === "inexact" ? "miss" : "");
        button.value = "audit-"+key;
        button.disabled = !count;
        button.setAttribute("aria-label",audit[key]+" at budget "+b+" · "+count+" seeds");
        button.onclick = () => {
          reset(b,button.value);
          $("selection").scrollIntoView({block:"start"});
        };
      }
    }
    $("auditNote").textContent = (options.version >= 8 && !changes
      ? "Both methods deployed identical tables throughout the first two replays."
      : exceptions
      ? "Targeted deployed a different, inexact table at " + exceptions + " seed and budget combinations."
      : "Every change at one or two replays produced an exact controller on these seeds.") +
      (options.auditNote || " This check covers the sampled devices. Devices outside the leading program family may behave differently.");
    const draw = () => {
      const budget = Number($("traceBudget").value);
      const rows = $("firstChange");
      rows.replaceChildren();
      const gains = data.contrast[budget][fixed].per_seed;
      const groups = Array.from({length:2*budget+1},() => []);
      data.seeds.forEach((s,i) => groups[firstChange(data,s,budget)].push(gains[i]));
      const header = add(rows,"div");
      for (const text of ["First difference","Share of seeds","Seeds","Mean gain"]) add(header,"span",text);
      for (const index of [...groups.keys()].slice(1).concat(0)) {
        const values = groups[index], n = values.length;
        const gain = n ? values.reduce((x,y) => x+y,0)/n : 0;
        const row = add(rows,"button");
        row.disabled = !n;
        row.value = "diff"+index;
        add(row,"strong",groupName(index));
        add(add(row,"span","","comparisonBar"),"i").style.width = (100*n/data.seeds.length) + "%";
        add(row,"code",n);
        add(row,"code",n ? pp(gain) : "—",tone(gain));
        row.onclick = () => {
          reset(budget,row.value);
          $("selection").scrollIntoView({block:"start"});
        };
      }
      $("changeNote").textContent = "The methods bought identical questions on " + groups[0].length +
        " of " + data.seeds.length + " seeds. Gains compare clean pairs across all four scored families within each group.";
    };
    $("traceBudget").onchange = draw;
    draw();
  }

  function menusFor(data,seed) {
    return Object.fromEntries(data.arms.map(a => [a,menus[data.choices[seed][a]]]));
  }
  function inspect(data,seed,budget,peer,{add,title}) {
    const offered = menusFor(data,seed);
    const rows = $("windows");
    rows.replaceChildren();
    const limit = Math.min(4,2*budget);
    const header = add(rows,"div");
    add(header,"span","Eligible questions");
    for (let i=1; i<=limit; i++) add(header,"span","Q"+i);
    for (const a of ["targeted",peer]) {
      const row = add(rows,"div");
      add(row,"strong",title(a),a === "targeted" ? "pos" : "neg");
      offered[a].slice(0,limit).forEach(n => add(row,"span",n));
    }
    // The 24 bits are in predictor tie order. A paid answer removes any
    // assignment that predicted a different terminal response.
    const board = $("leaders");
    board.replaceChildren();
    const ports = [4,5,6,8];
    const actual = library.leaders.findIndex(key => ports.every((p,i) => data.bindings[seed][p] === key[i]));
    const slot = (mask,i) => !!(mask & (1<<i));
    const count = mask => library.leaders.filter((_,i) => slot(mask,i)).length;
    const show = (name,mask) => {
      const fit = 31 - Math.clz32(mask & -mask);
      $("leaderNote").textContent = name + " · " + count(mask) + " remaining. First in tie order is #" +
        (fit+1) + " (" + library.leaders[fit].join(", ") + "). True assignment is #" +
        (actual+1) + ". Order follows the ARM, CANCEL, SWAP and IDLE buttons.";
      options.onStage?.(data,seed,{name,mask,fit,actual,add});
      for (const button of board.querySelectorAll("button")) {
        button.setAttribute("aria-pressed",String(button.dataset.stage === name));
      }
    };
    add(board,"strong","Which of the 24 leading assignments survive?");
    add(board,"p","Select a row to see the predicted assignment. Dark marks show the first survivor. The outline marks the true assignment.","caption");
    const strip = (name,mask) => {
      const row = add(board,"button");
      row.dataset.stage = name;
      row.type = "button";
      add(row,"span",name);
      const band = add(row,"span","","possibilities");
      for (let i=0; i<24; i++) {
        const cell = add(band,"i");
        if (slot(mask,i)) cell.classList.add("possible");
        if (slot(mask & -mask,i)) cell.classList.add("selectedFit");
        if (i===actual) cell.classList.add("trueFit");
        cell.title = "#" + (i+1) + " · " + library.leaders[i].join(", ");
      }
      add(row,"code",count(mask));
      row.onclick = () => show(name,mask);
      return row;
    };
    const initial = data.initial[seed];
    strip("Start",initial);
    let selected;
    for (const a of ["targeted",peer]) {
      let mask = initial;
      for (let i=0; i<limit; i++) {
        mask &= library.responses[data.probes[seed][a][i]];
        const row = strip(title(a)+" Q"+(i+1),mask);
        if (a==="targeted") selected = row;
      }
    }
    selected.click();
    const scheduled = ["scan","fixture","open","burst"].includes(data.panel);
    const slots = [];
    if (scheduled) {
      for (let i=1; i<limit; i+=2) {
        const input = vocabulary[data.probes[seed].targeted[i]][0];
        slots.push("Q"+(i+1)+" · "+input.split("[")[1].split("]")[0]);
      }
    }
    $("windowNote").textContent = (scheduled
      ? "Scheduled flag readings on this seed — " + slots.join(", ") + ". "
      : options.windowNote?.[data.panel] || "All remaining questions stay available. ") +
      "Each method must skip the questions it already bought.";
  }
  const replicated = panels.scan?.decision.consistent && panels.fixture?.decision.consistent;
  showHorizon(library,{version:options.version || 7,fixed,descriptions,role,onPanel,controls,filter,menusFor,inspect,
    rule:options.rule || "Scan is primary. Fixture repeats the comparison with a fixed sensor. " +
         (replicated ? "Both passed consistency." : "Consistency was missed in at least one.") +
         " Comparisons across panels reuse the same test pairs and seeds."});
}
