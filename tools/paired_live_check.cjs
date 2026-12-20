"use strict";
// Read the assignments directly and compare every device seen through the Live adapter.
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path");
const vm=require("node:vm"), {createHash}=require("node:crypto");
const registry=require("../demo/paired-live.js"), playback=require("../demo/paired-replay.js");
const [run,demo,out]=process.argv.slice(2);
if (!out) throw Error("Expected run folder, demo folder and audit filename");
const read=(dir,name)=>fs.readFileSync(path.join(dir,name));
const hash=v=>createHash("sha256").update(v).digest("hex");
const receipt=read(run,"receipt.json"), seal=JSON.parse(receipt).sha256;
function verified(name) {
  const content=read(run,name);
  assert.equal(hash(content),seal[name]);
  return content;
}
function unpack(name,key) {
  const content=read(demo,name).toString("utf8"), start="globalThis."+key+" = ";
  assert.ok(content.startsWith(start) && content.endsWith(";\n"));
  return JSON.parse(content.slice(start.length,-2));
}
const root=path.resolve(__dirname,"../demo"), engine=read(root,"live-engine.js");
const live=vm.runInThisContext("(()=>{"+engine.toString("utf8")+"\nreturn LiveEngine;})()");
const data=unpack("paired-data.js","PairedStudy"), pack=unpack("paired-examples.js","PairedExamples");
const tables=verified("tables.bin"), ids=verified("ids.bin"), cfg=JSON.parse(verified("start.json")).config;
const {arms,panels}=JSON.parse(verified("training.json"));
assert.equal(hash(receipt),data.receipt);
assert.equal(data.seeds,cfg.seeds);
assert.equal(data.first,cfg.first);
assert.deepEqual(data.panels,panels);
assert.deepEqual(data.buyers,arms);
assert.deepEqual(Buffer.from(pack.programs,"base64"),tables);
const api=registry.registry(data,pack,live,playback), examples=playback(data,pack,live);
const idsOf=new Map();
function id(bytes) {
  if (!idsOf.has(bytes)) {
    const b=Buffer.from(bytes),offset=tables.indexOf(b);
    assert.equal(b.length,476);
    assert.ok(offset>=0 && offset%476===0);
    idsOf.set(bytes,offset/476);
  }
  return idsOf.get(bytes);
}
function open(href) {
  const uri=new URL(href,"http://localhost/");
  assert.equal(uri.pathname,"/live.html");
  assert.ok(uri.hash.startsWith("#v11="));
  const preset=uri.hash.slice(5).split(","),panel=preset.pop();
  return api.activate(panel,preset,uri.searchParams);
}
let deployments=0,aliases=0,practice=0,transfers=0,ticks=0;
assert.throws(()=>registry.registry(data,{...pack,receipt:"other"},live,playback));
for (let p=0;p<2;p++) {
  const panel=panels[p];
  const profiles=data.options.map(buyer=>open(registry.href({panel,buyer,peer:"guarded",budget:1,
                                                  length:"double",seed:cfg.first})));
  for (let i=0;i<data.seeds;i++) {
    const seed=cfg.first+i;
    const models=profiles.map(d=>d.models[seed]);
    for (const budget of [1,2]) {
      const pos=((2*i+p)*2+budget-1)*7;
      const row=api.row(panel,seed,budget);
      assert.equal(row.length,7);
      for (let a=0;a<7;a++) assert.equal(row[a],ids[pos+a]);
      deployments+=7;
      for (const [j,trial] of models.entries()) {
        for (const arm of ["targeted","guarded","local"]) {
          const name=arm==="targeted"?data.options[j]:arm;
          assert.equal(id(trial[budget][arm]),ids[pos+arms.indexOf(name)]);
          ++aliases;
        }
      }
    }
  }
  for (const [i,buyer] of data.options.entries()) for (const peer of data.peers)
  for (const budget of [1,2]) for (const length of ["single","double"]) {
    const seed=cfg.first+(i*97+budget-1+p*337+(peer==="local"?111:0))%data.seeds;
    const item={seed,budget,panel,length,buyer,peer};
    const plain=open(registry.href(item)), key=plain.models[seed][budget];
    const x=id(key.targeted),y=id(key[peer]);
    assert.equal(id(plain.reference),0);
    const programs={reference:live.machine(plain.reference),targeted:live.machine(key.targeted),
                    [peer]:live.machine(key[peer])};
    for (const scenario of ["inspections",...Object.keys(live.scenarios)]) {
      const run=live.runner(live.generate(seed,practice+1,scenario),programs,11);
      run.visit(run.length-1); live.summary(run,["targeted",peer]); practice++;
    }
    const family=data.cells[length][transfers/2%4];
    const cells=examples.cells(family,x,y);
    const k=[7,5,3,1,6,2,4,8,0].find(i=>cells[i][0]);
    const job=examples.replay(family,x,y,k);
    for (const checks of [0,2]) {
      const selected=checks?job.checked:job.original;
      const tick=(selected.first??selected.streams[0].length-1)+1;
      const target=new URLSearchParams({inspect:family,checks,pattern:k,tick});
      const matched=open(registry.href(item,target));
      const saved=matched.archived.paired;
      assert.equal(saved.number,job.i+1);
      const value=live.readReplay(JSON.stringify(saved),matched);
      assert.equal(value.tick,tick-1);
      const trace=live.runner(value,programs,matched.version);
      trace.visit(trace.length-1);
      assert.deepEqual([trace.first.targeted??null,trace.first[peer]??null],selected.misses);
      for (const [h,stream] of selected.streams.entries()) for (const [t,frame] of stream.entries()) {
        assert.equal(value.words[h][t],frame.token);
        for (const [j,label] of ["targeted",peer,"reference"].entries()) {
          const {before,after,output}=trace.frames[t][label][h],want=frame.steps[j];
          assert.equal(before,want.before);assert.equal(after,want.after);assert.equal(output,want.output);
        }
        ++ticks;
      }
      const destination=matched.links(value);
      const back=new URL(destination.report,"http://localhost/");
      assert.equal(back.hash,"#pairedLab");
      for (const [key,v] of [...target,...Object.entries(item)]) assert.equal(back.searchParams.get(key),String(v));
      const other=open(destination.swap);
      assert.equal(other.buyer,buyer);
      assert.notEqual(other.panel,panel);
      assert.equal(other.archived.paired,undefined);
      for (const wrong of [{workload:"paired-other"},{receipt:"other"},{panel:other.panel},{tables:{}}])
        assert.throws(()=>live.readReplay(JSON.stringify({...saved,...wrong}),matched));
      transfers++;
    }
  }
}
const setting={seed:data.first,budget:1,panel:"pulse",buyer:"targeted",length:"double",peer:"guarded"};
for (const wrong of [{seed:data.first-1},{seed:data.first+data.seeds},{panel:"cold"},{budget:4},
                     {buyer:"guarded"},{length:"long"},{peer:"mean"}])
  assert.throws(()=>open(registry.href({...setting,...wrong})));
assert.throws(()=>open(registry.href(setting,new URLSearchParams({inspect:"hinge",pattern:0,checks:2,tick:1}))));
assert.throws(()=>open(registry.href(setting,new URLSearchParams({inspect:"parcel",pattern:0,checks:1,tick:1}))));
assert.equal(deployments,ids.length);
assert.equal(transfers,160);
const report={format:"counterpoint.paired.live.v1",receipt:hash(receipt),deployments,aliases,transfers,ticks,practice,
  checker:hash(fs.readFileSync(__filename)),engine:hash(engine),library:hash(read(root,"paired-live.js")),
  reader:hash(read(root,"paired-replay.js")),lab:hash(read(root,"live.js")),
  ids:hash(read(demo,"paired-data.js")),examples:hash(read(demo,"paired-examples.js"))};
if (fs.existsSync(out)) assert.deepEqual(JSON.parse(fs.readFileSync(out)),report);
else fs.writeFileSync(out,JSON.stringify(report,null,2)+"\n",{flag:"wx"});
console.log(JSON.stringify(report));
