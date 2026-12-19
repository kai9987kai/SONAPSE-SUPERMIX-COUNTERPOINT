"use strict";

function explore({rows,actual,panel,receipt,seed}) {
  const $ = id => document.getElementById(id);
  const methods = ["targeted","entropy"];
  const names = {targeted:"Targeted",entropy:"Entropy"};
  const commands = ["ARM","CANCEL","SWAP","IDLE"];
  const byID = new Map(rows.map(r => [r.id,r]));
  const number = id => "#" + String(id).padStart(2,"0");
  function add(parent,tag,text="",cls="") {
    const node = document.createElement(tag);
    node.textContent = text;
    node.className = cls;
    parent.append(node);
    return node;
  }

  // The same first answers must induce the same next question. Matching
  // transcripts partition only the 24 leading programs, not the full prior.
  const buckets = new Map();
  const prefix = (r,method,i) => method + JSON.stringify(r[method].questions.slice(0,i));
  if (panel !== "cold" || !/^[a-f0-9]{64}$/.test(receipt) || !byID.has(actual) ||
      rows.length !== 24 || new Set(rows.map(r => r.bindings.join())).size !== 24)
    throw Error("Incomplete simulation.");
  rows.forEach((row,i) => {
    if (row.id !== i+1 || [...row.bindings].sort().join() !== [...commands].sort().join())
      throw Error("Invalid assignment.");
    for (const method of methods) {
      const {questions,remaining,inferred} = row[method];
      if (questions.length !== 4 || remaining.length !== 5 || remaining[0] !== 840 ||
          inferred.length !== 2 || remaining.some((n,j) => !Number.isInteger(n) || n<1 || (j && n>remaining[j-1])))
        throw Error("Invalid path.");
      questions.forEach(([word,answer],j) => {
        if (!/\[[A-Z0-9_]+\]/.test(word) || !["LEFT","RIGHT","UNKNOWN"].includes(answer))
          throw Error("Invalid question.");
        const key = prefix(row,method,j+1);
        if (!buckets.has(key)) buckets.set(key,[]);
        buckets.get(key).push(row.id);
      });
    }
  });
  const candidates = (r,m,i) => buckets.get(prefix(r,m,i));
  for (const row of rows) for (const m of methods) for (const b of [1,2]) {
    if (row[m].inferred[b-1] !== candidates(row,m,2*b)[0])
      throw Error("Prediction differs from the first compatible leading assignment.");
  }

  let selected = actual, budget = 2;
  const predicted = (r,m) => r[m].inferred[budget-1];
  const correct = (r,m) => predicted(r,m) === r.id;
  const different = r => correct(r,"targeted") !== correct(r,"entropy");
  const cards = new Map();
  $("receipt").textContent = receipt;
  $("context").textContent = "Simulation · Cold panel · Seed " + seed;
  for (const r of rows) {
    const tile = add($("assignments"),"button");
    tile.value = r.id;
    add(tile,"span",number(r.id) + (r.id === actual ? " ★" : ""));
    const marks = add(tile,"span","","marks");
    for (const m of methods) add(marks,"b","",m);
    cards.set(r.id,tile);
    tile.onclick = () => select(r.id);
  }
  function refresh() {
    for (const button of document.querySelectorAll(".switch button"))
      button.setAttribute("aria-pressed",Number(button.value) === budget);
    $("scores").replaceChildren();
    for (const m of methods) {
      const n = rows.filter(r => correct(r,m)).length;
      const box = add($("scores"),"div","",m);
      const row = add(box,"div","","line");
      add(row,"strong",names[m]);
      const score = add(row,"span");
      add(score,"b",n);
      add(score,"small"," / 24 recovered");
      const bar = add(box,"div","","bar");
      add(bar,"i").style.width = 100*n/rows.length + "%";
    }
    for (const r of rows) {
      const tile = cards.get(r.id);
      const summary = ["Assignment " + r.id + (r.id === actual ? ", recorded device" : "")];
      for (const m of methods) {
        const mark = tile.querySelector("."+m), hit = correct(r,m);
        mark.textContent = hit ? "✓" : "×";
        mark.classList.toggle("miss",!hit);
        summary.push(names[m] + (hit ? " recovered" : " missed"));
      }
      tile.title = summary.join(" · ");
      tile.setAttribute("aria-label",tile.title);
    }
    $("next").disabled = !rows.some(different);
    select(selected);
  }

  function select(id) {
    selected = id;
    const r = byID.get(id);
    for (const [key,tile] of cards) tile.setAttribute("aria-pressed",key===id);
    $("selection").textContent = "Assignment " + number(id) + (id===actual ? " · Recorded device" : "");
    $("actual").disabled = id===actual;
    $("status").textContent = methods.map(m => names[m] + " " + (correct(r,m) ? "recovered" : "missed") +
      " the assignment after " + budget + (budget===1 ? " replay." : " replays.")).join(" ");

    const table = $("bindings");
    table.replaceChildren();
    add(table,"strong","Command");
    add(table,"strong","Device");
    for (const m of methods) {
      const k = predicted(r,m);
      const btn = add(table,"button",names[m] + " " + number(k),m);
      btn.title = "Try assignment " + k;
      btn.onclick = () => { select(k); $("selection").focus({preventScroll:true}); };
    }
    commands.forEach((command,i) => {
      add(table,"code",command);
      add(table,"code",r.bindings[i]);
      for (const m of methods) {
        const effect = byID.get(predicted(r,m)).bindings[i];
        add(table,"code",effect,effect===r.bindings[i] ? "right" : "wrong");
      }
    });
    $("paths").replaceChildren();
    for (const m of methods) {
      const card = add($("paths"),"section","","console " + m);
      const title = add(card,"div","","line");
      add(title,"h3",names[m]);
      add(title,"strong",correct(r,m) ? "✓ Recovered" : "× Missed");
      for (let i=1;i<=2*budget;i++) {
        const [word,answer] = r[m].questions[i-1], ids = candidates(r,m,i);
        const item = add(card,"div","","step");
        const top = add(item,"div","","line");
        add(top,"strong","Q" + i + " · Replay " + Math.ceil(i/2));
        add(top,"b",answer);
        const text = add(item,"code");
        const parts = word.split(/(\[[A-Z0-9_]+\])/);
        text.append(parts[0]);
        add(text,"mark",parts[1]);
        text.append(parts[2]);
        const counts = add(item,"div","","counts");
        add(counts,"span",ids.length + " of 24 leading");
        add(counts,"span",r[m].remaining[i] + " of 840 total");
        if (i%2===0) {
          const summary = add(item,"p","Prediction " + number(r[m].inferred[i/2-1]));
          summary.append(" · " + (ids.length===1 ? "Only leading match" : "First of " + ids.length + " tied leaders"));
        }
      }
    }
  }
  $("selection").tabIndex = -1;
  $("actual").onclick = () => select(actual);
  $("next").onclick = () => select([...rows.slice(selected),...rows.slice(0,selected)].find(different).id);
  for (const btn of document.querySelectorAll(".switch button"))
    btn.onclick = () => { budget = Number(btn.value); refresh(); };
  refresh();
  $("issue").hidden = true;
  $("simulation").hidden = false;
}

try { explore(globalThis.CP_DECISIONS); }
catch (error) {
  document.getElementById("issue").textContent = "The local simulation could not load. Check decision-data.js against this release.";
  console.error(error);
}
