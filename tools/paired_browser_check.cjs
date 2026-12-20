"use strict";
// Validate the exact byte array and all paired views with the shipped reader.
const assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path"), zlib = require("node:zlib");
const {createHash} = require("node:crypto");
const root = path.resolve(__dirname,"..");
const reader = require("../demo/paired.js");
const [run,docs,demo,out] = process.argv.slice(2);
if (!out) throw Error("expected run folder, report folder, demo folder and output path");
const read = (p,name)=>fs.readFileSync(path.join(p,name));
const load = (p,name)=>JSON.parse(read(p,name));
const hash = b=>createHash("sha256").update(b).digest("hex");
const seal=load(run,"receipt.json").sha256;
for (const name of ["ids.bin","results.json","decisions.json","start.json","scores.json.gz"]) {
  assert.equal(hash(read(run,name)),seal[name]);
}
const data=read(demo,"paired-data.js"), report=load(docs,"effects.json");
const header="globalThis.PairedStudy = ", raw=data.toString("utf8");
assert(raw.startsWith(header) && raw.endsWith(";\n"));
const d=JSON.parse(raw.slice(header.length,-2));
const ui=reader(d);
const archive=load(run,"results.json"), cfg=load(run,"start.json").config;
const actual=JSON.parse(zlib.gunzipSync(read(run,"scores.json.gz")));
const ids=read(run,"ids.bin");
assert.equal(d.receipt,hash(read(run,"receipt.json")));
assert.equal(d.receipt,report.receipt);
assert.equal(hash(data),report.viewer);
assert.equal(d.first,cfg.first);
assert.equal(d.seeds,cfg.seeds);
assert.equal(d.perFamily,cfg.pairs_per_family);
assert.deepEqual(d.decisions,load(run,"decisions.json"));
assert.deepEqual(d.effects,report.effects);
assert.deepEqual(Buffer.from(ui.ids),ids);
for (const cell in actual) assert.deepEqual(d.scores[cell],actual[cell].map(x=>x.complete));
assert.throws(()=>reader({...d,ids:"AAAA"}));
assert.throws(()=>reader({...d,receipt:"bad"}));
let views=0, checks=0, lines=0, mixtures=0;
const csv=ui.effectCSV().trim().split("\n");
const exported=read(docs,"effects.csv").toString("ascii").trim().split("\n");
assert.equal(csv.length,exported.length);
assert.equal(csv[0],exported[0]);
for (let i=1; i<csv.length; i++) {
  const expected=exported[i].split(",");
  const given=csv[i].split(",");
  assert.equal(given.length,expected.length);
  given.forEach((v,k)=>{
    if (Number.isNaN(Number(v))) assert.equal(v,expected[k]);
    else assert.equal(Number(v),Number(expected[k]));
  });
}
const kinds=["win","tie","loss"];
for (const job of ["single","double"]) for (const panel of d.panels) for (const b of [1,2])
for (const a of d.options) for (const z of d.peers) {
  const r=ui.sample(job,panel,b,a,z), x=d.buyers.indexOf(a), y=d.buyers.indexOf(z);
  const checked=job==="single"?"short":"long";
  const names=[job,checked], key=a+"-"+z;
  for (const name of names) {
    assert.deepEqual(d.cells[name],archive[name].cells);
    assert.deepEqual(ui.score(name,panel,b,a,z),archive[name].panels[panel][b].contrasts[key]);
  }
  // Evaluate every slider position and the exact range for positive family gains.
  const families=names.map(name=>archive[name].cells.map(c=>archive[name].panels[panel][b].contrasts[key].by_cell[c]));
  for (let q=0; q<=100; ++q) {
    const row=ui.mix(job,panel,b,z,q).find(t=>t.buyer===a);
    const v=families[0].map((x,i)=>(x*(100-q)+families[1][i]*q)/100);
    assert(Math.abs(row.gain-v.reduce((s,x)=>s+x,0)/4)<1e-12);
    assert.equal(row.worst,Math.min(...v));
    const inRange=row.possible && (row.lower===null || q/100>row.lower) && (row.upper===null || q/100<row.upper);
    assert.equal(inRange,v.every(x=>x>0));
    mixtures++;
  }
  const vals=names.map(name=>Array.from({length:24},(_,k)=>
    archive[name].cells.reduce((n,c)=>n+actual[c][k].complete,0)));
  const offset=(2*d.panels.indexOf(panel)+b-1)*7;
  const counts=Array(9).fill(0);
  const full=views===0 || views===79;
  const rows=full?ui.seedCSV(r).trim().split("\n"):null;
  if (full) assert.equal(rows.length,d.seeds+1);
  for(let i=0; i<d.seeds; i++) {
    const l=ids[28*i+offset+x], u=ids[28*i+offset+y];
    const row=r.at(i), first=vals[0], last=vals[1];
    const v=1-Math.sign(first[l]-first[u]), w=1-Math.sign(last[l]-last[u]), id=3*v+w;
    assert(row.seed===d.first+i && row.id===id && row.x===l && row.y===u &&
      row.b0===first[l] && row.g0===first[u] && row.b1===last[l] && row.g1===last[u]);
    assert.equal(r.bins[id][counts[id]++],i);
    if (full) {
      assert.equal(rows[i+1],[row.seed,l,u,first[l],first[u],last[l],last[u],kinds[v],kinds[w]].join(","));
      lines++;
    }
    checks++;
  }
  assert.deepEqual(r.effect.movement.flat(),counts);
  assert.throws(()=>r.at(d.seeds));
  assert.throws(()=>r.at(-1));
  views++;
}
assert.equal(views,80);
assert.equal(csv.length,81);
// Reconstruct per-device signs across all settings from the original
// scores in a different order, including overlapping wins and losses.
const joint={}, sizes=["double","single","long","short"];
const totals=Object.fromEntries(sizes.map(name=>[name,Array.from({length:24},(_,k)=>
  archive[name].cells.reduce((n,c)=>n+actual[c][k].complete,0))]));
