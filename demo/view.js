"use strict";

const el = id => document.getElementById(id);

function mount(model) {
  const engine = openCounterpoint(model);
  const total = engine.words[0].length;
  const tracks = [...document.querySelectorAll(".track")];
  const toggle = el("merge");
  toggle.checked = false;
  toggle.disabled = !engine.canMerge;
  el("mergeHint").textContent = engine.canMerge
    ? "Redirect S" + engine.drop + " → S" + engine.keep : "No separate cue states";
  el("metadata").textContent = "CPT1 · " + engine.count + " states · " + model.bytes.length + " bytes";
  el("file").textContent = model.file;
  el("digest").textContent = "SHA-256  " + model.sha256;
  const hex = n => n.toString(16).padStart(2, "0");
  const lines = [];
  for (let i = 0; i < model.bytes.length; i += 16) {
    lines.push(i.toString(16).padStart(4, "0") + "    " + model.bytes.slice(i, i + 16).map(hex).join(" "));
  }
  el("hex").textContent = lines.join("\n");

  let frames = engine.run(false);
  let tick = total;
  let timer = null;
  el("seek").max = total;
  const buttons = engine.words[0].map((event, i) => {
    const button = document.createElement("button");
    const title = i ? model.events[event] : "SET_A0 / SET_A1";
    button.type = "button";
    button.title = "Step " + (i + 1) + " · " + title;
    button.setAttribute("aria-label", button.title);
    const labels = {0: ["A0 / A1", "0/1"], 5: ["DRAFT A1", "D1"],
                    6: ["DRAFT B0", "D2"], 8: ["·", "·"], 9: ["QUERY A", "A?"]};
    labels[event].forEach((label, j) => {
      const span = document.createElement("span");
      span.className = j ? "short" : "long";
      span.textContent = label;
      button.append(span);
    });
    button.onclick = () => seek(i + 1);
    el("events").append(button);
    return button;
  });

  function firstMismatch() {
    return frames[0].findIndex((_, i) => frames.some(row => row[i].wrong));
  }

  function explain(a, b) {
    const bad = firstMismatch();
    const failed = bad >= 0 && bad <= tick;
    el("finding").classList.toggle("wrong", failed);
    el("mark").textContent = failed ? "!" : tick === total ? "✓" : "i";
    let result, reason;
    if (failed) {
      const history = frames[0][bad].wrong ? 0 : 1;
      const f = frames[history][bad];
      result = "First error at step " + bad + " · History " + "AB"[history];
      reason = model.events[f.event] + " produced " + model.actions[f.action] +
        " instead of " + model.actions[f.expected] + ". " +
        (toggle.checked && a.after === b.after
          ? "The merge left both histories in S" + a.after + "."
          : "The controller lost a required distinction.");
    } else if (!tick) {
      result = "Both histories start in S0";
      reason = "The first input writes a different value to A in each history.";
    } else if (tick === total) {
      result = "Both answers are correct";
      reason = "QUERY_A distinguishes S" + a.before + " from S" + b.before +
        (a.before === a.after && b.before === b.after ? " and preserves both states." : ".");
    } else if (a.after === b.after) {
      result = "Both histories now share S" + a.after;
      reason = "The remaining inputs are identical, so the controller must give the same answer twice.";
    } else {
      result = tick === 1 ? "The write created two different states" : "The two states remain distinct";
      reason = tick === 1 ? "Each state must carry its bit until the question arrives."
        : tick < 4 ? "A draft is visible but must leave the last committed write intact."
        : "The controller must wait through the delay without losing the stored bit.";
    }
    el("result").textContent = result;
    el("reason").textContent = reason;
  }

  function draw() {
    const a = frames[0][tick], b = frames[1][tick];
    el("progress").textContent = "Step " + String(tick).padStart(2, "0") + " / " + total;
    el("input").textContent = !tick ? "START" : tick === 1 ? "SET_A0 / SET_A1"
      : model.events[a.event] + (a.event === 8 ? "  " + (tick - 3) + "/8" : "");
    el("seek").value = tick;
    el("back").disabled = !tick;
    el("next").disabled = tick === total;
    el("play").textContent = timer ? "Pause" : tick === total ? "Replay" : "Play";
    buttons.forEach((button, i) => {
      if (i === tick - 1) button.setAttribute("aria-current", "step");
      else button.removeAttribute("aria-current");
      button.classList.toggle("past", i + 1 < tick);
    });
    tracks.forEach((track, index) => {
      const f = frames[index][tick];
      track.classList.toggle("wrong", !!f.wrong);
      track.querySelector(".state").textContent = "S" + f.after;
      track.querySelector(".prior").textContent = !tick ? "Initial state"
        : f.next !== f.after ? "Merged from S" + f.next : "From S" + f.before;
      track.querySelector(".action").textContent = tick ? model.actions[f.action] : "—";
      track.querySelector(".expected").textContent = tick ? "Expected " + model.actions[f.expected] : "Awaiting input";
    });
    el("cells").textContent = tick ? [a, b].map((f, i) => "History " + "AB"[i] +
      " · offset " + f.offset + " · " + hex(f.next) + " " + hex(f.action)).join("   |   ") : "No transitions yet.";
    explain(a, b);
  }

  function stop() {
    clearInterval(timer);
    timer = null;
  }
  function seek(value) {
    stop();
    tick = Math.max(0, Math.min(total, value));
    draw();
  }
  function play() {
    if (timer) return seek(tick);
    if (tick === total) tick = 0;
    timer = setInterval(() => {
      if (++tick === total) stop();
      draw();
    }, 800 / Number(el("speed").value));
    draw();
  }

  el("play").onclick = play;
  el("back").onclick = () => seek(tick - 1);
  el("next").onclick = () => seek(tick + 1);
  el("jump").onclick = () => seek(total);
  el("seek").oninput = event => seek(Number(event.target.value));
  el("speed").onchange = () => {
    if (timer) { stop(); play(); }
  };
  toggle.onchange = () => {
    frames = engine.run(toggle.checked);
    const mismatch = firstMismatch();
    seek(mismatch < 0 ? total : mismatch);
  };
  document.addEventListener("keydown", event => {
    if (event.ctrlKey || event.altKey || event.metaKey || event.target.matches("select,input[type=range]")) return;
    if (event.code === "Space" && !event.target.matches("button,input,summary")) play();
    else if (event.key === "ArrowLeft") seek(tick - 1);
    else if (event.key === "ArrowRight") seek(tick + 1);
    else if (event.key === "Home") seek(0);
    else if (event.key === "End") seek(total);
    else if (event.key.toLowerCase() === "m" && !event.repeat) toggle.click();
    else return;
    event.preventDefault();
  });
  draw();
  el("viewer").hidden = false;
}

try {
  mount(globalThis.CPT_MODEL);
} catch (error) {
  el("failure").textContent = error.message;
  el("failure").hidden = false;
}
