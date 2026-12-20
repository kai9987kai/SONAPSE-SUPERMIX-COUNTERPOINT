"use strict";
// Compare every exported example and all paid words to the sealed follow-up.
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path");
const vm=require("node:vm"), {gunzipSync}=require("node:zlib"), {createHash}=require("node:crypto");
const [run,demo,out]=process.argv.slice(2);
if (!out) throw Error("Expected run folder, demo folder and report file");
const root=path.resolve(__dirname,"..");
const read=(dir,key)=>fs.readFileSync(path.join(dir,key));
const hash=b=>createHash("sha256").update(b).digest("hex");
const receipt=read(run,"receipt.json"), seal=JSON.parse(receipt).sha256;
function verified(key) {
  const bytes=read(run,key);
  assert.equal(hash(bytes),seal[key]);
  return bytes;
}
function load(file,name) {
  const text=read(demo,file).toString("utf8"), prefix="globalThis."+name+" = ";
  assert(text.startsWith(prefix) && text.endsWith(";\n"));
  return JSON.parse(text.slice(prefix.length,-2));
}
const engine=read(root,"demo/live-engine.js");
const live=vm.runInThisContext("(()=>{"+engine.toString("utf8")+"\nreturn LiveEngine;})()");
const reader=require("../demo/paired-replay.js");
const data=load("paired-data.js","PairedStudy");
const pack=load("paired-examples.js","PairedExamples");
const ui=reader(data,pack,live);
assert.equal(pack.receipt,hash(receipt));
assert.deepEqual(Buffer.from(pack.programs,"base64"),verified("tables.bin"));
const cfg=JSON.parse(verified("start.json")).config;
assert.equal(pack.first,cfg.first);
assert.equal(pack.perFamily,cfg.pairs_per_family);
assert.equal(pack.seeds,cfg.seeds);
assert.throws(()=>reader(data,{...pack,receipt:"-"},live));
assert.throws(()=>reader(data,{...pack,programs:"AA=="},live));
const clean=[[],[0],[1],[2],[3],[0,2],[0,3],[1,2],[1,3]];
assert.deepEqual(pack.access,clean.concat(clean.map(w=>w.concat([4]))));
assert.deepEqual(pack.probes,[[9],[10],[0,7,9]]);
assert.deepEqual(pack.actions,["WAIT","LEFT","RIGHT","UNKNOWN"]);
assert.deepEqual(pack.events,["SET_A0","SET_A1","SET_B0","SET_B1","ARM","CANCEL","SWAP",
  "FLIP_A","IDLE","QUERY_A","QUERY_B","QUERY_XOR","RESET"]);
