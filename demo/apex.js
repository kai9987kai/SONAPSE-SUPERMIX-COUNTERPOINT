"use strict";

function showApex(library) {
  const $ = id => document.getElementById(id);
  const {panels,leaders} = library;
  const ports = [4,5,6,8];
  const commands = ["ARM","CANCEL","SWAP","IDLE"];
  const role = {
    ring:"Primary comparison",tile:"Replication",paired:"Transfer",
    stress:"Unreliable diagram",scan:"V7 Scan",fixture:"V7 Fixture",
    open:"V7 Open",burst:"V7 Burst",static:"V7 Static",shuffled:"V7 Shuffled",cold:"V7 Cold"
  };
  const descriptions = {
    targeted:"Plans four answers using the diagram. For each supported wiring at either checkpoint, it must recover that wiring or keep the controller Myopic would deploy.",
    myopic:"Plans two answers at a time to recover as many leading programs as possible. Ignores the diagram.",
    local:"Plans two answers at a time to recover as many diagram-compatible programs as possible. No protection constraint."
  };
  const found = (data,seed) => leaders.findIndex(row =>
    ports.every((port,i) => data.bindings[seed][port] === row[i]));
  const supported = (data,seed,i) => Boolean(data.plausible[seed] & (1<<i));
  const pct = x => (100*x).toFixed(2) + "%";

  function onPanel(data,{add,reset,pp,tone}) {
    const diagram = data.layout[data.seeds[0]].length > 0;
    const stress = data.panel === "stress";
    const note = $("layoutNote");
    if (stress) {
      const fits = data.seeds.filter(s => supported(data,s,found(data,s))).length;
      note.textContent = "The drawing fits " + fits + " of " + data.seeds.length +
        " devices by chance. The planner cannot see this check. A misleading diagram can cost accuracy.";
    } else if (diagram) {
      note.textContent = "The diagram narrows planning to four of 24 possible wirings. Myopic ignores it. All predictors still follow the same tie order across every program consistent with paid answers.";
    } else {
      note.textContent = "No diagram is available. Targeted and Local use Myopic’s rule here. These seven V7 conditions check behavior without the extra information.";
    }
    const effect = b => pp(data.contrast[b].local.baseline - data.contrast[b].myopic.baseline);
    $("controlNote").textContent = (diagram ?
      "Local uses the diagram one replay at a time. Compared with Myopic, its gain is " + effect(1) +
      " at one replay and " + effect(2) + " at two. Targeted also plans across both replays and protects Myopic’s prediction on supported devices. " :
      "All three use the same planning rule here. ") +
      "Select a gain to inspect Targeted against either control.";
    const grid = $("controlRows");
    grid.replaceChildren();
    const heading = add(grid,"div");
    for (const key of ["Budget","Targeted","Myopic","Local","vs Myopic","vs Local"]) add(heading,"span",key);
    const links = $("caseLinks");
    links.replaceChildren();
    for (const b of [1,2]) {
      const row = add(grid,"div");
      const label = b === 1 ? "1 replay" : "2 replays";
      const {myopic,local} = data.contrast[b];
      add(row,"strong",label);
      for (const x of [myopic.targeted,myopic.baseline,local.baseline]) add(row,"code",pct(x));
      for (const [peer,r,title] of [["myopic",myopic,"Myopic"],["local",local,"Local"]]) {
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
      for (const kind of ["win","loss"]) {
        const seed = data.seeds.find(s => data.examples[s][b][kind]);
        if (seed === undefined) continue;
        const item = data.examples[seed][b][kind];
        const who = kind === "win" ? "Targeted" : "Myopic";
        const a = add(links,"a",label+" · "+who+" only ↗",kind === "win" ? "pos" : "neg");
        a.href = "live.html?archive="+encodeURIComponent(item.key)+"#v8="+[seed,b,"myopic",data.panel].join(",");
        a.title = "First saved "+kind+" · Seed "+seed+" · Pair "+item.number+" · Tick "+(item.tick+1);
      }
    }
    links.hidden = !links.children.length;
  }

  function onStage(data,seed,{name,mask,fit,actual,add}) {
    const layout = data.layout[seed];
    $("connector").hidden = !layout.length;
    if (!layout.length) return;
    const fits = supported(data,seed,actual);
    $("fitStatus").textContent = fits ? "Device fits" : "Device outside diagram";
    $("fitStatus").className = fits ? "pos" : "miss";
    const order = layout.map(p => commands[ports.indexOf(p)]);
    const groups = data.panel === "tile" ? "Rows" : data.panel === "paired" ? "Socket pairs" : "Ring order";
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
  }
  const repeated = panels.ring.decision.consistent && panels.tile.decision.consistent;
  showPrism(library,{version:8,fixed:"myopic",role,descriptions,onPanel,onStage,
    auditNote:" This compares the sampled devices with Myopic. The protection only applies when the connector follows the diagram.",
    rule:"A replicated result requires both Ring and Tile. " +
         (repeated ? "Both passed consistency." : "At least one missed consistency.") +
         " Conditions share test pairs and training seeds."});
}
