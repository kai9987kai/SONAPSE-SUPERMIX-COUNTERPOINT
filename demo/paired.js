"use strict";
// The programs never change between the two views of each job.
function pairedReader(data) {
  const need=(ok,reason)=>{ if (!ok) throw Error(reason); };
  need(data.format==="counterpoint.paired.viewer.v1" && /^[0-9a-f]{64}$/.test(data.receipt),"Wrong study");
  const raw=atob(data.ids), ids=new Uint8Array(raw.length);
  need(ids.length===data.seeds*28 && data.buyers.length===7,"Wrong number of deployments");
  for (let i=0; i<raw.length; ++i) {
    ids[i]=raw.charCodeAt(i);
    need(ids[i]<24,"Unknown controller");
  }
  const sums={};
  for (const [name,cells] of Object.entries(data.cells)) {
    const scores=cells.map(k=>data.scores[k]);
    need(scores.length===4 && scores.every(row=>row.length===24 && row[0]===data.perFamily),"Missing family");
    sums[name]=Array.from({length:24},(_,i)=>scores.reduce((n,r)=>n+r[i],0));
  }
  for (const [a,b] of [["long","double"],["short","single"]]) {
    need(sums[a].every((v,k)=>v<=sums[b][k]),"Inspection cannot restore a failed job");
  }
  function score(s,p,b,a,z) {
    return data.contrasts[s][p+b][a+"-"+z];
  }
  function mix(length,panel,budget,peer,rate) {
    need(Number.isInteger(rate) && rate>=0 && rate<=100,"Invalid inspection share");
    const withChecks=length==="double"?"long":"short";
    return data.options.map(buyer=>{
      const unchecked=score(length,panel,budget,buyer,peer),checked=score(withChecks,panel,budget,buyer,peer);
      const gains=[];
      let lower=null, upper=null, possible=true;
      for (let i=0; i<4; ++i) {
        const a=unchecked.by_cell[data.cells[length][i]],b=checked.by_cell[data.cells[withChecks][i]];
        gains.push(((100-rate)*a+rate*b)/100);
        if (a<=0 && b<=0) possible=false;
        else if (a<=0) lower=Math.max(lower??0,-a/(b-a));
        else if (b<=0) upper=Math.min(upper??1,a/(a-b));
      }
      if (lower!==null && upper!==null && lower>=upper) possible=false;
      const gain=((100-rate)*unchecked.gain+rate*checked.gain)/100;
      need(Math.abs(gain-gains.reduce((a,b)=>a+b,0)/4)<1e-12,"Unmatched family mixture");
      return {buyer,lower,upper,possible,gain,worst:Math.min(...gains)};
    });
  }

  function sample(length,panel,budget,buyer,peer) {
    const effect=data.effects.find(r=>r.original===length && r.panel===panel && r.budget===budget &&
                                    r.buyer===buyer && r.peer===peer);
    need(effect,"Unknown paired condition");
    const on=effect.inspected, off=effect.original;
    const a=data.buyers.indexOf(buyer), z=data.buyers.indexOf(peer);
    const offset=(data.panels.indexOf(panel)*2+budget-1)*7;
    const before=sums[off],after=sums[on];
    const bins=Array.from({length:9},()=>[]);
    const locate=(x,y)=>3*(1-Math.sign(x))+(1-Math.sign(y));
    const at=i=>{
      need(Number.isInteger(i) && i>=0 && i<data.seeds,"Choose a seed from this study");
      const p=offset+28*i, x=ids[p+a], y=ids[p+z];
      const b0=before[x],g0=before[y],b1=after[x],g1=after[y];
      return {seed:i+data.first,x,y,b0,g0,b1,g1,id:locate(b0-g0,b1-g1)};
    };
    let no=0, yes=0, changed=0;
    for (let i=0; i<data.seeds; ++i) {
      const j=i*28+offset,x=ids[j+a],y=ids[j+z];
      const n=before[x]-before[y],m=after[x]-after[y];
      bins[locate(n,m)].push(i);
      no+=n; yes+=m; changed+=Number(x!==y);
    }
    const denom=data.seeds*data.perFamily*4;
    const original=score(off,panel,budget,buyer,peer), inspected=score(on,panel,budget,buyer,peer);
    need(effect.without===no/denom && effect.with_checks===yes/denom && effect.effect===(yes-no)/denom &&
         effect.different_programs===changed && original.gain===effect.without && inspected.gain===effect.with_checks &&
         effect.movement.flat().every((n,k)=>n===bins[k].length),"Inconsistent paired totals");
    return {at,bins,effect,original,inspected};
  }
  const names=["win","tie","loss"];
  function seedCSV(record) {
    const rows=["seed,buyer_program,peer_program,original_buyer,original_peer,inspected_buyer,inspected_peer,original_result,inspected_result"];
    for (let i=0; i<data.seeds; ++i) {
      const {seed,x,y,b0,g0,b1,g1,id}=record.at(i);
      rows.push([seed,x,y,b0,g0,b1,g1,names[Math.floor(id/3)],names[id%3]].join(","));
    }
    return rows.join("\n")+"\n";
  }
  function effectCSV() {
    const changes=names.flatMap(x=>names.map(y=>x+"_to_"+y));
    const keys=Object.keys(data.effects[0]).filter(k=>k!=="movement");
    const rows=[[...keys,...changes].join(",")];
    for (const r of data.effects) rows.push([...keys.map(k=>r[k]),...r.movement.flat()].join(","));
    return rows.join("\n")+"\n";
  }
  // Each column uses the same device in all eight comparisons.
  function profiles(buyer,peer) {
    need(data.options.includes(buyer) && data.peers.includes(peer),"Unknown buyer or comparator");
    const a=data.buyers.indexOf(buyer),z=data.buyers.indexOf(peer);
    const fields=[];
    for (const panel of data.panels) for (const budget of [1,2]) for (const length of ["double","single"]) {
      fields.push({panel,budget,length,checked:length==="double"?"long":"short"});
    }
    const columns=Array.from({length:2},()=>({
      bins:Array.from({length:6},()=>[]),group:new Uint8Array(data.seeds)
    }));
    const values=new Int32Array(16*data.seeds);
    for (let i=0; i<data.seeds; ++i) {
      for (let checked=0; checked<2; ++checked) {
        const col=columns[checked];
        let wins=0, losses=0;
        for (let j=0; j<8; ++j) {
          const v=sums[checked?fields[j].checked:fields[j].length];
          const offset=28*i+7*(j>>1);
          const gain=v[ids[offset+a]]-v[ids[offset+z]];
          values[16*i+checked*8+j]=gain;
          wins+=Number(gain>0);
          losses+=Number(gain<0);
        }
        const group=(wins?1:0)+(losses?2:0);
        col.group[i]=group;
        col.bins[group].push(i);
        if (wins===8) col.bins[4].push(i);
        if (losses===8) col.bins[5].push(i);
      }
    }
    function at(i) {
      need(Number.isInteger(i) && i>=0 && i<data.seeds,"Invalid device");
      return values.subarray(16*i,16*i+16);
    }
    function csv() {
      const keys=["length","checked"].flatMap(k=>fields.map(f=>[f[k],f.panel,f.budget].join("_")));
      const rows=[["seed","buyer","peer",...keys].join(",")];
      for (let i=0; i<data.seeds; ++i) rows.push([i+data.first,buyer,peer,...at(i)].join(","));
      return rows.join("\n")+"\n";
    }
    return {buyer,peer,fields,columns,at,csv};
  }
  return {sample,score,mix,seedCSV,effectCSV,profiles,ids};
}

