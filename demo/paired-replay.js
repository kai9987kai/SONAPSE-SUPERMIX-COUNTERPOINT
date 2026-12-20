"use strict";

// Offline reader. The same two CPT1 machines run both versions of the job.
function pairedPlayback(data,pack,engine) {
  function need(ok) { if (!ok) throw Error("The paired replay data failed a consistency check."); }
  const bytes=v=>Array.from(atob(v),x=>x.charCodeAt(0));
  need(pack.format==="counterpoint.paired.examples.v1" && pack.receipt===data.receipt &&
    pack.first===data.first && pack.seeds===data.seeds && pack.perFamily===data.perFamily &&
    pack.size===256 && pack.width===26 && pack.answers.length*pack.size===data.seeds &&
    pack.panels.join()===data.panels.join() && pack.buyers.join()===data.buyers.join());
  const tables=bytes(pack.programs);
  need(tables.length===24*476);
  const machines=Array.from({length:24},(_,k)=>engine.machine(tables.slice(476*k,476*(k+1))));
  const names=pack.events, actions=pack.actions;
  const isIndex=(n,bound)=>Number.isInteger(n) && n>=0 && n<bound;
  function inspect(block,seed,panel,budget,buyer,program) {
    const i=seed-pack.first, j=pack.panels.indexOf(panel), a=pack.buyers.indexOf(buyer);
    need(block.length===pack.size*14*pack.width && isIndex(i,pack.seeds) && j>=0 && a>=0 &&
      (budget===1 || budget===2) && isIndex(program,24));
    const offset=((i%pack.size)*14+j*7+a)*pack.width;
    need(block[offset+23+budget]===program);
    let last=840;
    const used=new Set();
    return Array.from({length:2*budget},(_,k)=>{
      const at=offset+6*k;
      const [s,e,h,y,lo,hi]=block.slice(at,at+6);
      const remaining=lo+256*hi, key=(s*9+e)*3+h;
      need(isIndex(s,18) && isIndex(e,9) && isIndex(h,3) && y>0 && y<=3 &&
        remaining>0 && remaining<=last && !used.has(key));
      used.add(key);
      last=remaining;
      return {s,e,h,y,remaining,before:pack.access[s].map(t=>names[t]).join(" "),
        command:names[e],after:pack.probes[h].map(t=>names[t]).join(" "),answer:actions[y]};
    });
  }

  function cells(f,x,y) {
    need(isIndex(x,24) && isIndex(y,24) && Object.hasOwn(pack.families,f));
    const {counts,match,examples}=pack.families[f];
    const rows=counts[x*24+y];
    need(rows.length===9 && rows.every(([n,i])=>isIndex(n,data.perFamily+1) &&
      (n ? isIndex(i,data.perFamily) && Object.hasOwn(examples,i) : i===null)));
    const sum=pred=>rows.reduce((z,r,k)=>z+(pred(Math.floor(k/3),k%3)?r[0]:0),0);
    need(sum(()=>true)===data.perFamily && sum(a=>a>0)===data.scores[f][x] &&
      sum((a,b)=>b>0)===data.scores[f][y] && sum(a=>a===2)===data.scores[match][x] &&
      sum((a,b)=>b===2)===data.scores[match][y]);
    return rows;
  }
  function unpack(f,i) {
    const {match,examples}=pack.families[f];
    const on=examples[i].map(bytes);
    need(on.length===2 && on[0].length===on[1].length && on[0].length<=279);
    const breaks=w=>w.flatMap((x,t)=>x===12?[t+1]:[]);
    const ends=breaks(on[0]);
    need(ends.join()===breaks(on[1]).join() && (ends.length===2 || ends.length===3));
    const [start,mid,stop]=ends.length===2?[0,...ends]:ends;
    need(start<mid && mid<stop && stop<on[0].length);
    for (const w of on) need(w.every(e=>isIndex(e,13)));
    const off=on.map(w=>w.slice(0,start).concat(w.slice(stop)));
    return {on,off,start,mid,stop,match};
  }
  function play(words,x,y) {
    const streams=words.map(w=>{
      const state=[0,0,0];
      return w.map(token=>{
        const steps=[x,y,0].map((p,k)=>{
          const step=machines[p](state[k],token);
          state[k]=step.after;
          return step;
        });
        return {token,steps};
      });
    });
    const misses=[0,1].map(k=>{
      const miss=streams.map(s=>s.findIndex(r=>r.steps[k].output!==r.steps[2].output)).filter(i=>i>=0);
      return miss.length?Math.min(...miss):null;
    });
    const bad=misses.filter(t=>t!==null);
    return {streams,misses,first:bad.length?Math.min(...bad):null};
  }
  function replay(f,x,y,k) {
    need(isIndex(k,9));
    const [count,i]=cells(f,x,y)[k];
    need(count);
    const {on,off,start,mid,stop,match}=unpack(f,i);
    const checked=play(on,x,y), original=play(off,x,y);
    const status=j=>{
      const before=original.misses[j]===null,after=checked.misses[j]===null;
      need(before || !after);
      return Number(before)+Number(after);
    };
    need(3*status(0)+status(1)===k);
    return {f,match,i,k,count,checked,original,start,mid,stop};
  }
  function mapTick(job,t,adding) {
    if (t<job.start) return t;
    const size=job.stop-job.start;
    return adding?t+size:Math.max(job.start,t-size);
  }
  function csv(job,view,seed) {
    const header="seed,panel,budget,buyer,peer,family,index_zero_based,inspections,history,tick,event";
    const lines=[header+",buyer_before,buyer_after,buyer_action,peer_before,peer_after,peer_action,reference_before,reference_after,reference_action"];
    for (const [n,trace,f] of [[0,job.original,job.f],[2,job.checked,job.match]]) {
      trace.streams.forEach((s,h)=>s.forEach(({token,steps},t)=>{
        const row=[seed,view.panel,view.budget,view.buyer,view.peer,f,job.i,n,h?"B":"A",t+1,names[token]];
        for (const p of steps) row.push(p.before,p.after,actions[p.output]);
        lines.push(row.join(","));
      }));
    }
    return lines.join("\n")+"\n";
  }
  return {inspect,cells,unpack,play,replay,mapTick,csv,names,actions};
}

