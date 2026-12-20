"use strict";
// Run deterministic V2–V10 playback on the old and extended engines without a browser.
const fs = require("node:fs"), path = require("node:path"), vm = require("node:vm");
const {execFileSync} = require("node:child_process");
const {createHash} = require("node:crypto"), assert = require("node:assert/strict");
const root = path.resolve(__dirname,"..");
const prior = "be6dae7ef716dffb3c84a0ac9e843b8f1ae203c1";
const file = name => fs.readFileSync(path.join(root,"demo",name+".js"));
const hash = raw => createHash("sha256").update(raw).digest("hex");
const source = process.argv[2] && process.argv[2]!=="-" ? fs.readFileSync(process.argv[2]) :
  execFileSync("git",["show",prior+":demo/live-engine.js"],{cwd:root});
const blob = createHash("sha1").update("blob "+source.length+"\0").update(source).digest("hex");
assert.equal(blob,"bb910f9cbb31e579e6eaec9e071c0cd9593e312b");
const engine = code => vm.runInThisContext("(()=>{"+code.toString("utf8")+"\nreturn LiveEngine;})()");
const previous=engine(source), current=engine(file("live-engine"));
const record = {prior,source:hash(source),current:hash(file("live-engine")),checker:hash(fs.readFileSync(__filename)),
  editions:{},cases:0,generated:0,pairTicks:0};
assert.deepEqual(current.scenarios,previous.scenarios);
assert.equal(current.WINDOW,previous.WINDOW);

function run(api,pair,programs,version) {
  const machines=Object.fromEntries(Object.entries(programs).map(([key,raw])=>[key,api.machine(raw)]));
  const value=api.runner(pair,machines,version);
  value.visit(Math.floor(value.length/2));
  value.visit(0);
  value.visit(value.length-1);
  return {frames:value.frames,first:value.first,summary:api.summary(value,Object.keys(machines).slice(1))};
}
function parity(pair,programs,v) {
  const a=run(previous,pair,programs,v);
  const b=run(current,pair,programs,v);
  assert.deepEqual(a,b);
  record.pairTicks+=a.frames.length;
}
function panel(data,encoded,version) {
  const bank=encoded?.map(x=>Array.from(Buffer.from(x,"base64")));
  if (bank) {
    data.reference=bank[data.reference];
    for(const by of Object.values(data.models)) for(const row of Object.values(by)) {
      for(const k of data.arms) row[k]=bank[row[k]];
    }
  }
  const archived=Object.values(data.archived||{});
  for(const x of archived) {
    if(version>=6) {
      const row=data.models[x.seed][x.budget];
      x.tables={reference:data.reference,targeted:row.targeted,[x.peer]:row[x.peer]};
    }
    const raw=JSON.stringify(x);
    const a=previous.readReplay(raw,data), b=current.readReplay(raw,data);
    assert.deepEqual(a,b);
    parity(a,{reference:data.reference,targeted:x.tables.targeted,[x.peer]:x.tables[x.peer]},version);
    record.cases++;
  }
  const seed=data.seeds[0];
  for(const scenario of Object.keys(previous.scenarios)) {
    for(const [k,b] of data.budgets.entries()) {
      const old=previous.generate(seed,k+1,scenario);
      const modern=current.generate(seed,k+1,scenario);
      assert.deepEqual(old,modern);
      const row=data.models[seed][b];
      const peer=Object.keys(row).find(m=>m!=="targeted" && m!=="reference");
      parity(modern,{reference:data.reference,targeted:row.targeted,[peer]:row[peer]},version);
      record.generated++;
    }
  }
  return archived.length;
}
const editions=["live-data","frontier-models","focus-models","pinpoint-models","horizon-models",
                 "prism-models","apex-models","delta-models","balance-models"];
for(const [i,name] of editions.entries()) {
  const version=i+2;
  const raw=file(name);
  const text=raw.toString("utf8");
  const library=JSON.parse(text.slice(text.indexOf("=")+1).trim().slice(0,-1));
  const panels=version<5?[library]:Object.values(version===5?library:library.panels);
  let cases=0;
  for (const d of panels) cases+=panel(d,version>=6?library.tables:d.tables,version);
  record.editions[version]={library:hash(raw),panels:panels.length,cases};
  console.error("Matched V"+version,panels.length,"panels",cases,"archived links");
}
const payload=JSON.stringify(record,null,2)+"\n";
if (process.argv[3]) {
  const output=path.resolve(process.argv[3]);
  if(fs.existsSync(output)) assert.equal(fs.readFileSync(output,"utf8"),payload);
  else fs.writeFileSync(output,payload,{flag:"wx"});
}
console.log(payload);