let deviceGaps=0,profileRows=0;
assert.throws(()=>ui.profiles("invalid","local"));
for (const a of d.options) for (const z of d.peers) {
  const profile=ui.profiles(a,z), key=a+"-"+z;
  assert.throws(()=>profile.at(d.seeds));
  assert.throws(()=>profile.at(-1));
  const x=d.buyers.indexOf(a),y=d.buyers.indexOf(z);
  const rows=a==="targeted" && z==="guarded"?profile.csv().trim().split("\n"):null;
  const labels=[];
  const count=joint[key]=[Array(6).fill(0),Array(6).fill(0)];
  for (let i=0; i<d.seeds; ++i) {
    const values=profile.at(i);
    assert.equal(values.length,16);
    for (let checked=0; checked<2; ++checked) {
      let lo=Infinity,hi=-Infinity;
      for (let n=0; n<8; ++n) {
        const j=n+8*checked, name=sizes[2*checked+n%2];
        const p=Math.floor(n/4),b=Math.floor(n/2)%2;
        if (i===0) {
          const f=profile.fields[n];
          assert.equal(f.panel,d.panels[p]);
          assert.equal(f.budget,b+1);
          assert.equal(checked?f.checked:f.length,name);
          labels.push([name,f.panel,b+1].join("_"));
        }
        const addr=28*i+14*p+7*b;
        const gap=totals[name][ids[addr+x]]-totals[name][ids[addr+y]];
        assert.equal(values[j],gap);
        lo=Math.min(lo,gap); hi=Math.max(hi,gap);
        deviceGaps++;
      }
      const id=hi>0?(lo<0?3:1):(lo<0?2:0);
      const {group,bins}=profile.columns[checked];
      assert.equal(group[i],id);
      assert.equal(bins[id][count[checked][id]++],i);
      if (lo>0) assert.equal(bins[4][count[checked][4]++],i);
      if (hi<0) assert.equal(bins[5][count[checked][5]++],i);
    }
    if (rows) {
      assert.equal(rows[1+i],[i+d.first,a,z,...values].join(","));
      profileRows++;
    }
  }
  if (rows) {
    assert.equal(rows.length,d.seeds+1);
    assert.equal(rows[0],["seed","buyer","peer",...labels].join(","));
  }
  assert.deepEqual(count,profile.columns.map(c=>c.bins.map(v=>v.length)));
}
const summary={format:"counterpoint.paired.browser.v2",receipt:d.receipt,deployments:ids.length,
  device_gaps:deviceGaps,profile_rows:profileRows,joint,
  seed_comparisons:checks,views,mixtures,seed_csv_rows:lines,reader:hash(read(root,"demo/paired.js")),
  checker:hash(fs.readFileSync(__filename)),data:hash(data)};
if (fs.existsSync(out)) assert.deepEqual(JSON.parse(fs.readFileSync(out)),summary);
else fs.writeFileSync(out,JSON.stringify(summary,null,2)+"\n",{flag:"wx"});
console.log(JSON.stringify(summary));
