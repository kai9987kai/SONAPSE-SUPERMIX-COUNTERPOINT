"use strict";
// Verify transfer to the actual Live player, including every state and emitted action.
const assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path"), vm = require("node:vm");
const {createHash} = require("node:crypto");
const adapter = require("../demo/paired-live.js"), playback = require("../demo/paired-replay.js");
const root = path.resolve(__dirname,"..");
function unpack(file,key) {
  const src = fs.readFileSync(path.join(root,"demo",file),"utf8"), head = "globalThis."+key+" = ";
  assert(src.startsWith(head) && src.endsWith(";\n"));
  return JSON.parse(src.slice(head.length,-2));
}
const engine = fs.readFileSync(path.join(root,"demo/live-engine.js"),"utf8");
const live = vm.runInThisContext("(()=>{"+engine+"\nreturn LiveEngine;})()");
const study = unpack("paired-data.js","PairedStudy"), pack = unpack("paired-examples.js","PairedExamples");
const registry = adapter.registry(study,pack,live,playback);
const hash = b=>createHash("sha256").update(b).digest("hex");

function check(folder) {
  const read = file=>fs.readFileSync(path.join(folder,file));
  const rec = JSON.parse(read("record.json"));
  assert.equal(rec.format,"counterpoint.paired.case.v1");
  assert.equal(rec.receipt,study.receipt);
  assert.deepEqual(rec.events,pack.events);
  assert.deepEqual(rec.actions,pack.actions);
  const {buyer,peer} = rec;
  assert(study.options.includes(buyer) && study.peers.includes(peer));
  const uri = new URL(rec.live,"http://localhost/");
  assert.equal(uri.pathname,"/demo/live.html");
  assert(uri.hash.startsWith("#v11="));
  const preset = uri.hash.slice(5).split(","), panel = preset.pop();
  const data = registry.activate(panel,preset,uri.searchParams);
  assert.equal(panel,rec.panel); assert.equal(data.buyer,buyer);
  assert.deepEqual(preset,[String(rec.seed),String(rec.budget),peer]);
  const roles = ["reference",buyer,peer], slots = ["reference","targeted",peer];
  for (const file of ["original.json","inspected.json","steps.csv","setup.json",...roles.map(a=>a+".cpt")])
    assert.equal(hash(read(file)),rec.sha256[file]);
  assert.equal(JSON.parse(read("setup.json")).length,72);
  const programs = Object.fromEntries(roles.map((a,i)=>[slots[i],live.machine([...read(a+".cpt")])]));
  const csv = read("steps.csv").toString("utf8").trimEnd().split("\n");
  let j = 0;
  assert.equal(csv[j++],["family","member","tick","event",
    ...roles.flatMap(a=>["before","after","action"].map(k=>a+"_"+k))].join(","));
  for (const version of ["original","inspected"]) {
    const raw = read(version+".json").toString("utf8");
    const saved = JSON.parse(raw), loaded = live.readReplay(raw,data), detail = rec.versions[version];
    assert.deepEqual([loaded.seed,loaded.budget,loaded.peer],preset);
    assert.equal(loaded.number,rec.pair); assert.equal(loaded.tick+1,detail.open_at);
    roles.forEach((a,i)=>assert.deepEqual(Buffer.from(saved.tables[slots[i]]),read(a+".cpt")));
    const runner = live.runner(loaded,programs,data.version);
    assert.equal(runner.length,detail.ticks);
    runner.visit(runner.length-1);
    for (const [h,word] of loaded.words.entries()) {
      const errors = [null,null,null];
      word.forEach((event,t)=>{
        const row = [detail.cell,h+1,t+1,pack.events[event]];
        slots.forEach((s,i)=>{
          const item = runner.frames[t][s][h];
          row.push(item.before,item.after,pack.actions[item.output]);
          if (item.wrong && errors[i]===null) errors[i] = t+1;
        });
        assert.equal(csv[j++],row.join(","));
      });
      roles.forEach((a,i)=>assert.equal(errors[i],detail.first_errors[a][h]));
    }
    saved.tables.targeted[8] ^= 1;
    assert.throws(()=>live.readReplay(JSON.stringify(saved),data),/controller bytes/);
  }
  assert.equal(j,csv.length);
  console.log(rec.family,rec.pair,rec.seed,buyer,peer,j-1,"member ticks agreed");
}
const folders = process.argv.slice(2);
for (const folder of folders.length?folders:["parcel-129","phantom-32768"].map(k=>path.join(root,"examples/v11/paired",k)))
  check(folder);
