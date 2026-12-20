"use strict";

const editions = {3: "frontier", 4: "focus", 5: "pinpoint", 6: "horizon", 7: "prism", 8: "apex", 9: "delta", 10: "balance", 11: "sentinel"};
function startLab(data, preset) {
  const E = LiveEngine;
  const $ = id => document.getElementById(id);
  const isV11 = data.version === 11;
  const limit = isV11 ? 279 : 256;
  const scenarios = isV11 ? {...E.scenarios, inspections:"Checked writes · practice"} : E.scenarios;
  const formatName = arm => arm[0].toUpperCase() + arm.slice(1).replaceAll("_", " ");
  const name = arm => data.paired && arm==="targeted" ? formatName(data.buyer) :
    isV11 && arm==="targeted" ? (data.workload==="standard" ? "Standard" : "Targeted") :
    isV11 && arm==="inspected" && data.workload==="standard" ? "Targeted" : formatName(arm);
  const title = kind => ({custom: "Custom test", imported: "Imported test", linked: "Linked case",
                         example: "Shortest example"})[kind] || scenarios[kind];
  const make = (parent, tag, text = "", cls = "") => {
    const node = document.createElement(tag);
    if (text !== "") node.textContent = text;
    node.className = cls;
    parent.append(node);
    return node;
  };
  const options = (id, pairs) => pairs.forEach(([value, label]) => $(id).add(new Option(label, value)));
  const arms = cfg => ["targeted", cfg.peer];
  const codes = data.events, actions = data.actions;
  const available = Object.keys(data.models[data.seeds[0]][data.primary])
    .filter(m => !["targeted", "reference"].includes(m));
  if (isV11) {
    const seed = document.createElement("input");
    Object.assign(seed, {name:"seed", id:"seed", type:"number", min:data.seeds[0],
                         max:data.seeds.at(-1), required:true, step:1});
    $("seed").replaceWith(seed);
    $("tickLimit").textContent = limit;
    $("firstArm").textContent = $("logTarget").textContent = name("targeted");
  } else options("seed", data.seeds.map(k => [k, k]));
  options("budget", data.budgets.map(k => [k, k]));
  options("scenario", Object.entries(scenarios));
  if (isV11 && (data.workload==="inspected" || (data.paired && ["targeted","mean"].includes(data.buyer))))
    $("scenario").value = "inspections";
  options("peer", available.map(m => [m, name(m)]));
  $("peer").value = "predictive";
  $("budget").value = data.primary;
  if (preset) {
    const [seed,budget,peer] = preset;
    const edition = data.paired ? "V11 · Matched jobs" : "V" + data.version;
    if (preset.length !== 3 || !data.seeds.map(String).includes(seed) ||
        !data.budgets.map(String).includes(budget) || !available.includes(peer)) {
      throw Error("Invalid " + edition + " model selection. Reopen a seed from " + edition + " results.");
    }
    $("seed").value = seed;
    $("budget").value = budget;
    $("peer").value = peer;
    $("edition").textContent = "Live lab · " + edition;
    $("version").textContent = edition;
    if (data.version === 3) {
      $("swapEdition").href = "live.html?v=2";
      $("swapEdition").textContent = "Switch to V2";
    }
    $("report").href = editions[data.version] + ".html" + (data.version >= 5 ? "#" + data.panel : "");
    document.title = "Counterpoint · " + edition + " Live lab";
  }
  $("dictionary").textContent = codes.map((label, i) => i + " " + label).join("  ·  ");

  let config, live, view, timer = null, completed = 0;
  const history = [], failures = [];
  const settings = () => ({seed: isV11 ? String($("seed").valueAsNumber) : $("seed").value, budget: $("budget").value,
    scenario: $("scenario").value, stream: Number($("stream").value), peer: $("peer").value});

  function create(pair, cfg) {
    const source = data.models[cfg.seed][cfg.budget];
    const tables = {reference: data.reference, targeted: source.targeted, [cfg.peer]: source[cfg.peer]};
    const programs = Object.fromEntries(Object.entries(tables).map(([key, bytes]) => [key, E.machine(bytes)]));
    return {cfg, tables, run: E.runner(pair, programs, data.version), tick: -1, counted: false};
  }
  function next() {
    live = view = create(E.generate(config.stream, completed + 1, config.scenario), config);
    mount();
  }
  function reset(cfg, autoplay) {
    pause();
    config = cfg;
    completed = history.length = failures.length = 0;
    feedback("");
    next();
    step();
    updateStats();
    draw();
    if (autoplay && !(view.tick === firstError() && $("stop").checked)) play();
  }
  function firstError() {
    return Math.min(...Object.values(view.run.first));
  }
  function step() {
    if (view.tick + 1 >= view.run.length) {
      if (view === live) next();
      else view.tick = -1;
    }
    view.run.visit(++view.tick);
    if (view === live && !live.counted && live.tick + 1 === live.run.length) {
      live.counted = true;
      completed++;
      const result = {pair: live.run.pair, scores: E.summary(live.run, arms(config))};
      history.push(result);
      if (history.length > E.WINDOW) history.shift();
      if (Number.isFinite(firstError())) {
        failures.unshift({...result, tick: firstError()});
        if (failures.length > 8) failures.pop();
      }
      updateStats();
    }
  }
  function pause() {
    clearInterval(timer);
    timer = null;
  }
  function play() {
    pause();
    const rate = Number($("speed").value);
    const batch = Math.ceil(rate / 25);
    timer = setInterval(() => {
      for (let i = 0; i < batch; i++) {
        step();
        if (($("stop").checked && firstError() === view.tick) ||
            (view !== live && view.tick === view.run.length - 1)) {
          pause();
          break;
        }
      }
      draw();
    }, 1000 * batch / rate);
    draw();
  }

  function updateStats() {
    const n = history.length;
    $("sample").textContent = completed.toLocaleString() + " complete · Last " + n + " scored";
    $("csv").disabled = n === 0;
    $("active").textContent = "Active stream · " + scenarios[config.scenario] + " · Stream " +
      config.stream + " · Model seed " + config.seed + " · Budget " + config.budget +
      ". Apply starts fresh. Restart repeats the active stream.";
    arms(config).forEach((method, i) => {
      const card = $(i ? "right" : "left");
      card.replaceChildren();
      const label = make(card, "div", "", "scoreTop");
      make(label, "span", name(method));
      make(label, "small", live.tables[method].length + " B");
      const stats = make(card, "div", "", "stats");
      for (const [key, heading] of [["both", "Both correct"], ["trace", "Clean trace"]]) {
        const hits = history.filter(item => item.scores[method][key]).length;
        const cell = make(stats, "div");
        const line = make(cell, "div", "", "label");
        make(line, "span", heading);
        make(line, "code", hits + " / " + n);
        make(cell, "strong", n ? (100 * hits / n).toFixed(1) + "%" : "—");
        make(make(cell, "div", "", "meter"), "i").style.width = (100 * hits / (n || 1)) + "%";
      }
    });
    // Difference of paired success rates on precisely the same rolling window.
    const only = [0,0], last = [null,null];
    let both = 0;
    for (const item of history) {
      const a = item.scores.targeted.trace, b = item.scores[config.peer].trace;
      if (a && b) both++;
      if (a !== b) {
        const i = a ? 0 : 1;
        only[i]++;
        last[i] = item;
      }
    }
    const delta = n && (only[0] - only[1]) * 100 / n;
    $("lead").textContent = "Clean trace gap · " + (n ? (delta > 0 ? "+" : "") + delta.toFixed(1) + " pp" : "—");
    $("draws").textContent = both + " both pass · " + (n-both-only[0]-only[1]) + " both miss";
    arms(config).forEach((method,i) => {
      const button = $(i ? "lost" : "won"), item = last[i];
      button.textContent = name(method) + " only · " + only[i] + (item ? " ↗" : "");
      button.disabled = !item;
      button.title = item ? "Inspect latest such pair at the first error" : "No such pair in this window";
      button.onclick = item ? () => inspect(item.pair, config, item.scores[arms(config)[1-i]].first) : null;
    });
    const list = $("failures");
    list.replaceChildren();
    $("count").textContent = failures.length ? "Latest " + failures.length : "";
    if (!failures.length) make(list, "p", "Completed pairs with any wrong action will appear here.", "hint");
    for (const item of failures) {
      const button = make(list, "button");
      make(button, "strong", "#" + item.pair.number + " · " + title(item.pair.kind));
      const who = arms(config).filter(m => item.scores[m].first === item.tick).map(name);
      make(button, "small", "Tick " + (item.tick + 1) + " · " + who.join(" + "));
      button.onclick = () => inspect(item.pair, config, item.tick);
    }
  }

  let lastTables = "";
  function examples() {
    const {cfg,tables} = view;
    const key = [cfg.seed,cfg.budget,cfg.peer].join("/");
    if (lastTables === key) return;
    const labels = arms(cfg).map(name);
    const words = E.distinguish(tables.reference, tables.targeted, tables[cfg.peer]);
    const lead = words[0] ? 0 : 1;
    $("language").textContent = "Seed " + cfg.seed + " · " + cfg.budget + " replays · " +
      (words.every(Boolean) ? "Each method solves a history the other misses." :
       words.some(Boolean) ? labels[lead] + " solves every history " + labels[1-lead] + " solves, plus others." :
       "The two methods solve exactly the same set of histories.");
    $("examples").replaceChildren();
    words.forEach((word,i) => {
      const label = labels[i] + " alone passes";
      if (!word) {
        make($("examples"),"p",label + " · No such history.","hint");
        return;
      }
      const button = make($("examples"),"button",label+" →","button");
      button.id = i ? "advantagePeer" : "advantageTarget";
      make(button,"code",word.map(x=>codes[x]).join(" → "));
      button.onclick = () => {
        const control = word.map((x,j) => j === word.length-1 ? x : 12);
        inspect({words:[word,control], number:0, kind:"example"},view.cfg,word.length-1);
      };
    });
    lastTables = key;
  }
  $("compare").ontoggle = () => {
    if ($("compare").open) { pause(); draw(); examples(); }
  };

  function mount() {
    const {run, cfg} = view;
    if (data.paired) {
      const links=data.links(cfg);
      $("version").textContent="Matched jobs · "+name(data.panel)+" · "+name("targeted");
      $("swapEdition").textContent="Switch to "+name(links.panel);
      $("swapEdition").href=links.swap;
      $("report").href=links.report;
    } else if (data.version >= 5) {
      const panels = data.version >= 6 ? globalThis["CP_MODELS_V" + data.version].panels : globalThis.CP_MODELS_V5;
      const keys = Object.keys(panels);
      const panel = keys[(keys.indexOf(data.panel)+1)%keys.length];
      const peer = isV11 || panels[panel].arms.includes(cfg.peer) ? cfg.peer : panels[panel].arms[1];
      $("version").textContent = "V" + data.version + " · " + name(data.panel);
      $("swapEdition").textContent = "Switch to " + name(panel) +
        (peer !== cfg.peer ? " with " + name(peer) : "");
      const query = isV11 ? "?"+new URLSearchParams({workload:data.workload,suite:data.suite}) : "";
      $("swapEdition").href = "live.html"+query+"#v" + data.version + "=" + [cfg.seed,cfg.budget,peer,panel].join(",");
      if (isV11) {
        $("version").textContent += " · " + name(data.workload);
        const params = new URLSearchParams({suite:data.suite, panel:data.panel, workload:data.workload,
          seed:cfg.seed,budget:cfg.budget,peer:cfg.peer==="inspected" ? "targeted" : cfg.peer});
        $("report").href = "sentinel.html?"+params;
      }
    }
    const ribbon = $("ribbon");
    ribbon.replaceChildren();
    $("other").textContent = $("logPeer").textContent = name(cfg.peer);
    $("kind").textContent = title(run.pair.kind);
    $("case").textContent = (view === live ? "Pair " : "Inspect ") + (run.pair.number || "") +
      " · S" + cfg.seed + " · B" + cfg.budget;
    $("return").hidden = view === live;
    if ($("compare").open) examples();
    $("adopt").hidden = ["peer", "seed", "budget"].every(k => cfg[k] === config[k]);
    for (let i = 0; i < run.length; i++) {
      const button = make(ribbon, "button");
      const labels = run.pair.words.map(w => codes[w[i]]).join(" / ");
      button.title = "Tick " + (i + 1) + " · " + labels;
      button.setAttribute("aria-label", button.title);
      for (const word of run.pair.words) {
        const x = word[i];
        make(button, "i", "", x < 4 ? "light" : x === 8 ? "" : x < 9 || x === 12 ? "amber" : "blue");
      }
      button.onclick = () => {
        pause();
        if (i < view.tick) view.tick = i;
        while (view.tick < i) step();
        draw();
      };
    }
    ribbon.scrollLeft = 0;
  }

  function renderLog() {
    if (!$("inspect").open) return;
    const table = $("ticks");
    table.replaceChildren();
    const {run, tick, cfg} = view;
    for (let i = tick; i >= 0; --i) {
      run.pair.words.forEach((w, side) => {
        const tr = make(table, "tr", "", i === tick ? "highlight" : "");
        make(tr, "td", String(i + 1));
        make(tr, "td", "AB"[side]);
        make(tr, "td", codes[w[i]]);
        for (const key of [...arms(cfg), "reference"]) {
          const t = run.frames[i][key][side];
          make(tr, "td", "S" + t.after + " · " + actions[t.output], t.wrong ? "bad" : "");
        }
      });
    }
  }

  function draw() {
    $("diagnostic").hidden = true;
    $("append").onclick = null;
    const {cfg, run, tick} = view;
    const frame = run.frames[tick], isLive = view === live;
    $("status").textContent = timer ? (isLive ? "Live" : "Replay") : isLive ? "Paused" : "Inspect";
    $("badge").classList.toggle("live", !!timer);
    $("play").textContent = timer ? "Pause" : isLive ? "Run" : tick + 1 === run.length ? "Replay" : "Play";
    $("cursor").textContent = (tick + 1) + " / " + run.length;
    $("finish").disabled = tick === run.length - 1;
    const methods = arms(cfg);
    const ribbon = $("ribbon");
    Array.from(ribbon.children).forEach((btn, i) => {
      btn.className = i === tick ? "now" : i > tick ? "future" : "";
      for (let side = 0; side < 2; side++) {
        btn.children[side].classList.toggle("bad", i <= tick && methods.some(k => run.frames[i][k][side].wrong));
      }
    });
    const chosen = ribbon.children[tick], edge = chosen.getBoundingClientRect();
    const area = ribbon.getBoundingClientRect();
    if (edge.right > area.right - 1 || edge.left < area.left + 1) {
      ribbon.scrollLeft += edge.left - area.left - area.width / 2;
    }
    run.pair.words.forEach((w, side) => {
      const suffix = "ab"[side], label = $(suffix);
      label.replaceChildren();
      make(label, "small", "History " + suffix.toUpperCase());
      make(label, "strong", codes[w[tick]]);
      [...methods, "reference"].forEach((key, idx) => {
        const cell = $("tpr"[idx] + suffix), step = frame[key][side];
        cell.replaceChildren();
        cell.classList.toggle("bad", step.wrong);
        make(cell, "strong", actions[step.output]);
        make(cell, "small", "S" + step.before + " → S" + step.after);
      });
    });
    const first = firstError();
    const failed = methods.filter(k => run.first[k] === first);
    $("notice").classList.toggle("bad", first <= tick);
    $("notice").textContent = first <= tick ?
      "First error at tick " + (first + 1) + " · " + failed.map(name).join(" and ") +
          (tick + 1 === run.length ? " · Final answers · " + methods.map(k =>
            name(k) + (frame[k].some(x => x.wrong) ? " missed" : " passed")).join(", ") : "") :
      tick + 1 === run.length ? "Both controllers answered both histories correctly at every step." :
      "All actions match the reference so far.";
    renderLog();
  }

  function inspect(pair, cfg, tick) {
    const check = create(pair, cfg);
    check.run.visit(tick);
    check.tick = tick;
    pause();
    view = check;
    mount();
    draw();
    $("lab").scrollIntoView({block: "start"});
  }
  function feedback(message, bad = false) {
    $("feedback").textContent = message;
    $("feedback").classList.toggle("bad", bad);
  }
  function download(file, value, mime) {
    const url = URL.createObjectURL(new Blob([value], {type: mime}));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "counterpoint-" + file;
    anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    feedback("Prepared " + anchor.download);
  }
  function csv(file, rows) {
    // All values are numbers, booleans or controlled vocabulary.
    if (data.version >= 5) rows.forEach((r,i) => r.push(i ? data.panel : "panel"));
    if (isV11) rows.forEach((r,i) => r.push(i ? data.workload : "workload"));
    download(file + ".csv", rows.map(row => row.join(",")).join("\r\n") + "\r\n", "text/csv");
  }

  $("probe").onclick = () => {
    pause(); draw();
    feedback("");
    const {run, tick, cfg} = view;
    const frame = run.frames[tick];
    const test = E.probe(data.reference, ...frame.reference.map(t => t.after));
    $("diagnostic").hidden = false;
    $("append").hidden = true;
    const at = "After tick " + (tick + 1) + " · ";
    if (!test) {
      $("explanation").textContent = at + "Both histories have the same future in the reference. " +
        "Select a tick where the memories differ and try again.";
      return;
    }
    const merged = arms(cfg).filter(k => frame[k][0].after === frame[k][1].after).map(name);
    const over = tick + 1 + test.suffix.length > limit;
    $("explanation").textContent = at + "A shortest distinguishing suffix is " +
      test.suffix.map(x => codes[x]).join(" → ") + ". The reference expects " +
      test.outputs.map(x => actions[x]).join(" and ") + " respectively." +
      (merged.length ? " " + merged.join(" and ") + " merged the histories and must miss at least one answer." :
        " Both controllers still have distinct states.") +
      (over ? " Extending this pair would exceed "+limit+" ticks." : "");
    if (over) return;
    $("append").hidden = false;
    $("append").onclick = () => {
      const words = run.pair.words.map(w => w.slice(0, tick + 1).concat(test.suffix));
      inspect({words, number: 0, kind: "custom"}, cfg, tick);
    };
  };
  $("save").onclick = () => {
    pause(); draw();
    const {run, tables, cfg, tick} = view;
    const payload = {format: "counterpoint.live.v2", seed: cfg.seed, budget: cfg.budget, peer: cfg.peer,
      stream: cfg.stream, number: run.pair.number, words: run.pair.words, tick, tables};
    if (data.version >= 3) Object.assign(payload,{format:"counterpoint.live.v" + data.version,receipt:data.receipt});
    if (data.version >= 5) payload.panel = data.panel;
    if (isV11) payload.workload = data.workload;
    download("pair-" + run.pair.number + ".json", JSON.stringify(payload), "application/json");
  };
  $("load").onclick = () => { pause(); draw(); $("file").click(); };
  $("file").onchange = async event => {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file) return;
    try {
      if (file.size > 262144) throw Error("Use a replay smaller than 256 KiB.");
      const cfg = E.readReplay(await file.text(), data);
      inspect({words: cfg.words, number: cfg.number, kind: "imported"}, cfg, cfg.tick);
      feedback("Pair loaded. Recomputed using the matching local tables.");
    } catch (e) { feedback(e.message, true); }
  };
  $("csv").onclick = () => {
    const rows = [["stream_seed","training_seed","budget","scenario","kind","pair","method","ticks",
                   "both_correct","clean_trace","first_error_tick"]];
    for (const {pair, scores} of history) {
      for (const method of arms(config)) {
        const s = scores[method];
        rows.push([config.stream, config.seed, config.budget, config.scenario, pair.kind, pair.number, method,
                   pair.words[0].length, +s.both, +s.trace, s.first < 0 ? "" : s.first + 1]);
      }
    }
    csv("stream-" + config.stream, rows);
  };
  $("trace").onclick = () => {
    pause(); draw();
    const {run, cfg, tick} = view;
    const rows = [["stream_seed","training_seed","budget","pair","tick","history","input","method",
                   "state_before","state_after","action","expected","wrong"]];
    for (let i = 0; i <= tick; i++) {
      run.pair.words.forEach((word, side) => {
        for (const key of [...arms(cfg), "reference"]) {
          const x = run.frames[i][key][side];
          rows.push([cfg.stream, cfg.seed, cfg.budget, run.pair.number, i + 1, "AB"[side], codes[word[i]], key,
                     x.before, x.after, actions[x.output], actions[run.frames[i].reference[side].output], +x.wrong]);
        }
      });
    }
    csv("ticks-" + run.pair.number, rows);
  };
  $("copy").onclick = () => {
    pause(); draw();
    view.run.pair.words.forEach((w, i) => { $("word" + "AB"[i]).value = w.map(x => codes[x]).join(" "); });
  };
  $("custom").onclick = () => {
    try {
      const words = ["wordA", "wordB"].map(id => E.parse($(id).value, codes));
      inspect({words: E.validate(words, data.version), number: 0, kind: "custom"}, view.cfg, 0);
      $("invalid").textContent = "";
    } catch (e) { $("invalid").textContent = e.message; }
  };
  $("inspect").ontoggle = renderLog;
  $("return").onclick = () => { pause(); view = live; mount(); draw(); };
  $("speed").onchange = () => { if (timer) play(); };
  $("play").onclick = () => { if (timer) { pause(); draw(); } else play(); };
  $("step").onclick = () => { pause(); step(); draw(); };
  $("finish").onclick = () => {
    pause();
    while (view.tick + 1 < view.run.length) {
      step();
      if ($("stop").checked && firstError() === view.tick) break;
    }
    draw();
  };
  $("restart").onclick = () => reset(config, false);
  $("adopt").onclick = () => {
    for (const key of ["peer","seed","budget"]) $(key).value = view.cfg[key];
    $("settings").requestSubmit();
  };
  $("settings").onsubmit = e => {
    e.preventDefault();
    reset(settings(), true);
    $("lab").scrollIntoView({block: "start"});
  };
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && timer && (!$("background").checked || view !== live)) { pause(); draw(); }
  });
  $("lab").hidden = false;
  const linked = () => {
    if (!location.hash.startsWith("#case=")) return;
    pause();
    try {
      const cfg = E.linkedCase(location.hash, data);
      inspect({words: cfg.words, number: cfg.number, kind: "linked"}, cfg, cfg.tick);
      feedback("Linked inputs replayed locally. The stream scores are unchanged.");
    } catch (error) {
      draw();
      feedback(error.message, true);
      $("feedback").scrollIntoView({block: "center"});
    }
  };
  const example = preset && new URLSearchParams(location.search).get("example");
  const archive = data.version >= 4 && new URLSearchParams(location.search).get("archive");
  reset(settings(), (!location.hash || preset) && !example && !archive && !matchMedia("(prefers-reduced-motion: reduce)").matches && !document.hidden);
  if (archive) {
    const saved = data.archived?.[archive];
    if (!saved || [saved.seed,saved.budget,saved.peer].join(",") !== preset.join(",")) {
      feedback("The archive link does not match these models. Open the case again from V" + data.version + " results.", true);
    } else {
      const cfg = E.readReplay(JSON.stringify(saved), data);
      if (data.version === 10) {
        const query = new URLSearchParams({seed:cfg.seed,budget:cfg.budget,peer:cfg.peer});
        if (/^(curtain|hinge|fuse|phantom)-/.test(archive)) query.set("suite","replication");
        $("report").href = "balance.html?"+query+"#"+data.panel;
      }
      inspect({words:cfg.words,number:cfg.number,kind:"linked"},cfg,cfg.tick);
      feedback((data.paired ? "Matched job · "+data.description+" ·" : "Archived V" + data.version + " " + archive) +
        " pair " + cfg.number + ". Stream scores are unchanged.");
    }
  } else if (example === "peer" || example === "target") {
    $("compare").open = true;
    examples();
    const button = $(example === "peer" ? "advantagePeer" : "advantageTarget");
    if (button) button.click();
    else $("compare").scrollIntoView({block:"center"});
  }
  window.addEventListener("hashchange", () => {
    if (preset || /^#v(?:[3-9]|10|11)=/.test(location.hash)) location.reload();
    else linked();
  });
  linked();
}

