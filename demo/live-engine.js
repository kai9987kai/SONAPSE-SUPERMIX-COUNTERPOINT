"use strict";

// The subjects see only the current event and their own state byte.
// This file has no network, DOM or timer dependency.
const LiveEngine = (() => {
  const MAX_TICKS = 256, WINDOW = 100;
  const scenarios = {mixed: "Mixed stream", swap: "Pending swap", flip: "Pending flip",
                     cancel: "Cancelled edit", stale: "Reset under load", absent: "Missing value"};
  const integer = (x, max) => Number.isInteger(x) && x >= 0 && x <= max;
  function machine(bytes) {
    if (!Array.isArray(bytes) || !bytes.every(x => integer(x, 255)) ||
        bytes.slice(0, 4).join() !== "67,80,84,49" || !integer(bytes[4], 39) || !bytes[4] ||
        bytes[5] !== 13 || bytes[6] !== 0 || bytes[7] !== 0 || bytes.length !== 8 + 26 * bytes[4]) {
      throw Error("Invalid CPT1 header or length.");
    }
    for (let i = 8; i < bytes.length; i += 2) {
      if (bytes[i] >= bytes[4] || bytes[i + 1] >= 4 ||
          ((i - 8) % 26 === 24 && (bytes[i] || bytes[i + 1]))) throw Error("Invalid CPT1 transition.");
    }
    return (state, event) => {
      const offset = 8 + 2 * (state * 13 + event);
      return {before: state, after: bytes[offset], output: bytes[offset + 1]};
    };
  }

  function generate(seed, number, scenario) {
    // A pair has its own stream, so changing playback speed or replaying a
    // failure cannot perturb the future cases. Each pair starts at state 0.
    let state = (seed ^ Math.imul(number, 0x9e3779b9)) >>> 0;
    const choose = n => {
      state = (state + 0x6d2b79f5) >>> 0;
      let z = Math.imul(state ^ (state >>> 15), 1 | state);
      z ^= z + Math.imul(z ^ (z >>> 7), 61 | z);
      return Math.floor(((z ^ (z >>> 14)) >>> 0) * n / 4294967296);
    };
    if (scenario === "inspections") {
      // An independent demonstration stream. Reset before each new task.
      const check = () => {
        const bit = choose(2), cancel = choose(2);
        const wait = n => Array(n).fill(8);
        return [bit,3-bit,9,10,4,...wait(choose(2)*(2-cancel)),
          ...(cancel ? [5] : []),...wait(choose(2)),6+choose(2),9,10,12];
      };
      const prefix = [...check(), ...check()];
      const last = generate(seed ^ 0x471325, number, "mixed");
      // A practice delay may contain reads. Keep the cue hidden until
      // the last tick by replacing intermediate reads with idle events.
      const words = last.words.map(w => prefix.concat(w.map((x,i) =>
        i<w.length-1 && x>=9 && x<=11 ? 8 : x)));
      return {number, kind:scenario, words};
    }
    const keys = Object.keys(scenarios).slice(1);
    const kind = scenario === "mixed" ? keys[choose(keys.length)] : scenario;
    const bit = choose(2), b = choose(2), edit = choose(2) + 6;
    const waits = () => Array.from({length: 2 + choose(8)}, () => [8, 8, 8, 9, 10, 11][choose(6)]);
    const delay = waits(), tail = waits();
    let prefix = [choose(2), 2 + choose(2), 4, choose(2) + 6, 9];
    if (kind === "stale" || kind === "absent") prefix.push(4, 12);
    else if (choose(2)) prefix = [];
    const words = [0, 1].map(j => {
      const cue = j ? 5 : 4;
      if (kind === "swap") {
        return [...prefix, bit, 2 + (1 - bit), cue, ...delay, 6, ...tail, 9];
      }
      if (kind === "flip") {
        return [...prefix, cue, 2 + b, bit, ...delay, 7, ...tail, 11];
      }
      if (kind === "cancel") {
        return [...prefix, 4, 2 + b, bit ^ j, ...delay, 5, edit, ...tail, 11];
      }
      if (kind === "stale") {
        return [...prefix, bit ^ j, 2 + b, 4, ...delay, edit, 7, ...tail, edit === 6 ? 10 : 9];
      }
      // One branch can answer after the swap, its twin must abstain.
      return [...prefix, 2 + b, cue, ...delay, 6, ...tail, 9];
    });
    if (choose(2)) words.reverse();
    return {number, kind, words};
  }

  function validate(words, version) {
    const maximum = version === 11 ? 279 : MAX_TICKS;
    if (!Array.isArray(words) || words.length !== 2 || words.some(w =>
      !Array.isArray(w) || !w.length || w.length > maximum || !w.every(x => integer(x, 12)))) {
      throw Error("Each history needs 1–"+maximum+" valid events.");
    }
    const [a, b] = words;
    if (a.length !== b.length) throw Error("Both histories must have the same length.");
    if (a.at(-1) !== b.at(-1) || a.at(-1) < 9 || a.at(-1) > 11) {
      throw Error("End both histories with the same query.");
    }
    return words;
  }

  function parse(text, events) {
    if (!text.trim()) throw Error("Enter events for both histories.");
    return text.trim().toUpperCase().split(/[\s,]+/).map(t => {
      const id = /^\d+$/.test(t) ? Number(t) : events.indexOf(t);
      if (!integer(id, 12)) throw Error("Unknown event: " + t.slice(0, 48));
      return id;
    });
  }

  function runner(pair, programs, version) {
    validate(pair.words, version);
    const names = Object.keys(programs);
    const states = Object.fromEntries(names.map(n => [n, [0, 0]]));
    const frames = [];
    const first = {};
    // Advance only unseen ticks. Seek/playback use the cached prefix.
    const visit = tick => {
      if (!integer(tick, pair.words[0].length - 1)) throw Error("Invalid cursor.");
      while (frames.length <= tick) {
        const i = frames.length, frame = {};
        for (const name of names) {
          frame[name] = pair.words.map((word, side) => {
            const step = programs[name](states[name][side], word[i]);
            states[name][side] = step.after;
            return step;
          });
        }
        for (const name of names) {
          frame[name].forEach((step, side) => {
            step.wrong = step.output !== frame.reference[side].output;
            if (step.wrong && first[name] === undefined) first[name] = i;
          });
        }
        frames.push(frame);
      }
      return frames[tick];
    };
    return {pair, visit, first, frames, length: pair.words[0].length};
  }

  function summary(run, names) {
    if (run.frames.length !== run.length) throw Error("An incomplete pair cannot be scored.");
    return Object.fromEntries(names.map(name => [name, {
      both: run.frames.at(-1)[name].every(x => !x.wrong),
      trace: run.first[name] === undefined,
      first: run.first[name] ?? -1
    }]));
  }

  // Product BFS from the two already-reached reference states. Search only
  // the explicit reference, never the competing programs, to choose a probe.
  function probe(bytes, left, right) {
    const step = machine(bytes);
    if (left === right) return null;
    const queue = [[left, right, []]];
    const seen = new Set([left * 256 + right]);
    for (let i = 0; i < queue.length; i++) {
      const [a, b, word] = queue[i];
      for (let x = 0; x < 13; x++) {
        const u = step(a, x), v = step(b, x);
        if (u.output !== v.output) {
          return {suffix: [...word, x], outputs: [u.output, v.output]};
        }
        const key = u.after * 256 + v.after;
        if (u.after !== v.after && !seen.has(key)) {
          seen.add(key);
          queue.push([u.after, v.after, [...word, x]]);
        }
      }
    }
    return null;
  }

  // Every shortest counterexample has a prefix on which both programs
  // agree with the reference. Explore each such product state only once.
  function distinguish(reference, targeted, peer) {
    const steps = [reference, targeted, peer].map(machine);
    const queue = [{states: [0,0,0], word: []}], seen = new Set([0]);
    const wins = [null, null];
    for (let i=0; i < queue.length; i++) {
      const {states, word} = queue[i];
      for (let event=0; event < 13; event++) {
        const [r,t,p] = steps.map((step,j) => step(states[j], event));
        const a = t.output === r.output, b = p.output === r.output;
        if (a !== b) {
          const side = a ? 0 : 1;
          if (!wins[side]) wins[side] = [...word, event];
          if (wins[0] && wins[1]) return wins;
        } else if (a) {
          const key = (r.after * 256 + t.after) * 256 + p.after;
          if (seen.has(key)) continue;
          seen.add(key);
          queue.push({states: [r.after, t.after, p.after], word: [...word, event]});
        }
      }
    }
    return wins;
  }

  function validateCase(value, data) {
    if (!value || !data.seeds.map(String).includes(value.seed) ||
        !data.budgets.map(String).includes(value.budget) ||
        !integer(value.stream, 0xffffffff) || !integer(value.number, Number.MAX_SAFE_INTEGER) ||
        !Number.isSafeInteger(value.tick)) throw Error("Unsupported replay or model settings.");
    const words = validate(value.words, data.version);
    if (!integer(value.tick, words[0].length - 1)) throw Error("Replay tick outside history.");
    const training = data.models[value.seed][value.budget];
    if (typeof value.peer !== "string" || !Object.keys(training).includes(value.peer) ||
        ["targeted", "reference"].includes(value.peer)) throw Error("Unknown comparison method.");
    return {words, number: value.number, tick: value.tick, stream: value.stream,
            seed: value.seed, budget: value.budget, peer: value.peer};
  }

  function linkedCase(hash, data) {
    const bad = "Invalid case link. Open a pair from V2 results.";
    if (hash.length > 8000 || !hash.startsWith("#case=")) throw Error(bad);
    let value;
    try { value = JSON.parse(decodeURIComponent(hash.slice(6))); } catch { throw Error(bad); }
    if (!value || Object.keys(value).sort().join() !== "budget,number,peer,seed,tick,words") throw Error(bad);
    return validateCase({...value, stream: 0}, data);
  }

  function readReplay(raw, data) {
    if (raw.length > 262144) throw Error("Use a replay smaller than 256 KiB.");
    let value;
    try { value = JSON.parse(raw); } catch { throw Error("Invalid JSON."); }
    const version = data.version || 2;
    if (value?.format !== "counterpoint.live.v" + version) {
      throw Error("This file needs a matching replay version. Switch live editions and try again.");
    }
    if (version >= 3 && value.receipt !== data.receipt) throw Error("Different V" + version + " campaign receipt.");
    if (version >= 5 && value.panel !== data.panel) throw Error("Different V" + version + " panel. Switch panels to replay this file.");
    if (version === 11 && value.workload !== data.workload) throw Error("Choose the workload saved in this V11 replay.");
    const cfg = validateCase(value, data);
    const training = data.models[cfg.seed][cfg.budget];
    const expected = {reference: data.reference, targeted: training.targeted, [cfg.peer]: training[cfg.peer]};
    for (const [key, bytes] of Object.entries(expected)) {
      const stored = value.tables?.[key];
      if (!Array.isArray(stored) || stored.length !== bytes.length || !stored.every((v,i) => v === bytes[i])) {
        throw Error("The replay uses different controller bytes.");
      }
    }
    // Never trust uploaded labels, outputs or program code.
    return cfg;
  }
  return {machine, generate, runner, summary, probe, distinguish, parse, validate, readReplay, linkedCase, scenarios, WINDOW};
})();
