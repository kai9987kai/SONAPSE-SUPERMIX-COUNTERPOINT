"use strict";
// Independently project every device and every integer inspection rate.
// Node uses archived IDs, joint score draws and per-program scores directly.
const fs=require("node:fs"), path=require("node:path"), zlib=require("node:zlib");
const assert=require("node:assert/strict"),{createHash}=require("node:crypto");
const reader=require("../demo/paired-rateview.js");
const [run,folder,demo,file,out]=process.argv.slice(2);
if (!out) throw Error("expected run, reports, demo, sample bytes and audit filename");
const raw=(dir,name)=>fs.readFileSync(path.join(dir,name));
const json=(dir,name)=>JSON.parse(raw(dir,name));
const digest=b=>createHash("sha256").update(b).digest("hex");
function unpack(name,key) {
  const text=raw(demo,name).toString("utf8"), prefix="globalThis."+key+" = ";
  assert(text.startsWith(prefix) && text.endsWith(";\n"));
  return JSON.parse(text.slice(prefix.length,-2));
}
const stamp=digest(raw(run,"receipt.json")),proof=json(folder,"mixtures.json");
const d=unpack("paired-data.js","PairedStudy"), report=unpack("paired-rates.js","PairedRates");
const api=reader(d,report,Buffer.from(d.ids,"base64")),n=d.seeds,m=d.perFamily,rep=d.draws;
assert.equal(proof.samples,digest(zlib.gunzipSync(fs.readFileSync(file))));
assert.equal(stamp,report.receipt); assert.equal(stamp,proof.receipt);
assert.deepEqual(proof.groups,report.groups);
assert.equal(n,proof.seeds); assert.equal(m*4,proof.pairs); assert.equal(rep,proof.draws);
assert.throws(()=>reader(d,{...report,receipt:"invalid"}));
assert.throws(()=>reader(d,{...report,conditions:[]}));
assert.throws(()=>api.view(proof.conditions[0],101));
assert.equal(api.intervals([[[0,1],true,[1,1],true]]),"all rates");
assert.equal(api.intervals([[[1,2],false,[1,1],true]]),"above 50%");
assert.equal(api.intervals([[[2,5],true,[2,5],true]]),"only 40%");
assert.equal(api.intervals([]),"no rate");
const pins=json(run,"receipt.json").sha256;
for(const name of ["ids.bin","scores.json.gz","results.json","training.json","start.json"])
  assert.equal(digest(raw(run,name)),pins[name]);
const ids=raw(run,"ids.bin"),scores=JSON.parse(zlib.gunzipSync(raw(run,"scores.json.gz")));
const {arms,panels}=json(run,"training.json"),results=json(run,"results.json");
const cfg=json(run,"start.json").config;
assert.equal(cfg.seeds,n);assert.equal(cfg.draws,rep);assert.equal(cfg.pairs_per_family,m);
const source=zlib.gunzipSync(fs.readFileSync(file));
assert.equal(source.length,rep*112*8);
const draws=new Float64Array(rep*112);
for(let i=0;i<draws.length;++i) {
  draws[i]=Number(source.readBigInt64LE(i*8));
  assert(Number.isSafeInteger(draws[i]) && draws[i]>=0 && draws[i]<=n*m*4);
}
const all=["long","short","double","single"];
const worst=new Float64Array(rep);
const computed=[];
function expectedBand(column,other,mean) {
  let squares=0n;
  const deviation=new Float64Array(rep);
  for(let i=0;i<rep;++i) {
    const v=Math.abs(draws[i*112+column]-draws[i*112+other]-mean);
    deviation[i]=v;
    squares+=BigInt(v)*BigInt(v);
  }
  let scale=Math.max(1,Math.ceil(Math.sqrt(Number(squares)/rep)));
  while (BigInt(rep)*BigInt(scale)**2n<squares) ++scale;
  while (scale>1 && BigInt(rep)*BigInt(scale-1)**2n>=squares) --scale;
  for(let i=0;i<rep;++i) {
    const val=deviation[i]*1000000;
    const peak=Number.isSafeInteger(val)?Math.ceil(val/scale):Number((BigInt(deviation[i])*1000000n+BigInt(scale)-1n)/BigInt(scale));
    worst[i]=Math.max(worst[i],peak);
  }
  return scale;
}
for (const row of proof.conditions) {
  const {buyer,peer,length,panel,budget}=row;
  const idx=14*panels.indexOf(panel)+7*(budget-1),x=arms.indexOf(buyer),y=arms.indexOf(peer);
  const suites=[length,length==="single"?"short":"long"];
  const axes=suites.map((suite,t)=>{
    const cells=results[suite].cells;
    const sums=Array.from({length:24},(_,p)=>cells.reduce((s,c)=>s+scores[c][p].complete,0));
    const diff=new Int32Array(n),by=[0,0,0,0];
    let total=0;
    for(let i=0;i<n;++i) {
      const a=ids[i*28+idx+x], b=ids[i*28+idx+y];
      diff[i]=sums[a]-sums[b];
      total+=diff[i];
      for(let k=0;k<4;++k) by[k]+=scores[cells[k]][a].complete-scores[cells[k]][b].complete;
    }
    assert.deepEqual(by,row.family.map(v=>v[t]));
    assert.equal(total,row.centers[t]);
    const base=28*all.indexOf(suite)+idx;
    const scale=expectedBand(base+x,base+y,total);
    assert.equal(scale,row.scales[t]);
    return {total,scale,by,diff};
  });
  computed.push({row,axes});
}
const critical=worst.slice().sort()[Math.ceil(.95*rep)-1];
assert.equal(critical,proof.critical);
assert.equal(proof.covered,worst.filter(x=>x<=critical).length);
assert.equal(proof.covered,report.covered);
// Compute exactly the binomial acceptance boundary at 5%.
let w=19n**BigInt(n),cumulative=w,k=0;
const threshold=20n**BigInt(n-1);
while(cumulative<=threshold) {
  w=w*BigInt(n-k)/(19n*BigInt(k+1));
  cumulative+=w;++k;
}
assert.equal(k-1,report.loss_limit);
const inside=(sections,q)=>sections.some(([[a,b],left,[c,d],right])=>
  (left?q*b>=100*a:q*b>100*a)&&(right?q*d<=100*c:q*d<100*c));
