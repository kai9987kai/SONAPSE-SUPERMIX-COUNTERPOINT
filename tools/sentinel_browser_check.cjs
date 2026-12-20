"use strict";
// Validate local files under Node. This checker never opens a browser or runs a server.
const fs=require("node:fs"),crypto=require("node:crypto"),path=require("node:path");
const zlib=require("node:zlib"),vm=require("node:vm"),assert=require("node:assert/strict");
const root=path.resolve(__dirname,"..");
const run=path.resolve(process.argv[2]||path.join(root,"runs/v11"));
const demo=path.resolve(process.argv[3]||path.join(root,"demo"));
const source=name=>fs.readFileSync(path.join(root,"demo",name),"utf8");
const blob=name=>fs.readFileSync(path.join(run,name));
const hash=data=>crypto.createHash("sha256").update(data).digest("hex");
const load=name=>JSON.parse(fs.readFileSync(path.join(demo,"sentinel-"+name+".js"),"utf8")
  .split(/=(.*)/s,2)[1].trim().slice(0,-1));
const lib=load("models"), results=load("data"),traces=load("traces");
const api=vm.runInThisContext(source("live-engine.js")+"\nLiveEngine;");
vm.runInThisContext(source("sentinel-library.js"));
const R=globalThis.SentinelRegistry(lib), receipts=hash(blob("receipt.json"));
for (const data of [lib,results,traces]) assert.equal(data.receipt,receipts);
assert.deepEqual(Buffer.concat(R.tables.map(a=>Buffer.from(a))),blob("tables.bin"));
assert.deepEqual(Buffer.from(R.reference),blob("reference.cpt"));
const ids=blob("ids.bin");
let i=0;
for (const seed of R.seeds) for (const p of R.schedule) for (const b of R.budgets) {
  const row=R.row(p,seed,b);
  for (const v of row) assert.equal(v,ids[i++]);
}
assert.equal(i,ids.length);
const questions=R.schedule.map(p=>zlib.gunzipSync(Buffer.from(traces.logs[p],"base64")));
let probes=0;
for (let j=0;j<R.n;j++) {
  const seed=R.seeds[j];
  const saved=JSON.parse(zlib.gunzipSync(blob("seeds/"+seed+".json.gz")));
  for (let k=0;k<R.schedule.length;k++) {
    const log=saved.logs[R.schedule[k]], panel=questions[k];
    let position=j*41;
    const meta=panel.readUInt32LE(4*position++);
    const diagram=Array.from({length:4},(_,u)=>meta>>>(10+4*u)&15).filter(Boolean);
    assert.equal(diagram.join(),log.layout.join());
    for (const a of R.arms) {
      const row=log.arms[a];
      assert.equal(meta&1023,row.remaining[0]);
      for (let t=0;t<4;t++) {
        const v=panel.readUInt32LE(position++*4), code=v&511;
        const s=Math.floor(code/27),e=Math.floor(code%27/3),q=code%3;
        assert.equal([s,e,q].join(),row.order[t].join());
        assert.equal(row.labels[t][1],v>>>9&3);
        assert.equal(row.remaining[t+1],v>>>11);
        assert.equal([...results.access[s],e,...results.probes[q]].join(),row.labels[t][0].join());
        probes++;
      }
    }
  }
}
const extras = process.argv.slice(4);
let parts;
if (extras[0]==="--parts") {
  extras.shift();
  parts=JSON.parse(fs.readFileSync(extras.shift(),"utf8"));
  assert.equal(receipts,parts.receipt);
  assert(results.components);
}
let savedPairs=0,late=0,links=0,comparisons=0,replications=0,imports=0,mixes=0;
for (const [suite,summary] of Object.entries(results.suites)) {
  const report=JSON.parse(zlib.gunzipSync(blob(suite+"-contrast.json.gz")));
  const decision=JSON.parse(blob(suite+"-decision.json"));
  assert.equal(report.focus,summary.focus);
  assert.deepEqual(report.families,summary.families);
  assert.equal(report.cases,summary.cases);
  for (const p of R.schedule) for (const b of [1,2]) {
    const contrasts=report.panels[p][b];
    const programs=results.components?.[suite];
    const ids=programs && R.seeds.map(seed=>R.row(p,seed,b));
    if (parts && ["long","short"].includes(suite)) {
      for (let i=0;i<24;i++) for (let j=0;j<3;j++) {
        assert.equal(programs[i][j],report.families.reduce((n,c)=>n+parts.counts[c][i][j+1],0));
      }
    }
    for (const [key,r] of Object.entries(contrasts)) {
      const gate=decision[p].gates[b][key];
      const by_cell=Object.fromEntries(report.families.map(f=>[f,r.by_cell[f]]));
      assert.deepEqual(summary.panels[p][b][key],{...r,by_cell,gate});
      comparisons++;
      if (programs) {
        const a=R.arms.indexOf(r.candidate),z=R.arms.indexOf(r.comparator);
        const scoreMix=globalThis.SentinelMix(programs,ids,a,z);
        const both=scoreMix(100,100);
        for (const k of ["wins","ties","losses","gain"]) assert.equal(both[k],r[k]);
        assert.equal(both.buyer,r.targeted);
        assert.equal(both.peer,r.baseline);
        assert.deepEqual(scoreMix(0,0).weights,[10000,0,0]);
        assert.deepEqual(scoreMix(100,0).weights,[0,10000,0]);
        const mixed=scoreMix(60,25);  // 40%, 45%, 15%
        assert.deepEqual(mixed.weights,[4000,4500,1500]);
        const values=programs.map(([x,y,z])=>8*x+9*y+3*z);
        let w=0,l=0,gap=0;
        for (const row of ids) {
          const d=values[row[a]]-values[row[z]];
          gap+=d; w+=Number(d>0); l+=Number(d<0);
        }
        assert.equal(mixed.gain,gap/(20*R.n*report.cases));
        assert.deepEqual([mixed.wins,mixed.ties,mixed.losses],[w,R.n-w-l,l]);
        mixes++;
      }
      if (results.replication && ["pulse","blackout"].includes(p) &&
          r.candidate===summary.focus && ["guarded","local"].includes(r.comparator)) {
        const code=[suite,p,b,r.candidate,r.comparator].join("/");
        const {first,second,full}=results.replication.rows[code];
        for(const name of ["wins","ties","losses","gain"]) assert.equal(full[name],r[name]);
        assert.equal(first.seeds+second.seeds,R.n);
        assert.equal(first.pairs+second.pairs,summary.cases);
        for(const v of [first,second,full]) {
          assert.equal(v.wins+v.ties+v.losses,v.seeds);
          assert(v.bonferroni_lower<=v.crossed_lower && v.crossed_lower<=v.crossed_upper);
          replications++;
        }
      }
    }
  }
}
assert.equal(comparisons,2040);
if(results.replication) assert.equal(replications,96);
if(results.components) assert.equal(mixes,1020);
for(const dir of extras){
  const info=JSON.parse(fs.readFileSync(path.join(dir,"inspection.json")));
  for(const [filename,pin] of Object.entries(info.sha256)) {
    assert.equal(path.basename(filename),filename);
    assert.equal(hash(fs.readFileSync(path.join(dir,filename))),pin);
  }
  const url=new URL(info.live,"http://localhost/");
  const preset=url.hash.slice(5).split(","),panel=preset.pop();
  const data=R.activate(panel,preset,url.searchParams);
  const raw=fs.readFileSync(path.join(dir,"pair.json"),"utf8");
  const record=api.readReplay(raw,data);
  const pair=score(record.words,...Object.values(info.programs));
  for(const [alias,method] of [["targeted",info.candidate],["guarded",info.peer]]){
    assert.equal(pair[alias].first, (info.first_error_tick[method]??0)-1);
    const model=fs.readFileSync(path.join(dir,method+".cpt"));
    assert.deepEqual(model,Buffer.from(R.tables[info.programs[method]]));
  }
  assert.equal(record.number,info.pair);
  imports++;
}
function score(words,a,b){
  const bytes={reference:R.reference,targeted:R.tables[a],guarded:R.tables[b]};
  const runner=api.runner({words},Object.fromEntries(Object.entries(bytes)
    .map(([name,raw])=>[name,api.machine(raw)])),11);
  runner.visit(runner.length-1);
  return api.summary(runner,["targeted","guarded"]);
}
for (const [suite,examples] of Object.entries(lib.examples)) {
  for (const key of Object.keys(examples)) {
    const [a,b]=key.split("-").map(Number);
    const item=R.example(suite,a,b,"win");
    assert.equal(item.number,R.example(suite,b,a,"loss").number);
    assert(results.suites[suite].families.includes(item.cell));
    const pair=score(item.words,a,b);
    assert(pair.targeted.trace && !pair.guarded.trace);
    assert.equal(item.tick,pair.guarded.first);
    savedPairs++;
    if (item.words[0].length>256) {
      assert.throws(()=>api.validate(item.words,10));
      late++;
    }
  }
  for (const panel of R.schedule) for (const budget of [1,2]) {
    const focus=results.suites[suite].focus;
    const peer="guarded";
    const current=results.suites[suite].panels[panel][budget][focus+"-"+peer];
    const totals=R.tables.map((_,k)=>results.suites[suite].families
      .reduce((sum,c)=>sum+results.scores[c][k],0));
    let wins=0,losses=0,delta=0;
    const picked={};
    for (const seed of R.seeds) {
      const row=R.row(panel,seed,budget);
      const a=row[R.arms.indexOf(focus)],b=row[R.arms.indexOf(peer)];
      wins+=Number(totals[a]>totals[b]);
      losses+=Number(totals[b]>totals[a]);
      delta+=totals[a]-totals[b];
      for (const side of ["win","loss"]) if (a!==b && !picked[side]) {
        const item=R.example(suite,a,b,side);
        if (item) picked[side]=R.liveHref({panel,seed,budget,peer,focus,suite},item);
      }
    }
    assert.equal(wins,current.wins);
    assert.equal(losses,current.losses);
    assert.equal(delta/(R.n*results.suites[suite].cases),current.gain);
    for (const href of Object.values(picked)) {
      const url=new URL(href,"http://localhost/");
      const preset=url.hash.slice(5).split(",");
      assert.equal(preset.pop(),panel);
      const data=R.activate(panel,preset,url.searchParams);
      const record=data.archived[url.searchParams.get("archive")];
      const cfg=api.readReplay(JSON.stringify(record),data);
      assert.equal(cfg.seed,preset[0]);
      assert.throws(()=>api.readReplay(JSON.stringify({...record,workload:"invalid"}),data));
      assert.throws(()=>api.readReplay(JSON.stringify({...record,tables:{}}),data));
      links++;
    }
  }
}
for (let k=1;k<=512;k++){
  const sample=api.generate(2027,k,"inspections");
  const words=api.validate(sample.words,11);
  assert.deepEqual(sample,api.generate(2027,k,"inspections"));
  assert.equal(words[0].filter((x,i)=>x!==words[1][i]).length,1);
  const step=api.machine(R.reference);
  function trace(w) {
    let s=0;
    return w.map(x=>{const r=step(s,x);s=r.after;return r.output;});
  }
  const [x,y]=words.map(trace);
  assert.notEqual(x.at(-1),y.at(-1));
  assert.deepEqual(x.slice(0,-1),y.slice(0,-1));
}
console.log(JSON.stringify({receipts,deployments:i,probes,savedPairs,late,links,practicePairs:512,comparisons,replications,imports,mixes,parts:!!parts}));