function labFailure(error) {
  document.getElementById("failure").hidden = false;
  document.getElementById("failure").textContent = "Could not start the lab. " + error.message;
}

// Load only the requested edition's controller library.
const editionHash = /^#v([3-9]|10|11)=/.exec(location.hash);
if (new URLSearchParams(location.search).get("study")==="paired") {
  // The two large matched archives are needed only for this URL.
  const loadPart=src=>new Promise((resolve,reject)=>{
    const script=document.createElement("script");
    script.src=src;
    script.onload=resolve;
    script.onerror=()=>reject(Error("Missing "+src));
    document.head.append(script);
  });
  Promise.all(["paired-data.js","paired-examples.js","paired-replay.js"].map(loadPart)).then(()=>{
    if (editionHash?.[1]!=="11") throw Error("Open a seed from Matched jobs.");
    const preset=location.hash.slice(editionHash[0].length).split(",");
    const panel=preset.pop();
    const registry=MatchedLive.registry(globalThis.PairedStudy,globalThis.PairedExamples,LiveEngine,pairedPlayback);
    const data=registry.activate(panel,preset,new URLSearchParams(location.search));
    startLab(data,preset);
  }).catch(labFailure);
} else if (editionHash) {
  const version = Number(editionHash[1]);
  const script = document.createElement("script");
  const filename = editions[version] + "-models.js";
  script.src = filename;
  script.onerror = () => labFailure(Error("Missing " + filename));
  script.onload = () => {
    try {
      const library = globalThis["CP_MODELS_V" + version];
      const preset = location.hash.slice(editionHash[0].length).split(",");
      const panel = version >= 5 ? preset.pop() : null;
      const panels = version >= 6 ? library.panels : library;
      if (version >= 5 && (!panel || !Object.hasOwn(panels,panel))) throw Error("Invalid V" + version + " panel.");
      if (version === 11) {
        const data = globalThis.SentinelRegistry(library).activate(panel,preset,new URLSearchParams(location.search));
        startLab(data,preset);
        return;
      }
      const data = panel ? panels[panel] : library;
      if (panel && data?.panel !== panel) throw Error("Mismatched V" + version + " panel.");
      if (data?.version !== version || !data.receipt) throw Error("Mismatched controller library.");
      const bytes = (version >= 6 ? library.tables : data.tables).map(x => Array.from(atob(x), c => c.charCodeAt(0)));
      data.reference = bytes[data.reference];
      for (const seed of data.seeds) for (const b of data.budgets) {
        const row = data.models[seed][b];
        for (const arm of data.arms) row[arm] = bytes[row[arm]];
      }
      if (version >= 6) {
        // Archived links reuse these exact tables. Imported files must
        // still supply and match every controller byte in readReplay().
        for (const saved of Object.values(data.archived)) {
          const row = data.models[saved.seed][saved.budget];
          saved.tables = {reference:data.reference,targeted:row.targeted,[saved.peer]:row[saved.peer]};
        }
      }
      startLab(data,preset);
    } catch (error) { labFailure(error); }
  };
  document.head.append(script);
} else {
  try { startLab(globalThis.CP_LIVE); } catch (error) { labFailure(error); }
}
