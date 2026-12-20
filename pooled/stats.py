"""One shared seed sample and one draw of each job across both inspection levels."""
import numpy as np

from frontier.campaign import require
from tools.audit_sentinel import binomial
from tools.report_sentinel import failures
from .jobs import SUITES,PAIRED,patterns
from .training import PANELS,ARMS

SHAPES = ("long","short","double","single")


def bootstrap(cfg,ids,labels):
    n,m,d = cfg["seeds"],cfg["pairs_per_family"],cfg["draws"]
    require(ids.shape==(n,2,2,len(ARMS)) and n*4*m<2**53,"program dimensions")
    profiles,weights = np.unique(ids.reshape(n,-1),axis=0,return_counts=True)
    vectors = np.eye(24)[profiles].reshape(len(profiles),-1)
    seeds,*families = np.random.SeedSequence(cfg["bootstrap_seed"]).spawn(1+len(PAIRED))
    rng = np.random.default_rng(seeds)
    banks = [(np.random.default_rng(stream),*patterns(labels,on,off))
             for stream,(on,off) in zip(families,PAIRED,strict=True)]
    totals = {}
    for (on,off),(_,values,freq) in zip(PAIRED,banks,strict=True):
        require(freq.sum()==m,"incomplete family")
        totals[on],totals[off] = np.split(freq@values,2)
    results = np.empty((d,4,2,2,len(ARMS)),np.int64)
    for start in range(0,d,256):
        a = results[start:start+256]
        size = len(a)
        samples = rng.multinomial(n,weights/n,size=size)
        dist = (samples@vectors).reshape(size,2,2,len(ARMS),24)
        raw = np.zeros((size,4,24),np.int64)
        for k,(stream,values,freq) in enumerate(banks):
            both = stream.multinomial(m,freq/m,size=size)@values
            raw[:,k//4] += both[:,:24]
            raw[:,k//4+2] += both[:,24:]
        # All operations sum integers representable exactly in binary64.
        a[:] = np.einsum("ipbat,ist->ispba",dist,raw,optimize=False)
    return totals,results


def analyze(cfg,ids,labels):
    totals,samples = bootstrap(cfg,ids,labels)
    n,m = cfg["seeds"],cfg["pairs_per_family"]
    result = {}
    for i,suite in enumerate(SHAPES):
        cells = SUITES[suite]
        scores = sum(totals[c] for c in cells)
        require(scores[0]==4*m,"incomplete reference")
        focus = "targeted" if i<2 else "pooled"
        by_panel = {}
        for j,panel in enumerate(PANELS):
            panels = {}
            for b in (1,2):
                deployed = ids[:,j,b-1]
                absolute = scores[deployed]
                curve = {arm:float(absolute[:,k].mean()/(4*m)) for k,arm in enumerate(ARMS)}
                comparisons = {}
                for a,buyer in enumerate(ARMS):
                    for z,peer in enumerate(ARMS):
                        if a==z or (buyer!=focus and peer not in ("guarded","local")):
                            continue
                        left,right = deployed[:,a],deployed[:,z]
                        diff = absolute[:,a]-absolute[:,z]
                        rates = {c:float((totals[c][left]-totals[c][right]).mean()/m) for c in cells}
                        w,l = int((diff>0).sum()),int((diff<0).sum())
                        draws = samples[:,i,j,b-1]
                        changes = (draws[:,a]-draws[:,z])/(4*n*m)
                        lo,hi = np.quantile(changes,[.025,.975]).tolist()
                        gain = float(diff.mean()/(4*m))
                        require(abs(gain-sum(rates.values())/4)<1e-13,"family total disagreement")
                        gate = binomial(w,n-w-l,l,lo>0 and min(rates.values())>0)
                        item = dict(targeted=curve[buyer],baseline=curve[peer],gain=gain,
                                    wins=w,ties=n-w-l,losses=l,by_cell=rates,crossed95=[lo,hi],
                                    gate=gate,extra_exact=int(((left==0)&(right!=0)).sum()),
                                    lost_exact=int(((left!=0)&(right==0)).sum()))
                        item["failed"] = failures(item,gate,cells,n)
                        comparisons[buyer+"-"+peer] = item
                panels[str(b)] = dict(accuracy=curve,contrasts=comparisons)
            by_panel[panel] = panels
        result[suite] = dict(focus=focus,cells=list(cells),pairs=m*4,panels=by_panel)
    return result


def decisions(result):
    items = {}
    for name,suites in (("inspected",SHAPES[:2]),("original",SHAPES[2:])):
        items[name] = {}
        for peer in ("guarded","local"):
            rows = [r["contrasts"][result[s]["focus"]+"-"+peer]
                    for s in suites for p in result[s]["panels"].values() for r in p.values()]
            require(len(rows)==8,"missing contrasts")
            items[name][peer] = dict(passed=sum(v["gate"]["consistent"] for v in rows),
                                    strict=sum(v["gate"]["strict"] for v in rows),
                                    positive=sum(v["gain"]>0 for v in rows),required=8)
    return items