function openPaired(data) {
  const ui=pairedReader(data);
  const ranges=typeof pairedRanges==="function" && globalThis.PairedRates ?
    pairedRanges(data,globalThis.PairedRates,ui.ids) : null;
  const $=id=>document.getElementById(id);
  const fmt=v=>v.toLocaleString("en-US");
  const cap=k=>k[0].toUpperCase()+k.slice(1);
  const signed=(v,d=3)=>(v<0?"−":v>0?"+":"")+(Math.abs(v)*100).toFixed(d);
  const pct=n=>(100*n).toFixed(2)+"%";
  const labels=["Win","Tie","Loss"];
  const title={single:"One job",double:"Two jobs",short:"One job",long:"Two jobs"};
  const messages={
    pooled:"Pooled shares risk across public menus and forecasts jobs with no inspections.",
    targeted:"Targeted anticipates two write checks on every job.",
    standard:"Standard uses the main study’s original forecast with no inspections.",
    mean:"Mean optimizes expected accuracy on inspected jobs without the population constraints.",
    balanced:"Balanced uses the earlier V10 purchases."
  };
  const reasons={family:"family gains",crossed:"crossed interval",coverage:"10% change rate",
                 share:"80% win share",win_lower:"win lower bound",loss_upper:"loss upper bound"};
  const params=new URLSearchParams(location.search);
  const controls=["buyer","peer","panel","length","budget"];
  for (const [id,options] of [["buyer",data.options],["peer",data.peers],["panel",data.panels]]) {
    for (const name of options) $(id).add(new Option(cap(name),name));
  }
  for (const name of controls) if (Array.from($(name).options).some(o=>o.value===params.get(name)))
    $(name).value=params.get(name);
  $("hold").checked=params.get("pin")==="1";
  const rate=Number(params.get("rate"));
  if (params.has("rate") && Number.isInteger(rate) && rate>=0 && rate<=100) {
    $("rate").value=rate;
    $("mixture").open=true;
  }
  const top=data.first+data.seeds-1;
  $("seed").min=data.first; $("seed").max=top;
  $("scope").textContent=`${data.first===31001?"Development · ":""}${fmt(data.seeds)} fresh devices · ${fmt(8*data.perFamily)} matched job pairs`;
  $("design").textContent=`Each side uses ${fmt(4*data.perFamily)} pairs for the selected job length. The pointwise 95% intervals use ${fmt(data.draws)} shared draws over devices and complete job pairs within each family. The two versions of each job always travel together.`;
  $("source").textContent="Follow-up receipt · SHA-256 "+data.receipt;
  $("headline").innerHTML=[["original","pooled","Without inspections"],["inspected","targeted","Two inspections"]].map(([id,b,text])=>{
    const r=data.decisions[id];
    return `<article class="matrix"><div class="band"><h2>${text}</h2>
      <strong class="tally">${r.guarded.passed}/8</strong></div>
      <p>${cap(b)} against Guarded · ${r.local.passed}/8 against Local</p>
      <button type="button" data-buyer="${b}">Compare ${cap(b)} on both ↘</button></article>`;
  }).join("");
  let chosen=null, record=null, current=null;
  const lab=typeof pairedLab==="function" ? pairedLab(data,params,updateLink) : null;
  if (!lab) $("pairedLab").hidden=true;
  const read=()=>Object.fromEntries(controls.map(k=>[k,k==="budget"?Number($(k).value):$(k).value]));
  function grid(inspected) {
    const {panel,budget,buyer,peer,length}=current;
    const suites=inspected?["long","short"]:["double","single"];
    let passed=0;
    let html="<span></span>"+["Pulse · 1","Pulse · 2","Blackout · 1","Blackout · 2"].map(x=>`<small>${x}</small>`).join("");
    for (const s of suites) {
      const base=(s==="long"||s==="double")?"double":"single";
      html+=`<b>${title[s]}</b>`;
      for (const p of data.panels) for (const b of [1,2]) {
        const r=ui.score(s,p,b,buyer,peer);
        const pass=r.gate.consistent;
        passed+=Number(pass);
        const selected=length===base && panel===p && b===budget;
        const label=`${title[s]}, ${inspected?"two checks":"no checks"}, ${cap(p)}, ${b} ${b===1?"replay":"replays"}, ${pass?"passed":"missed"}, ${signed(r.gain)} percentage points`;
        html+=`<button type="button" class="cell ${pass?"yes":"no"}" data-panel="${p}" data-length="${base}"
          data-budget="${b}" aria-pressed="${selected}" aria-label="${label}" title="${label}">
          <span>${pass?"✓":"×"}</span> ${signed(r.gain,2)}</button>`;
      }
    }
    return `<div class="matrix"><div class="band"><h3>${inspected?"Two inspections":"Without inspections"}</h3>
      <strong class="tally">${passed}/8</strong></div><div class="grid">${html}</div></div>`;
  }

  function outcome(r,inspected) {
    const passed=r.gate.consistent;
    const {buyer,peer}=current;
    const failures=r.failed.split(" ").filter(Boolean).map(x=>reasons[x]).join(", ");
    return `<div class="${inspected?"":"estimate"}">
      <div class="band"><h3>${inspected?"Two inspections":"Without inspections"}</h3>
      <span class="pill ${passed?"yes":"no"}">${passed?"✓ Passed":"× Missed"}</span></div>
      <div class="gain">${signed(r.gain)} <small>pp</small></div>
      <p>95% interval ${signed(r.crossed95[0])} to ${signed(r.crossed95[1])} pp</p>
      <div class="pairScores"><div><span>${cap(buyer)}</span>${pct(r.targeted)}</div><div><span>${cap(peer)}</span>${pct(r.baseline)}</div></div>
      <p>${fmt(r.wins)} wins · ${fmt(r.ties)} ties · ${fmt(r.losses)} losses</p>
      <p>${pct(r.gate.informative/data.seeds)} changed · ${r.gate.win_share===null?"No changes":pct(r.gate.win_share)+" wins among changes"}</p>
      <p class="${passed?"pass-text":"miss"}">${passed?"All six requirements passed.":"Missed "+failures+"."}</p></div>`;
  }

  function updateLink() {
    const q=new URLSearchParams({...current,seed:data.first+chosen});
    if ($("hold").checked) q.set("pin","1");
    if ($("mixture").open) q.set("rate",$("rate").value);
    if ($("profiles").open) q.set("profile","1");
    if (lab) lab.save(q);
    if (typeof MatchedLive!=="undefined") {
      const selected={...current,seed:data.first+chosen};
      $("startMatchedLive").href=MatchedLive.href(selected);
      $("startMatchedLive").hidden=false;
      const tickLink=$("liveAtTick");
      tickLink.hidden=!q.has("pattern") || !q.has("tick");
      if (!tickLink.hidden) tickLink.href=MatchedLive.href(selected,q);
    }
    const url=new URL(location.href);
    url.search=q.toString();
    try { history.replaceState(null,"",url); } catch (_) { /* file URL in a restricted viewer */ }
    return url.href;
  }

  function choose(i) {
    const row=record.at(i), {buyer,peer}=current;
    chosen=i;
    const bucket=record.bins[row.id], at=bucket.indexOf(i);
    const a=labels[Math.floor(row.id/3)],b=labels[row.id%3];
    $("seed").value=row.seed;
    $("selection").innerHTML=`<b>${a} → ${b}</b> · ${fmt(at+1)} of ${fmt(bucket.length)} devices`;
    $("next").disabled=$("previous").disabled=bucket.length<2;
    for (const btn of $("matrix").querySelectorAll("button"))
      btn.setAttribute("aria-pressed",String(Number(btn.dataset.bin)===row.id));
    const seedLine=(name,x,y,z)=>`<tr><td>${cap(name)} <small>Program ${x}${x===0?" · exact":""}</small></td>
      <td>${fmt(y)}</td><td>${fmt(z)}</td></tr>`;
    const f=k=>(k>0?"+":"")+fmt(k);
    $("seedScores").innerHTML=`<thead><tr><th>Buyer</th><th>No checks</th><th>Two checks</th></tr></thead>
      <tbody>${seedLine(buyer,row.x,row.b0,row.b1)}${seedLine(peer,row.y,row.g0,row.g1)}
      <tr><td>Gap</td><td>${f(row.b0-row.g0)}</td><td>${f(row.b1-row.g1)}</td></tr></tbody>`;
    showProfile();
    if (lab) lab.refresh(current,row);
    updateLink();
  }
  let profile=null;
  const groups=["Always tied","Won, never lost","Lost, never won","Won and lost"];
  function showProfile() {
    if (!$("profiles").open || !current || chosen===null) return;
    const {buyer,peer,panel,budget,length}=current;
    if (!profile || profile.buyer!==buyer || profile.peer!==peer) profile=ui.profiles(buyer,peer);
    const {columns,fields}=profile, gaps=profile.at(chosen);
    $("profileHead").textContent=cap(buyer)+" vs "+cap(peer)+" · "+fmt(data.seeds)+" devices";
    $("profileSeed").textContent="Device "+(chosen+data.first);
    const tableHead=name=>`<thead><tr><th>${name}</th><th>No checks</th><th>Two checks</th></tr></thead>`;
    $("profileTotals").innerHTML=tableHead("Outcome")+"<tbody>"+groups.map((label,j)=>
      `<tr><th scope="row">${label}</th>`+columns.map(({bins,group},k)=>{
        const n=bins[j].length;
        return `<td><button type="button" data-side="${k}" data-group="${j}" aria-pressed="${group[chosen]===j}"
          aria-label="${label}, ${k?"two checks":"no checks"}, ${fmt(n)} devices" ${n?"":"disabled"}>${fmt(n)}</button></td>`;
      }).join("")+"</tr>").join("")+"</tbody>";
    $("profileAll").textContent=`Of those with wins and no losses, ${fmt(columns[0].bins[4].length)} won all eight without inspections and ${fmt(columns[1].bins[4].length)} with both inspections. An 8/8 consistency result describes the group.`;
    const gap=v=>`<td class="${v>0?"pass-text":v<0?"low-text":""}">${v<0?"−":v>0?"+":""}${fmt(Math.abs(v))}</td>`;
    $("profileGaps").innerHTML=tableHead("Schedule · replays · jobs")+"<tbody>"+fields.map((f,j)=>{
      const active=panel===f.panel && budget===f.budget && length===f.length;
      return `<tr class="${active?"chosen":""}"><th scope="row"><button type="button" data-field="${j}" aria-pressed="${active}">${cap(f.panel)} · ${f.budget} · ${f.length==="double"?2:1}</button></th>${gap(gaps[j])}${gap(gaps[j+8])}</tr>`;
    }).join("")+"</tbody>";
  }
  $("profiles").open=params.get("profile")==="1";
  $("profiles").ontoggle=()=>{ if (current) { showProfile(); updateLink(); } };
  $("profileTotals").onclick=e=>{
    const b=e.target.closest("button");
    if (!b || b.disabled) return;
    const {side,group}=b.dataset;
    const list=profile.columns[side].bins[group];
    choose(list[(list.indexOf(chosen)+1)%list.length]);
    $("profileTotals").querySelector(`[data-side="${side}"][data-group="${group}"]`).focus({preventScroll:true});
  };
  $("profileGaps").onclick=e=>{
    const b=e.target.closest("button");
    if (!b) return;
    const j=b.dataset.field;
    for (const k of ["panel","length","budget"]) $(k).value=profile.fields[j][k];
    render(true);
    $("profileGaps").querySelector(`[data-field="${j}"]`).focus({preventScroll:true});
  };
  $("profileCSV").onclick=()=>download(profile.csv(),"gaps-"+current.buyer+"-"+current.peer);
  function move(step) {
    const bucket=record.bins[record.at(chosen).id];
    choose(bucket[(bucket.indexOf(chosen)+step+bucket.length)%bucket.length]);
  }
  function mix() {
    const {length,panel,budget,buyer,peer}=current;
    const percent=Number($("rate").value);
    $("mixOutput").textContent=percent+"%";
    if (ranges) {
      ranges.render(current,percent);
      $("allRates").hidden=false;
    }
    $("mixContext").textContent=`Gains against ${cap(peer)} in percentage points for ${title[length].toLowerCase()} on ${cap(panel)} at ${budget} ${budget===1?"replay":"replays"}. The remaining ${100-percent}% of jobs have no checks.`;
    const range=r=>{
      if (!r.possible) return "No rate";
      const v=x=>(x*100).toFixed(2)+"%";
      if (r.lower!==null && r.upper!==null) return `Above ${v(r.lower)} and below ${v(r.upper)}`;
      if (r.lower!==null) return "Above "+v(r.lower);
      if (r.upper!==null) return "Below "+v(r.upper);
      return "Every rate";
    };
    const rows=ui.mix(length,panel,budget,peer,percent);
    $("mixtureTable").innerHTML=`<thead><tr><th>Buyer</th><th>Mean gain</th><th>Smallest gain</th><th>All four positive</th></tr></thead>
      <tbody>${rows.map(r=>`<tr class="${r.buyer===buyer?"chosen":""}"><td>${cap(r.buyer)}</td><td>${signed(r.gain)}</td>
      <td>${signed(r.worst)}</td><td>${range(r)}</td></tr>`).join("")}</tbody>`;
  }
  function render(preserve) {
    current=read();
    const {length,panel,budget,buyer,peer}=current;
    record=ui.sample(length,panel,budget,buyer,peer);
    const {effect:e,original:off,inspected:on}=record;
    mix();
    $("buyerInfo").textContent=messages[buyer]+" The two grids compare "+cap(buyer)+" with "+cap(peer)+".";
    $("overview").innerHTML=grid(false)+grid(true);
    $("comparison").innerHTML=outcome(off,false)+outcome(on,true);
    $("effect").textContent=`Change in the gap · ${signed(e.effect)} pp`;
    $("penalty").textContent=`The checks cost ${cap(buyer)} ${(100*e.buyer_penalty).toFixed(3)} pp and ${cap(peer)} ${(100*e.peer_penalty).toFixed(3)} pp. The 95% interval for the change is ${signed(e.low)} to ${signed(e.high)} pp.`;
    const cells=data.cells[e.original], matched=data.cells[e.inspected];
    $("families").innerHTML=`<thead><tr><th>Original family</th><th>Gain</th><th>Inspected family</th><th>Gain</th></tr></thead><tbody>${
      cells.map((c,k)=>`<tr><td>${cap(c)}</td><td>${signed(off.by_cell[c])} pp</td><td>${cap(matched[k])}</td><td>${signed(on.by_cell[matched[k]])} pp</td></tr>`).join("")
    }</tbody>`;
    $("criteria").textContent=`The gain must be positive in each family and at the low end of the crossed interval. At least ${fmt(Math.ceil(data.seeds/10))} devices must change, with wins on at least 80% of changes. The one-sided 95% win lower bound must exceed 50% and the overall loss upper bound must be at most 5%.`;
    $("strict").textContent=`The strict criterion needs the same positive family and interval results plus ${fmt(Math.ceil(.8*data.seeds))} outright wins. It ${off.gate.strict?"passed":"failed"} without inspections and ${on.gate.strict?"passed":"failed"} with both.`;
    $("matrix").innerHTML=`<thead><tr><th>Original ↓</th>${labels.map(v=>`<th scope="col">→ ${v}</th>`).join("")}</tr></thead>
      <tbody>${e.movement.map((line,r)=>`<tr><th scope="row">${labels[r]}</th>${line.map((v,c)=>`<td>
        <button type="button" data-bin="${r*3+c}" class="${c<r?"rise":c>r?"fall":""}"
        aria-label="${labels[r]} to ${labels[c]}, ${fmt(v)} seeds" ${v?"":"disabled"}>${fmt(v)}</button></td>`).join("")}</tr>`).join("")}</tbody>`;
    $("differences").textContent=`The buyers deployed different programs on ${fmt(e.different_programs)} of ${fmt(data.seeds)} devices. The gap grew on ${fmt(e.improved_gap)}, shrank on ${fmt(e.reduced_gap)} and held steady on ${fmt(e.unchanged_gap)}. A change in size can leave the winner unchanged.`;
    if (preserve && Number.isInteger(chosen) && chosen>=0 && chosen<data.seeds) choose(chosen);
    else choose(record.bins[[6,3,2,5,1,7,0,8,4].find(k=>record.bins[k].length>0)][0]);
  }

  function download(text,name) {
    const url=URL.createObjectURL(new Blob([text],{type:"text/csv;charset=utf-8"}));
    const a=document.createElement("a");
    a.href=url; a.download="paired-"+name+".csv"; a.click();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  if (ranges) {
    $("rateCSV").onclick=()=>download(ranges.csv(),"inspection-rates");
    $("rateRowsCSV").onclick=()=>{
      const percent=Number($("rate").value);
      download(ranges.tableCSV(current,percent),current.buyer+"-"+current.peer+"-"+percent+"pct");
    };
    $("rangeRows").onclick=e=>{
      const b=e.target.closest("button");
      if (!b) return;
      for (const k of ["length","panel","budget"]) $(k).value=b.dataset[k];
      render(true);
      $("rangeRows").querySelector('[aria-pressed="true"]').focus({preventScroll:true});
    };
  }
  $("export").onclick=()=>download(ui.effectCSV(),"conditions");
  $("download").onclick=()=>download(ui.seedCSV(record),controls.map(k=>current[k]).join("-"));
  $("copy").onclick=async()=>{
    const url=updateLink();
    try {
      await navigator.clipboard.writeText(url);
      $("notice").textContent="Link copied"; $("notice").hidden=false;
      setTimeout(()=>{$("notice").hidden=true;},2000);
    } catch (_) { window.prompt("Copy this link",url); }
  };
  $("headline").onclick=e=>{
    const b=e.target.closest("button");
    if (!b) return;
    $("buyer").value=b.dataset.buyer;
    $("peer").value="guarded";
    render($("hold").checked);
    $("buyer").focus({preventScroll:true});
    $("buyer").closest("section").scrollIntoView({block:"start"});
  };
  $("overview").onclick=e=>{
    const b=e.target.closest("button");
    if (!b) return;
    const setting=b.closest(".matrix")===document.querySelector("#overview .matrix")?0:1;
    for (const key of ["length","panel","budget"]) $(key).value=b.dataset[key];
    render($("hold").checked);
    $("overview").querySelectorAll('[aria-pressed="true"]')[setting].focus({preventScroll:true});
  };
  $("matrix").onclick=e=>{
    const b=e.target.closest("button");
    if (b && !b.disabled) choose(record.bins[b.dataset.bin][0]);
  };
  $("next").onclick=()=>move(1);
  $("previous").onclick=()=>move(-1);
  $("seed").onchange=()=>{
    if ($("seed").reportValidity()) choose(Number($("seed").value)-data.first);
    else $("seed").value=data.first+chosen;
  };
  $("hold").onchange=updateLink;
  $("rate").oninput=()=>{ mix(); updateLink(); };
  $("mixture").ontoggle=()=>{ if (current) updateLink(); };
  for (const name of controls) $(name).onchange=()=>render($("hold").checked);
  chosen=Number(params.get("seed"))-data.first;
  render(true);
  $("loading").hidden=true;
  $("study").hidden=false;
}

if (typeof document!=="undefined") {
  try { openPaired(globalThis.PairedStudy); }
  catch (e) {
    document.getElementById("loading").textContent="The paired study could not be checked. Reopen the complete demo folder.";
    console.error(e);
  }
}
if (typeof module!=="undefined" && module.exports) module.exports=pairedReader;
