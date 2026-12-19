"use strict";

// Horizon shares one question dictionary and one verified score registry
// across all panels. Collapse identical content, never training seeds.
function showHorizon({panels,families,vocabulary,scores,exact}, options = {}) {
  const fixed = options.fixed || "entropy";
  const shared = {};
  for (const [name,panel] of Object.entries(panels)) {
    Object.assign(panel,{scores,exact});
    shared[name] = panel.common;
  }
  const $ = id => document.getElementById(id);
  const descriptions = options.descriptions || {
    targeted:"Plans through four answers to separate the most probable programs. Breaks ties by favoring solutions recoverable by simulated Entropy.",
    entropy:"Greedy weighted Gini disagreement over the same program candidates and weights.",
    previous:"V5 Targeted. Maximizes the expected mass of the most probable program after two answers.",
    peak:"Greedily splits the most probable programs at each question.",
    random:"Buys questions in uniformly shuffled order, using the same predictor."
  };

  function tabs(library,{add,pp,title,tone}) {
    const container = $("panels");
    for (const [key,panel] of Object.entries(library)) {
      const btn = add(container,"button");
      btn.value = key;
      const heading = add(btn,"span");
      add(heading,"strong",title(key));
      add(heading,"small",panel.common + " shared labels");
      for (const b of [1,2]) {
        const row = add(btn,"span"), gain = panel.contrast[b][fixed].gain;
        add(row,"small",b === 1 ? "1 replay" : "2 replays");
        add(row,"code",pp(gain),tone(gain));
      }
    }
  }

  function trials(card,r,add) {
    const row = add(card,"div","","trials");
    add(row,"span","Seed–pair trials solved by one method only");
    for (const [label,key,cls] of [["Targeted","only_targeted","pos"],[fixed[0].toUpperCase()+fixed.slice(1),"only_baseline","neg"]]) {
      add(row,"strong",label + " " + r[key].toLocaleString("en-US"),cls);
    }
  }

  function summary(data,{reset,add,pp,tone,title}) {
    const role = options.role || {calibration:"Primary comparison",shuffled:"Binding check",cold:"Stress test",
      standard:"Historical comparison",lean:"Historical comparison"};
    $("panelNote").replaceChildren();
    add($("panelNote"),"strong",role[data.panel] + " · ");
    $("panelNote").append(data.description);
    options.onPanel?.(data,{reset,add,pp,tone,title});
    const grid = $("familyGrid");
    grid.replaceChildren();
    const gain = (b,c) => data.contrast[b][fixed].by_cell[c];
    const scale = Math.max(...families.flatMap(c => [1,2].map(b => Math.abs(gain(b,c)))),.01);
    for (const family of families) {
      const btn = add(grid,"button");
      btn.value = family;
      add(btn,"strong",title(family));
      for (const b of [1,2]) {
        const d = gain(b,family);
        const row = add(btn,"span","","familyRow");
        add(row,"small",b === 1 ? "1 replay" : "2 replays");
        add(row,"code",pp(d),tone(d));
        const track = add(btn,"span","","track");
        add(track,"i","",tone(d)).style.width = (50*Math.abs(d)/scale)+"%";
      }
      btn.onclick = () => {
        reset(1,"all",fixed,family);
        $("task").focus({preventScroll:true});
        $("task").scrollIntoView({block:"center"});
      };
    }
  }

  function trajectory(data,seed,budget,peer,{add,title}) {
    const paths = data.remaining?.[seed];
    $("trajectory").hidden = !paths;
    if (!paths) return;
    const rows = $("counts");
    rows.replaceChildren();
    const limit = Math.min(4,2*budget);
    const head = add(rows,"div");
    add(head,"span","Method");
    add(head,"span","Start");
    for (let i=1; i<=limit; i++) add(head,"span","Q"+i);
    for (const a of ["targeted",peer]) {
      const row = add(rows,"div","",a === "targeted" ? "pos" : "neg");
      add(row,"strong",title(a));
      paths[a].slice(0,limit+1).forEach((n,i) => {
        const cell = add(row,"code",n);
        cell.className = i && n < paths[a][i-1] ? "reduced" : "";
      });
    }
    $("countNote").textContent = "Each column follows one answer. " +
      (budget > 2 ? "The full question log continues through replay " + budget + ". " : "") +
      "A controller can be exact even when several programs remain.";
  }
  $("seeQuestions").onclick = () => {
    $("ledger").open = true;
    $("ledgerHeading").focus({preventScroll:true});
    $("ledger").scrollIntoView({block:"center"});
  };

  showPinpoint(panels,{version:6,fixed,families,shared,vocabulary,descriptions,tabs,summary,trials,trajectory,
    questionNote:(panel,seed) => {
      const bindings = panels[panel].bindings?.[seed];
      if (!bindings) return "";
      const map = ["ARM","CANCEL","SWAP","IDLE"].map((k,i) => k + " → " + bindings[[4,5,6,8][i]]);
      return " Only the bracketed command uses the device binding. Other events use fixed calibration inputs. " +
        "Recorded binding for this seed · " + map.join(" · ") + ".";
    },
    ...options,
    rule:options.rule || "A result robust to binding changes requires consistency in both Calibration and Shuffled. " +
      (panels.calibration.decision.consistent && panels.shuffled.decision.consistent
        ? "Both passed." : "That requirement was missed.") +
      " All panels reuse the same test pairs and training seeds."});
}