if (typeof module!=="undefined" && module.exports) module.exports=pairedPlayback;

function pairedLab(data,params,updateLink) {
  const $=id=>document.getElementById(id);
  const cap=s=>s[0].toUpperCase()+s.slice(1);
  const fmt=x=>x.toLocaleString("en-US");
  const states=["Failed original","Lost at checks","Passed both"];
  const shell=$("pairedLab"), family=$("jobFamily");
  let ready,ui,view,row,job,block,blockKey,ticket=0,requested=params;
  let inspected=true,pos=0;
  function save(q) {
    if (!shell.open) return;
    q.set("inspect",job?.f || requested?.get("inspect") || "auto");
    if (job) {
      q.set("pattern",job.k);
      q.set("checks",inspected?2:0);
      q.set("tick",pos+1);
    }
  }
  function load() {
    if (!ready) {
      ready=new Promise((resolve,reject)=>{
        if (globalThis.PairedExamples) return resolve();
        const script=document.createElement("script");
        script.src="paired-examples.js";
        script.onload=resolve;
        script.onerror=()=>reject(Error("Keep paired-examples.js in the demo folder to inspect cases."));
        document.head.appendChild(script);
      }).then(()=>pairedPlayback(data,globalThis.PairedExamples,LiveEngine));
    }
    return ready;
  }
  function describe(trace) {
    return [view.buyer,view.peer].map((name,i)=>{
      const t=trace.misses[i];
      return cap(name)+(t===null?" passed":" missed at tick "+(t+1));
    }).join(" · ");
  }
  function show(t) {
    const trace=inspected?job.checked:job.original;
    const length=trace.streams[0].length;
    pos=Number.isInteger(t) && t>=0 && t<length?t:trace.first??length-1;
    $("frame").max=length;
    $("frame").value=pos+1;
    $("backTick").disabled=!pos;
    $("nextTick").disabled=pos+1===length;
    $("firstMiss").disabled=trace.first===null;
    $("jobOn").setAttribute("aria-pressed",String(inspected));
    $("jobOff").setAttribute("aria-pressed",String(!inspected));
    const step=pos<job.start?"Earlier job":inspected && pos<job.mid?"Check 1":
      inspected && pos<job.stop?"Check 2":"Final job";
    $("tickLabel").textContent=step+" · Tick "+(pos+1)+" / "+length;
    const header="<thead><tr><th>Input</th><th>"+cap(view.buyer)+"</th><th>"+cap(view.peer)+"</th><th>Reference</th></tr></thead>";
    const body=trace.streams.map((s,h)=>{
      const r=s[pos];
      const out=r.steps.map(p=>{
        const miss=p.output!==r.steps[2].output;
        return '<td class="'+(miss?"bad":"")+'">'+(miss?"× ":"")+ui.actions[p.output]+
          "<small>S"+p.before+" → S"+p.after+"</small></td>";
      }).join("");
      return "<tr><th>History "+(h?"B":"A")+"<small>"+ui.names[r.token]+"</small></th>"+out+"</tr>";
    }).join("");
    $("pairTrace").innerHTML=header+"<tbody>"+body+"</tbody>";
    $("jobSummary").textContent=describe(trace)+". Each history starts in S0. The symbols after each action show memory before and after the tick.";
    updateLink();
  }
  function choose(k,mode=true,t=-1) {
    job=ui.replay(family.value,row.x,row.y,k);
    inspected=mode;
    for (const button of $("caseGrid").querySelectorAll("button"))
      button.setAttribute("aria-pressed",String(Number(button.dataset.kind)===k));
    $("jobLabel").textContent=cap(job.f)+" / "+cap(job.match)+" · Pair "+fmt(job.i+1)+" of "+
      fmt(data.perFamily)+" · First of "+fmt(job.count)+" in this cell. No checks · "+
      describe(job.original)+". Two checks · "+describe(job.checked)+".";
    show(t);
  }
  function grid(request) {
    const rows=ui.cells(family.value,row.x,row.y);
    const a=cap(view.buyer),b=cap(view.peer);
    $("jobHint").textContent="All "+fmt(data.perFamily)+" matched pairs in this family. Read "+a+" down the rows and "+b+" across the columns.";
    const header="<thead><tr><th>"+a+" ↓</th>"+states.map(s=>'<th scope="col">'+s+"</th>").join("")+"</tr></thead>";
    $("caseGrid").innerHTML=header+"<tbody>"+states.map((s,j)=>{
      const buttons=states.map((z,l)=>{
        const k=j*3+l, count=rows[k][0];
        const label=a+" "+s+", "+b+" "+z+", "+fmt(count)+(count===1?" pair":" pairs");
        return '<td><button type="button" aria-label="'+label+'" data-kind="'+k+'" '+
          (count?"":"disabled")+">"+fmt(count)+"</button></td>";
      });
      return '<tr><th scope="row">'+s+"</th>"+buttons.join("")+"</tr>";
    }).join("")+"</tbody>";
    const k=request?.has("pattern")?Number(request.get("pattern")):-1;
    choose(Number.isInteger(k) && rows[k]?.[0]?k:[7,5,3,1,6,2,4,8,0].find(i=>rows[i][0]),
      request?.get("checks")!=="0",Number(request?.get("tick"))-1);
  }
  async function purchases(id) {
    const pack=globalThis.PairedExamples;
    const key=Math.floor((row.seed-data.first)/pack.size);
    const dest=$("purchases");
    dest.textContent="Reading this block of answers…";
    try {
      if (blockKey!==key) {
        if (!globalThis.DecompressionStream) throw Error("Use a browser with gzip support to read the log.");
        const bytes=Uint8Array.from(atob(pack.answers[key]),c=>c.charCodeAt(0));
        const input=new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
        const decoded=new Uint8Array(await new Response(input).arrayBuffer());
        if (ticket!==id) return;
        block=decoded;
        blockKey=key;
      }
      dest.replaceChildren();
      for (const [name,p] of [[view.buyer,row.x],[view.peer,row.y]]) {
        const list=document.createElement("article");
        const title=document.createElement("b");
        title.textContent=cap(name)+" · Program "+p;
        list.append(title);
        const steps=document.createElement("ol");
        for (const q of ui.inspect(block,row.seed,view.panel,view.budget,name,p)) {
          const item=document.createElement("li"), action=document.createElement("b");
          action.textContent=q.command;
          const line=document.createElement("span");
          line.textContent=q.answer+" · "+fmt(q.remaining)+" left";
          item.append(q.before+" ",action," "+q.after,line);
          steps.append(item);
        }
        list.append(steps);
        dest.append(list);
      }
    } catch (e) { if (ticket===id) dest.textContent=e.message; }
  }
  async function refresh(current,device) {
    const id=++ticket;
    view=current; row=device;
    if (!shell.open) return;
    const last=family.value;
    job=null;
    $("labStatus").textContent="Reading the local examples…";
    $("labPanel").hidden=true;
    try {
      ui=await load();
      if (ticket!==id || !shell.open) return;
      const names=data.cells[view.length];
      family.replaceChildren();
      for (const f of names) family.add(new Option(cap(f)+" / "+cap(globalThis.PairedExamples.families[f].match),f));
      const wanted=requested?.get("inspect") || last;
      if (names.includes(wanted)) family.value=wanted;
      const fromLink=requested?.has("inspect");
      grid(requested);
      requested=null;
      $("labPanel").hidden=false;
      $("labStatus").textContent="Device "+row.seed+" · "+cap(view.panel)+" · "+view.budget+
        (view.budget===1?" replay":" replays")+" · The same controllers run both jobs.";
      await purchases(id);
      if (fromLink && id===ticket && shell.open)
        $("jobMode").scrollIntoView({block:"center"});
    } catch (e) { if (id===ticket) $("labStatus").textContent=e.message; }
  }
  family.onchange=()=>grid(null);
  $("caseGrid").onclick=e=>{
    const button=e.target.closest("button");
    if (button && !button.disabled) choose(Number(button.dataset.kind));
  };
  $("jobOff").onclick=()=>{ if (inspected) { inspected=false; show(ui.mapTick(job,pos,false)); } };
  $("jobOn").onclick=()=>{ if (!inspected) { inspected=true; show(ui.mapTick(job,pos,true)); } };
  $("frame").oninput=()=>show(Number($("frame").value)-1);
  $("firstMiss").onclick=()=>show(-1);
  $("backTick").onclick=()=>show(pos-1);
  $("nextTick").onclick=()=>show(pos+1);
  $("traceExport").onclick=()=>{
    const raw=ui.csv(job,view,row.seed);
    const url=URL.createObjectURL(new Blob([raw],{type:"text/csv;charset=utf-8"}));
    const a=document.createElement("a");
    a.href=url;
    a.download=["trace",row.seed,view.panel,view.budget,view.buyer,view.peer,job.f,job.i+1].join("-")+".csv";
    a.click();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  };
  shell.ontoggle=()=>{
    if (shell.open && row && !job) refresh(view,row);
    if (row) updateLink();
  };
  if (params.has("inspect")) shell.open=true;
  return {save,refresh:(current,device)=>{
    if (!shell.open) job=null;
    return refresh(current,device);
  }};
}