const counts={};
let tested=0;
for (const {row,axes} of computed) {
  const [off,on]=axes;
  const bounds=axes.map(v=>v.total-Number((BigInt(v.scale)*BigInt(critical)+999999n)/1000000n));
  assert.deepEqual(row.lower,bounds);
  for (let q=0;q<=100;++q) {
    const p=100-q;
    let win=0,loss=0;
    for(let j=0;j<n;++j) {
      const margin=off.diff[j]*p+on.diff[j]*q;
      if(margin>0) ++win;
      if(margin<0) ++loss;
    }
    const basic=off.by.every((v,i)=>v*p+on.by[i]*q>0) && 10*(win+loss)>=n && win>=4*loss && loss<k;
    const low=bounds[0]*p+bounds[1]*q, accepted=basic && low>0;
    assert.equal(basic,inside(row.five,q));
    assert.equal(accepted,inside(row.band,q));
    for(const peer of [row.peer,"both"]) {
      const h=row.buyer+"-"+peer+"-"+q;
      counts[h]??=[0,0];
      counts[h][0]+=Number(basic);counts[h][1]+=Number(accepted);
    }
    assert.equal(api.view(row,q).lower,low/(n*m*400));
    const detail=api.details(row,q), each=off.by.map((v,i)=>v*p+on.by[i]*q);
    assert.equal(detail.five,basic); assert.equal(detail.band,accepted);
    assert.deepEqual([detail.wins,detail.losses,detail.ties],[win,loss,n-win-loss]);
    assert.equal(detail.gain,(off.total*p+on.total*q)/(n*m*400));
    assert.equal(detail.worst,Math.min(...each)/(n*m*100));
    const location=each.indexOf(Math.min(...each));
    assert.deepEqual(detail.weak,[row.length,row.length==="double"?"long":"short"].map(s=>results[s].cells[location]));
    const reasons=[];
    if (Math.min(...each)<=0) reasons.push("family gain");
    if (win+loss<Math.ceil(n/10)) reasons.push("change rate");
    if (win*5<4*(win+loss)) reasons.push("win share");
    if (loss>=k) reasons.push("loss bound");
    if (low<=0) reasons.push("lower band");
    assert.deepEqual(detail.failed,reasons);
    tested++;
  }
}
let detailRows=0;
for (const row of proof.groups.filter(g=>g.peer!=="both")) for (let q=0;q<=100;++q) {
  const lines=api.tableCSV(row,q).trim().split("\n");
  assert.equal(lines.length,9);
  const active=proof.conditions.filter(r=>r.buyer===row.buyer && r.peer===row.peer);
  for (const [i,test] of active.entries()) {
    const rec=api.details(test,q);
    assert.equal(lines[i+1],[test.buyer,test.peer,q,test.length==="single"?1:2,test.panel,test.budget,
      100*rec.gain,100*rec.lower,...rec.weak,100*rec.worst,rec.wins,rec.ties,rec.losses,rec.failed.join(" | ")].join(","));
    ++detailRows;
  }
}
assert.equal(detailRows,tested);
const rows=api.csv().trim().split("\n");
assert.equal(rows.length,1516);
let line=0;
for (const r of proof.groups) {
  for(let q=0;q<=100;++q) {
    const [f,b]=counts[r.buyer+"-"+r.peer+"-"+q];
    assert.equal(f,r.five_grid[q]);assert.equal(b,r.band_grid[q]);
    assert.equal(inside(r.five,q),f===r.conditions);assert.equal(inside(r.band,q),b===r.conditions);
    assert.equal(rows[++line],[r.buyer,r.peer,q,r.conditions,f,b].join(","));
  }
}
for(const r of proof.conditions) for(let q=0;q<=100;++q) {
  const view=api.view(r,q),[f,b]=counts[r.buyer+"-"+r.peer+"-"+q];
  assert.equal(view.five,f);assert.equal(view.band,b);
  assert.equal(view.both,counts[r.buyer+"-both-"+q][1]);
}
assert.equal(tested,8080);
const summary={format:"counterpoint.mixture.browser.v1",receipt:stamp,axes:computed.length*2,
  conditions:tested,devices:tested*n,draws:rep,covered:proof.covered,csv_rows:line,detail_rows:detailRows,
  checker:digest(fs.readFileSync(__filename)),proof:digest(raw(folder,"mixtures.json")),
  reader:digest(raw(path.join(__dirname,"../demo"),"paired-rateview.js")),
  data:digest(raw(demo,"paired-rates.js"))};
if(fs.existsSync(out)) assert.deepEqual(json(path.dirname(out),path.basename(out)),summary);
else fs.writeFileSync(out,JSON.stringify(summary,null,2)+"\n",{flag:"wx"});
console.log(JSON.stringify(summary));
