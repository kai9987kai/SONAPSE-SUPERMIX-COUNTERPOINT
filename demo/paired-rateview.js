"use strict";
// Sensitivity to weighting the same job with and without both checks.
// This view does not train, switch plans or issue a new registered verdict.
function pairedRanges(data,study,ids) {
  const need=(ok,message)=>{ if (!ok) throw Error(message); };
  need(study.format==="counterpoint.mixture.v1" && study.receipt===data.receipt &&
    study.seeds===data.seeds && study.draws===data.draws && study.covered>=Math.ceil(.95*study.draws) &&
    study.covered<=study.draws,"Different study for inspection rates");
  const rows=new Map(), axes=new Map();
  for (const r of study.groups) {
    const count=r.peer==="both"?16:8, key=r.buyer+"-"+r.peer;
    need(!rows.has(key) && r.conditions===count && r.five_grid.length===101 && r.band_grid.length===101 &&
      r.five_grid.every((n,i)=>Number.isInteger(n) && n>=0 && n<=count &&
        Number.isInteger(r.band_grid[i]) && r.band_grid[i]>=0 && r.band_grid[i]<=n),"Invalid sensitivity counts");
    rows.set(key,r);
  }
  for (const r of study.conditions) {
    const key=[r.buyer,r.peer,r.length,r.panel,r.budget].join("-");
    need(!axes.has(key) && r.lower.length===2 && r.lower.every(k=>Number.isSafeInteger(k) &&
      Math.abs(k)<=data.seeds*data.perFamily*12),"Invalid band");
    axes.set(key,r.lower);
  }
  need(rows.size===15 && axes.size===80,"Missing sensitivity rows");
  function view({buyer,peer,length,panel,budget},rate) {
    const series=rows.get(buyer+"-"+peer),joint=rows.get(buyer+"-both");
    const edge=axes.get([buyer,peer,length,panel,budget].join("-"));
    need(edge && series && joint && Number.isInteger(rate) && rate>=0 && rate<=100,"Unknown rate or condition");
    const lower=(edge[0]*(100-rate)+edge[1]*rate)/(400*data.seeds*data.perFamily);
    return {series,joint,lower,five:series.five_grid[rate],band:series.band_grid[rate],
            both:joint.band_grid[rate]};
  }
  // Count repeated program pairs once, then move the rate using exact integer weights.
  // There are 24 programs, two versions of every job and no re-fitting on the slider.
  const cache=new Map();
  function profile(buyer,peer,panel,budget,length) {
    const key=[buyer,peer,panel,budget,length].join("-");
    if (cache.has(key)) return cache.get(key);
    const a=data.buyers.indexOf(buyer), b=data.buyers.indexOf(peer), p=data.panels.indexOf(panel);
    const base=(2*p+budget-1)*7, pairs=new Uint32Array(24*24);
    need(ids?.length===data.seeds*28 && a>=0 && b>=0 && p>=0 && (budget===1 || budget===2),"Wrong assignments");
    for (let i=base; i<ids.length; i+=28) pairs[24*ids[i+a]+ids[i+b]]++;
    const checked=length==="double"?"long":"short", suites=[length,checked];
    const totals=suites.map(()=>[0,0,0,0]), scores=[];
    for (let code=0; code<pairs.length; ++code) {
      const count=pairs[code];
      if (!count) continue;
      const x=Math.floor(code/24), y=code%24;
      const delta=suites.map((group,t)=>data.cells[group].reduce((sum,c,i)=>{
        const gap=data.scores[c][x]-data.scores[c][y];
        totals[t][i]+=count*gap;
        return sum+gap;
      },0));
      scores.push([...delta,count]);
    }
    need(scores.reduce((v,c)=>v+c[2],0)===data.seeds,"Missing device");
    const out={totals,scores,checked};
    cache.set(key,out);
    return out;
  }
  function details(condition,rate) {
    const {buyer,peer,length,panel,budget}=condition;
    const {lower}=view(condition,rate);
    const {totals,scores,checked}=profile(buyer,peer,panel,budget,length);
    const n=data.seeds, multiplier=n*data.perFamily*100;
    const net=(a,b)=>a*(100-rate)+b*rate;
    const family=totals[0].map((v,k)=>net(v,totals[1][k]));
    const k=family.indexOf(Math.min(...family));
    const weak=[data.cells[length][k],data.cells[checked][k]];
    need(weak.every(s=>/^[a-z]+$/.test(s)) && ["pulse","blackout"].includes(panel),"Invalid family");
    let wins=0, losses=0;
    for (const [off,on,count] of scores) {
      const gap=net(off,on);
      if (gap>0) wins+=count;
      if (gap<0) losses+=count;
    }
    const changed=wins+losses, failed=[];
    // The change and win-share cutoffs imply the one-sided win bound at these sample sizes.
    if (family[k]<=0) failed.push("family gain");
    if (10*changed<n) failed.push("change rate");
    if (wins<4*losses) failed.push("win share");
    if (losses>study.loss_limit) failed.push("loss bound");
    const five=!failed.length;
    if (lower<=0) failed.push("lower band");
    return {buyer,peer,length,panel,budget,wins,losses,ties:n-changed,weak,lower,five,
      band:!failed.length,failed,worst:family[k]/multiplier,gain:family.reduce((x,y)=>x+y,0)/(4*multiplier)};
  }
  function breakdown(selection,rate) {
    const {buyer,peer}=selection, rows=[];
    for (const length of ["double","single"]) for (const panel of data.panels) for (const budget of [1,2])
      rows.push(details({buyer,peer,length,panel,budget},rate));
    const total=view(rows[0],rate);
    need(rows.filter(r=>r.five).length===total.five && rows.filter(r=>r.band).length===total.band,
         "Rates disagree with deployments");
    return rows;
  }
  function tableCSV(selection,rate) {
    const fields=["buyer,peer,checked_percent,jobs,panel,budget,mean_gap_pp,lower_band_pp,min_original,min_inspected,min_gap_pp,wins,ties,losses,missed"];
    for (const r of breakdown(selection,rate))
      fields.push([r.buyer,r.peer,rate,r.length==="single"?1:2,r.panel,r.budget,100*r.gain,100*r.lower,
                   ...r.weak,100*r.worst,r.wins,r.ties,r.losses,r.failed.join(" | ")].join(","));
    return fields.join("\n")+"\n";
  }
  function csv() {
    const records=["buyer,peer,percent_with_both_checks,conditions,device_and_family,also_positive_lower_band"];
    for (const r of rows.values()) for (let q=0;q<=100;++q)
      records.push([r.buyer,r.peer,q,r.conditions,r.five_grid[q],r.band_grid[q]].join(","));
    return records.join("\n")+"\n";
  }
  function intervals(ranges) {
    // Word the open and closed boundaries explicitly. Never widen to a whole percent.
    const pct=v=>(100*v[0]/v[1]).toFixed(3).replace(/\.?0+$/,"")+"%";
    return ranges.map(([lo,a,hi,b])=>{
      const low=pct(lo), high=pct(hi);
      if (lo[0]===0 && a && hi[0]===hi[1] && b) return "all rates";
      if (lo[0]===hi[0] && lo[1]===hi[1]) return "only "+low;
      if (hi[0]===hi[1] && b) return (a?"at least ":"above ")+low;
      if (lo[0]===0 && a) return (b?"at most ":"below ")+high;
      return (a?"at least ":"above ")+low+" and "+(b?"at most ":"below ")+high;
    }).join(" or ") || "no rate";
  }
  function render(selection,rate) {
    const {buyer,peer}=selection;
    const {series,five,band,both,lower}=view(selection,rate);
    const id=name=>document.getElementById(name);
    const name=k=>k[0].toUpperCase()+k.slice(1);
    const signed=v=>(v>0?"+":v<0?"−":"")+(Math.abs(v)*100).toFixed(4)+" pp";
    id("rangeHead").textContent=name(buyer)+" vs "+name(peer)+" across eight conditions";
    id("rangeTally").textContent=five+"/8 meet the family and device thresholds. "+band+"/8 also have a positive lower band.";
    id("familyOnly").hidden=series.five_grid.every((v,i)=>v===series.band_grid[i]);
    const all=breakdown(selection,rate);
    const chosen=r=>r.panel===selection.panel && r.length===selection.length && r.budget===selection.budget;
    const active=all.find(chosen), fmt=v=>v.toLocaleString("en-US"), pair=r=>r.weak.map(name).join(" / ");
    const checks=r=>r.failed.length?"Missed "+r.failed.join(", "):"Met";
    const selectedName=(active.length==="double"?"Two jobs":"One job")+" · "+name(active.panel)+" · "+
      active.budget+(active.budget===1?" replay":" replays");
    id("rangeDetail").textContent=selectedName+". "+checks(active)+". Smallest gain "+signed(active.worst)+
      " on "+pair(active)+". Lower band edge "+signed(lower)+".";
    const joined=intervals(series.band), simple=intervals(series.five);
    const rates=(v)=>v==="no rate"?"No rate satisfies":v==="all rates"?"Every rate satisfies":
      "Rates "+v+" satisfy";
    id("rangeSpan").textContent=rates(joined)+" both requirements across all eight conditions."+
      (simple===joined?"":" "+rates(simple)+" the family and device thresholds across all eight.")+
      " Across Guarded and Local together, "+both+"/16 meet both requirements here.";
    id("rangeRows").innerHTML=all.map(r=>{
      const jobs=r.length==="single"?1:2;
      const label=name(r.panel)+" · "+jobs+(jobs===1?" job":" jobs")+" · "+r.budget+
        (r.budget===1?" replay":" replays");
      const changed=r.wins+r.losses;
      const share=changed?(r.wins*100/changed).toFixed(2)+"%":"—";
      return `<tr><th scope="row"><button type="button" aria-label="${label}" aria-pressed="${chosen(r)}"
        data-panel="${r.panel}" data-length="${r.length}" data-budget="${r.budget}">${name(r.panel)}
        <small>${jobs} job${jobs===2?"s":""} · ${r.budget} replay${r.budget===2?"s":""}</small></button></th>
        <td data-field="Gain / lower edge">${signed(r.gain)}<small>${signed(r.lower)}</small></td>
        <td data-field="Smallest family gain">${signed(r.worst)}<small>${pair(r)}</small></td>
        <td data-field="Wins / ties / losses">${fmt(r.wins)} / ${fmt(r.ties)} / ${fmt(r.losses)}
        <small>${(100*changed/data.seeds).toFixed(2)}% changed · ${share} wins</small></td>
        <td data-field="At this rate" class="${r.band?"rateGood":"rateMiss"}">${checks(r)}</td></tr>`;
    }).join("");
    id("rateExplain").textContent="The common band contains "+study.covered.toLocaleString("en-US")+" of "+
      study.draws.toLocaleString("en-US")+" joint draws over all 160 endpoints and their mixtures. The family and device thresholds test gains in each family, changes, win share and both one-sided bounds. Boundary percentages are rounded. This is a sensitivity check. Registered comparisons use pointwise intervals.";
    const bars=[];
    for (let q=0; q<=100; ++q) {
      const x=16+q*5,top=series.five_grid[q]*8,bottom=series.band_grid[q]*8;
      bars.push(`<rect x="${x}" y="${72-top}" width="4.6" height="${top}" fill="#b5acdb"/>
        <rect x="${x}" y="${72-bottom}" width="4.6" height="${bottom}" fill="#087669"/>`);
    }
    const guide=18+5*rate;
    id("rangePlot").innerHTML=`<svg role="img" viewBox="0 0 538 94" aria-label="Counts from zero to eight at whole percentages. At ${rate}%, ${five} meet the thresholds and ${band} also clear the spread band.">
      <path stroke="#ced6d4" d="M15 8H522M15 40H522M15 72H522"/>
      ${bars.join("")}<path d="M${guide} 3V74" stroke="var(--ink)" stroke-width="1.8"/>
      <g fill="var(--muted)" font-size="10"><text x="2" y="12">8</text><text x="2" y="44">4</text><text x="2" y="74">0</text>
      ${[0,25,50,75,100].map(q=>`<text x="${18+q*5}" y="89" text-anchor="middle">${q}%</text>`).join("")}</g></svg>`;
  }
  return {view,csv,render,intervals,details,breakdown,tableCSV};
}
if (typeof module!=="undefined" && module.exports) module.exports=pairedRanges;
