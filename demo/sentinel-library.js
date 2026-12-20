"use strict";

// V11 uses fixed-width controller indices so a browser can open just one seed.
// Both the explorer and Live read this same array, including the 4 and 8 budgets.
globalThis.SentinelRegistry = function SentinelRegistry(library) {
  if (library?.version !== 11 || !library.receipt) throw Error("Invalid V11 model library.");
  const bytes = value => Uint8Array.from(atob(value), c => c.charCodeAt(0));
  const codes = bytes(library.codes);
  const view = new DataView(codes.buffer);
  const registry = bytes(library.registry);
  const {arms, budgets, first, n} = library;
  const schedule = Object.keys(library.panels);
  const tables = library.tables.map(x => Array.from(bytes(x)));
  const reference = Array.from(bytes(library.reference));
  const width = arms.length * budgets.length;
  const seeds = Array.from({length:n}, (_,i) => first+i);
  if (codes.length !== n*schedule.length*4 || registry.length !== width*library.profiles ||
      registry.some(x => x >= tables.length) || tables.length !== 24 || tables.some(x => x.length !== 476)) {
    throw Error("Incomplete V11 controller registry.");
  }
  const profiles = new Uint32Array(codes.length/4);
  for (let i=0; i<profiles.length; i++) {
    profiles[i] = view.getUint32(i*4,true);
    if (profiles[i]>=library.profiles) throw Error("Unknown controller vector.");
  }
  function row(panel,seed,budget) {
    const p = schedule.indexOf(panel), b = budgets.indexOf(+budget), i = +seed-first;
    if (p<0 || b<0 || !Number.isInteger(i) || i<0 || i>=n) throw Error("Invalid panel, seed or budget.");
    const offset = profiles[i*schedule.length+p]*width+b*arms.length;
    return registry.subarray(offset,offset+arms.length);
  }
  function example(suite,a,b,outcome) {
    if (outcome!=="win" && outcome!=="loss") return null;
    const key = (outcome==="win" ? [a,b] : [b,a]).join("-");
    const pointer = library.examples[suite]?.[key];
    if (!pointer) return null;
    const [number,tick] = pointer;
    const history = library.histories[number];
    const raw = Array.from(bytes(history.words));
    const words = [raw.slice(0,raw.length/2),raw.slice(raw.length/2)];
    return {...history,number,tick,words,slug:[suite,outcome,a,b].join("-")};
  }
  function liveHref({panel,seed,budget,peer,suite,focus},saved) {
    const query = new URLSearchParams({suite,workload:focus==="standard" ? "standard" : "inspected"});
    if (saved) query.set("archive",saved.slug);
    const rival = peer==="targeted" ? "inspected" : peer;
    return "live.html?"+query+"#v11="+[seed,budget,rival,panel].join(",");
  }
  function activate(panel,preset,query) {
    const [seed,budget,peer] = preset;
    const workload = query.get("workload") || "inspected";
    const standard = workload==="standard";
    const suite = query.get("suite") || (standard ? "double" : "long");
    if (!["standard","inspected"].includes(workload) || !Object.hasOwn(library.examples,suite)) {
      throw Error("Invalid V11 workload or suite.");
    }
    const alias = arm => !standard ? arm : arm==="standard" ? "targeted" : arm==="targeted" ? "inspected" : arm;
    const methods = arms.map(alias);
    const models = Object.create(null);
    // The browser only creates records for seed numbers actually visited.
    for (const s of seeds) {
      Object.defineProperty(models,s,{enumerable:true,get() {
        return Object.fromEntries(budgets.map(b => [b,Object.fromEntries(
          Array.from(row(panel,s,b),(k,i) => [methods[i],tables[k]]))]));
      }});
    }
    const data = {version:11,receipt:library.receipt,workload,suite,panel,seeds,budgets,arms:methods,
      models,reference,events:library.events,actions:library.actions,primary:1,archived:Object.create(null)};
    const archive = query.get("archive");
    if (archive) {
      const ids = row(panel,seed,budget);
      const saved = example(suite,ids[methods.indexOf("targeted")],ids[methods.indexOf(peer)],archive.split("-")[1]);
      if (!saved || saved.slug!==archive) throw Error("This pair belongs to different programs.");
      const set = models[seed][budget];
      data.archived[archive] = {format:"counterpoint.live.v11",workload,panel,seed,budget,peer,
        receipt:data.receipt,stream:0,tick:saved.tick,number:saved.number,words:saved.words,
        tables:{reference,targeted:set.targeted,[peer]:set[peer]}};
    }
    return data;
  }
  return {arms,budgets,first,n,seeds,tables,schedule,reference,row,example,liveHref,activate};
};

// Keep count differences exact even when both sliders are in use. Each job
// contributes integer weights out of 10,000 and each seed keeps its own IDs.
globalThis.SentinelMix = function(programs,rows,left,right) {
  const pairs = programs[0][2];
  if (!pairs || !rows.length || !Number.isSafeInteger(10000*pairs*rows.length) ||
      !programs.every(r=>r.length===3 && r.every(Number.isSafeInteger) &&
        pairs>=r[0] && r[0]>=r[1] && r[1]>=r[2] && r[2]>=0)) throw Error("Invalid job counts.");
  const n=programs.length, freq=new Uint32Array(n*n);
  for (const ids of rows) {
    const a=ids[left], b=ids[right];
    if (!programs[a] || !programs[b]) throw Error("Unknown deployment.");
    freq[n*a+b]++;
  }
  const occupied=[];
  freq.forEach((k,i)=>{ if (k) occupied.push([Math.floor(i/n),i%n,k]); });
  return (first,second)=>{
    if (![first,second].every(x=>Number.isInteger(x) && x>=0 && x<=100)) throw Error("Invalid percentage.");
    const weights=[100*(100-first),first*(100-second),first*second];
    const scores=programs.map(p=>p[0]*weights[0]+p[1]*weights[1]+p[2]*weights[2]);
    let a=0,b=0,wins=0,losses=0;
    for (const [i,j,k] of occupied) {
      a+=k*scores[i]; b+=k*scores[j];
      if (scores[i]>scores[j]) wins+=k;
      else if (scores[i]<scores[j]) losses+=k;
    }
    const total=10000*pairs*rows.length;
    return {weights,first,second,buyer:a/total,peer:b/total,gain:(a-b)/total,
      wins,ties:rows.length-wins-losses,losses};
  };
};
