"use strict";

// Adapt the matched follow-up's scoring coordinates to the existing V11 Live runner.
// A matched archive is an inspection, never an extra result in a practice stream.
const MatchedLive = (() => {
  const require=(ok,msg)=>{ if (!ok) throw Error(msg); };
  const fields=["inspect","pattern","checks","tick"];
  const bytes=str=>Uint8Array.from(atob(str),c=>c.charCodeAt(0));
  function href({buyer,length,panel,seed,budget,peer},archive) {
    const params=new URLSearchParams({study:"paired",buyer,length});
    if (archive) {
      params.set("archive","paired");
      for (const key of fields) params.set(key,archive.get(key));
    }
    return "live.html?"+params+"#v11="+[seed,budget,peer,panel].join(",");
  }
  function registry(study,pack,engine,playback) {
    const {first,seeds:n,receipt,buyers,options,panels,peers}=study;
    require(study.format==="counterpoint.paired.viewer.v1" && /^[0-9a-f]{64}$/.test(receipt) &&
      buyers.join()==="pooled,targeted,standard,guarded,local,mean,balanced" &&
      panels.join()==="pulse,blackout" && peers.join()==="guarded,local" &&
      options.length===5 && options.every(b=>buyers.includes(b) && !peers.includes(b)) &&
      new Set(options).size===5 && n>0 && Number.isSafeInteger(first+n),"Invalid paired study.");
    const ui=playback(study,pack,engine);
    const ids=bytes(study.ids), raw=bytes(pack.programs);
    require(ids.length===n*28 && ids.every(k=>k<24),"Incomplete paired assignments.");
    const tables=Array.from({length:24},(_,i)=>Array.from(raw.subarray(476*i,476*(i+1))));
    const seeds=Array.from({length:n},(_,i)=>first+i), budgets=[1,2];
    function row(panel,seed,budget) {
      const i=Number(seed)-first, j=panels.indexOf(panel), b=budgets.indexOf(+budget);
      require(Number.isInteger(i) && i>=0 && i<n && j>=0 && b>=0,"Unknown paired device or budget.");
      const start=28*i+14*j+7*b;
      return ids.subarray(start,start+7);
    }
    function activate(panel,preset,params) {
      const [seed,budget,peer]=preset;
      const buyer=params.get("buyer"), length=params.get("length"), archive=params.get("archive");
      require(params.get("study")==="paired" && options.includes(buyer) &&
          ["single","double"].includes(length) && preset.length===3 &&
          peers.includes(peer) && String(Number(seed))===seed && ["1","2"].includes(budget),
          "Open a matched device and comparison from Matched jobs.");
      const selected=row(panel,seed,budget);
      const ix=buyers.indexOf(buyer), guard=buyers.indexOf("guarded"), local=buyers.indexOf("local");
      // Only materialize a device when the lab asks for it.
      const models=new Proxy(Object.create(null),{get(_,k) {
        if (typeof k!=="string" || !/^[0-9]+$/.test(k)) return undefined;
        return Object.fromEntries(budgets.map(b=>{
          const v=row(panel,k,b);
          return [b,{targeted:tables[v[ix]],guarded:tables[v[guard]],local:tables[v[local]]}];
        }));
      }});
      const data={version:11,receipt,panel,buyer,length,workload:"paired-"+buyer,paired:true,
        models,seeds,budgets,primary:1,events:pack.events,actions:pack.actions,reference:tables[0],
        archived:Object.create(null)};
      if (archive!==null) {
        const family=params.get("inspect"), checks=params.get("checks");
        require(archive==="paired" && study.cells[length].includes(family) && ["0","2"].includes(checks) &&
          /^[0-8]$/.test(params.get("pattern")) && /^[1-9][0-9]{0,2}$/.test(params.get("tick")),
          "Incomplete matched job link.");
        const job=ui.replay(family,selected[ix],selected[buyers.indexOf(peer)],Number(params.get("pattern")));
        const trace=checks==="2"?job.checked:job.original;
        const words=trace.streams.map(s=>s.map(row=>row.token));
        const source=models[seed][budget];
        const saved={format:"counterpoint.live.v11",workload:data.workload,receipt,panel,seed,budget,peer,
          stream:0,tick:Number(params.get("tick"))-1,number:job.i+1,words,
          tables:{reference:data.reference,targeted:source.targeted,[peer]:source[peer]}};
        engine.readReplay(JSON.stringify(saved),data);
        data.archived.paired=saved;
        data.description=(checks==="2"?job.match:family)+" · "+checks+" inspections";
      }
      data.links=cfg=>{
        const selection={buyer,length,panel,seed:cfg.seed,budget:cfg.budget,peer:cfg.peer};
        const other=panels.find(x=>x!==panel);
        const report=new URLSearchParams({...selection,pin:"1"});
        const same=archive && cfg.seed===seed && cfg.budget===budget && cfg.peer===peer;
        if (same) for (const key of fields) report.set(key,params.get(key));
        return {report:"paired.html?"+report+(same?"#pairedLab":"#seed"),
                panel:other,swap:href({...selection,panel:other})};
      };
      return data;
    }
    return {row,activate};
  }
  return {href,registry};
})();
if (typeof module!=="undefined" && module.exports) module.exports=MatchedLive;