const ids=verified("ids.bin");
assert.deepEqual(ids,Buffer.from(data.ids,"base64"));
let deployments=0,questions=0,examples=0,matrices=0,filled=0,replayed=0,projected=0;
for (let j=0; j<pack.answers.length; ++j) {
  const start=pack.first+j*pack.size;
  const zipped=verified("answers/"+start+".bin.gz");
  assert.deepEqual(Buffer.from(pack.answers[j],"base64"),zipped);
  const block=gunzipSync(zipped);
  for (let i=0; i<pack.size; ++i) for (let p=0; p<2; ++p) for (let a=0; a<7; ++a) {
    const at=26*((2*i+p)*7+a);
    const all=[];
    for (let b=1; b<=2; ++b) {
      const index=((start+i-data.first)*2+p)*14+(b-1)*7+a;
      const records=ui.inspect(block,start+i,data.panels[p],b,data.buyers[a],ids[index]);
      assert.equal(records.length,2*b);
      for (let k=0; k<records.length; ++k) {
        const q=records[k],v=at+6*k;
        if (q.s!==block[v] || q.e!==block[v+1] || q.h!==block[v+2] ||
            q.y!==block[v+3] || q.remaining!==block.readUInt16LE(v+4))
          throw Error("different paid prefix");
      }
      all.push(records);
      ++deployments;
    }
    assert.equal(all[0][1].remaining,all[1][1].remaining);
    questions+=4;
  }
}
function validateInputs(key,words) {
  const raw=gunzipSync(verified("inputs/"+key+".json.gz")).toString("utf8");
  let lo=1;
  for (let i=0;i<pack.perFamily;++i) {
    const hi=i===pack.perFamily-1?raw.length-1:raw.indexOf("},{",lo)+1;
    assert(hi>lo);
    if (words.has(i)) {
      const g=JSON.parse(raw.slice(lo,hi));
      assert.equal(g.index,i);
      assert.equal(g.cell,key);
      assert.deepEqual(g.words,words.get(i));
    }
    lo=hi+1;
  }
  assert.equal(lo,raw.length);
}
const m=data.perFamily;
for (const [f,entry] of Object.entries(pack.families)) {
  const match=entry.match;
  const status=new Uint8Array(24*m);
  const words={original:new Map(),checked:new Map()};
  for (const key of Object.keys(entry.examples)) {
    const item=ui.unpack(f,Number(key));
    assert.equal(match,item.match);
    words.original.set(Number(key),item.off);
    words.checked.set(Number(key),item.on);
    // Check the alignment of the event scrubber across each deleted segment.
    for (let t=0;t<item.off[0].length;t++) {
      const withChecks=ui.mapTick(item,t,true);
      assert.equal(ui.mapTick(item,withChecks,false),t);
      for (let h=0;h<2;h++) assert.equal(item.off[h][t],item.on[h][withChecks]);
    }
    examples++;
  }
  for (const [key,w] of [[f,words.original],[match,words.checked]]) {
    validateInputs(key,w);
    const cases=gunzipSync(verified("cases/"+key+".bin.gz"));
    assert.equal(cases.length,24*m*8);
    for (let index=0;index<status.length;index++) {
      const at=index*8;
      if (cases.readUInt16LE(at+2)===65535 && cases.readUInt16LE(at+6)===65535) {
        if (key===match) assert.equal(status[index],1);
        status[index]++;
      }
    }
    for (const [i,pair] of w) {
      for (let j=0;j<24;j+=2) {
        const trace=ui.play(pair,j,j+1);
        for (let member=0;member<2;member++) {
          const stream=trace.streams[member];
          for (let a=0;a<2;++a) {
            const miss=stream.findIndex(t=>t.steps[a].output!==t.steps[2].output);
            const at=((j+a)*m+i)*8+member*4;
            assert.equal(cases.readUInt16LE(at),stream.at(-1).steps[a].output);
            assert.equal(cases.readUInt16LE(at+2),miss<0?65535:miss);
            replayed++;
          }
        }
      }
    }
  }
  const selected=new Set();
  for (let x=0;x<24;x++) for (let y=0;y<24;y++) {
    const cells=ui.cells(f,x,y);
    const direct=Array.from({length:9},()=>[0,null]);
    for (let i=0;i<m;i++) {
      const q=direct[3*status[x*m+i]+status[y*m+i]];
      if (q[0]++===0) q[1]=i;
    }
    projected+=m;
    assert.deepEqual(cells,direct);
    for (let k=0;k<9;k++) if (cells[k][0]) {
      const item=ui.replay(f,x,y,k);
      assert.equal(item.i,cells[k][1]);
      selected.add(item.i);
      filled++;
      if (x===0 && y===0) {
        const csv=ui.csv(item,{panel:"pulse",budget:1,buyer:"targeted",peer:"guarded"},data.first);
        const rows=csv.trim().split("\n");
        assert(rows.every(line=>line.split(",").length===20));
        assert.equal(rows.length,1+2*(item.original.streams[0].length+item.checked.streams[0].length));
      }
    }
    matrices++;
  }
  assert.equal(selected.size,words.original.size);
  console.log(f,match,selected.size,"joint examples checked");
}
assert.equal(matrices,4608);
assert.equal(questions,56*data.seeds);
assert.equal(deployments,ids.length);
assert.equal(replayed,examples*96);
const doc={format:"counterpoint.paired.playback.v1",receipt:hash(receipt),examples,matrices,filled,
  projected,replayed,deployments,questions,checker:hash(fs.readFileSync(__filename)),
  reader:hash(read(root,"demo/paired-replay.js")),engine:hash(engine),
  export:hash(read(root,"tools/pooled_examples.py")),data:hash(read(demo,"paired-examples.js")),
  study:hash(read(demo,"paired-data.js"))};
if (fs.existsSync(out)) assert.deepEqual(JSON.parse(fs.readFileSync(out)),doc);
else fs.writeFileSync(out,JSON.stringify(doc,null,2)+"\n",{flag:"wx"});
console.log(JSON.stringify(doc));
