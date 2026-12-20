"""Paired nonparametric inference from joint case and seed multiplicities.

Every draw is common to all policies. The two sampling units are independent
training seeds and complete pairs within family, not individual time steps.
"""
from functools import lru_cache

import numpy as np

from balance.stats import gate
from . import cohort,replay
from .scoring import unpack_masks


def seed_weights(n,draws,seed):
    rng = np.random.default_rng(np.random.SeedSequence(seed).spawn(1)[0])
    out = np.empty((draws,n),np.uint8)
    for i in range(0,draws,64):
        part = out[i:i+64]
        count = rng.multinomial(n,np.full(n,1/n),size=len(part))
        if count.max()>255:
            raise ValueError("multiplicity overflow")
        part[:] = count
    return out


def sample_pairs(outcomes,families,num,draws,seed):
    """A vector of 24 paired outcomes is one unit, retained at its actual frequency."""
    _,*streams = np.random.SeedSequence(seed).spawn(1+len(families))
    n = len(outcomes[families[0]])
    samples = np.zeros((draws,num),np.int64)
    totals = np.zeros(num,np.int64)
    discord = np.zeros((num,num),np.int64)
    for c,stream in zip(families,streams):
        if len(outcomes[c])!=n or not n:
            raise ValueError("unequal family sizes in a suite")
        patterns,counts = np.unique(outcomes[c],return_counts=True)
        binary = unpack_masks(patterns,num)
        totals += counts@binary
        discord += (binary*counts[:,None]).T@(1-binary)
        rng = np.random.default_rng(stream)
        for i in range(0,draws,128):
            block = samples[i:i+128]
            block += rng.multinomial(n,counts/n,size=len(block))@binary
    return totals,samples,discord,n*len(families)


def distribution(weights,ids,num):
    """Sum the original independent seed weights by controller ID exactly."""
    order = np.argsort(ids,kind="stable")
    keys,start = np.unique(ids[order],return_index=True)
    result = np.zeros((len(weights),num),np.int64)
    for j in range(0,len(weights),64):
        w = weights[j:j+64]
        result[j:j+len(w),keys] = np.add.reduceat(w[:,order],start,axis=1,dtype=np.int64)
    return result


def outcomes_for(ids,num,weights,totals,samples):
    counts = np.bincount(ids,minlength=num)
    dist = distribution(weights,ids,num)
    draws = np.stack((samples@counts,np.einsum("ij,ij->i",samples,dist),dist@totals),axis=1)
    return totals[ids],draws


def contrast(a,b,x,y,discord,denom,by_cell,exact,families):
    """a and b are aligned table IDs, x and y their unscaled seed and bootstrap totals."""
    n = len(a)
    if n<2 or b.shape!=a.shape or n*denom>2**53:
        raise ValueError("invalid seed units")
    delta = x[0]-y[0]
    gap = int(delta.sum())
    if not np.isclose(gap/(n*denom),np.mean([by_cell[c] for c in families]),rtol=0,atol=1e-14):
        raise ValueError("disagreement between grouped and direct scores")
    ci,ci_both,ci_seeds = np.quantile((x[1]-y[1])/(n*denom),[.025,.975],axis=0,
                                     method="linear").T.tolist()
    def counts(d):
        return dict(wins=int((d>0).sum()),ties=int((d==0).sum()),losses=int((d<0).sum()))
    p,q = (int(discord[i,j].sum()) for i,j in ((a,b),(b,a)))
    if p-q!=gap:
        raise ValueError("wrong discordance counts")
    record = dict(targeted=int(x[0].sum())/(n*denom),baseline=int(y[0].sum())/(n*denom),
                  gain=gap/(n*denom),by_cell=by_cell,ci95=ci,crossed95=ci_both,seed95=ci_seeds,
                  only_targeted=p,only_baseline=q,**counts(delta),
                  leave_one_out_range=[(gap-int(d))/((n-1)*denom) for d in (delta.max(),delta.min())],
                  exact_counts=counts(exact[a]-exact[b]))
    return record,gate(record,families)


def comparisons(cfg,ids,scores,evidence,outcomes,winners):
    """Every algorithm is scored on every suite, including forecast mismatches."""
    n,draws,seed = len(ids),cfg["bootstrap"],cfg["bootstrap_seed"]
    num = len(scores)
    weights = seed_weights(n,draws,seed)
    exact = np.array([p["witness"]==[] for p in evidence],np.int8)
    counts = np.array([[s[c]["complete"] for c in cohort.CELLS] for s in scores],np.int64)
    sizes = np.array([scores[0][c]["groups"] for c in cohort.CELLS],np.int64)
    for suite,families in cohort.SUITES.items():
        total,samples,discord,den = sample_pairs(outcomes,families,num,draws,seed)
        focus = "targeted" if suite in ("long","short") else "standard"
        reports,decisions = {},{}
        @lru_cache(256)
        def summarize(raw):
            model = np.frombuffer(raw,np.uint8)
            hist = np.bincount(model,minlength=num)
            return model,outcomes_for(model,num,weights,total,samples),hist@counts
        for i,panel in enumerate(cfg["panels"]):
            report,decision = {},{}
            for budget in cfg["focal"]:
                which = cfg["budgets"].index(budget)
                models = {arm:summarize(ids[:,i,which,j].tobytes())
                          for j,arm in enumerate(replay.ARMS)}
                comparisons_here,gates = {},{}
                for candidate in ("targeted","standard","mean","balanced"):
                    a,x,first = models[candidate]
                    rivals = replay.ARMS if candidate==focus else ("guarded","local")
                    for peer in rivals:
                        if candidate==peer:
                            continue
                        b,y,second = models[peer]
                        by_cell = dict(zip(cohort.CELLS,((first-second)/(n*sizes)).tolist()))
                        record,test = contrast(a,b,x,y,discord,den,by_cell,exact,families)
                        key = candidate+"-"+peer
                        comparisons_here[key] = dict(record,candidate=candidate,comparator=peer)
                        gates[key] = test
                report[str(budget)] = comparisons_here
                decision[str(budget)] = gates
            reports[panel] = report
            g = cfg["gate"]
            peers = ("guarded","local","random",winners[panel][focus])
            promoted = True
            for peer in peers:
                row = report[str(cfg["primary"])][focus+"-"+peer]
                promoted &= (row["gain"]+1e-12>=g["gain"] and row["ci95"][0]>0 and
                             row["targeted"]+1e-12>=g["absolute"] and
                             min(row["by_cell"][c] for c in ("id","unknown"))+1e-12>=-g["loss"])
            passed = {peer:all(d[focus+"-"+peer]["consistent"] for d in decision.values())
                      for peer in ("guarded","local")}
            strict = all(d[focus+"-guarded"]["strict"] for d in decision.values())
            decisions[panel] = dict(gates=decision,consistent=passed,strict=strict,
                                    promotion=bool(promoted and all(passed.values())))
        summarize.cache_clear()
        yield suite,dict(focus=focus,families=list(families),cases=den,panels=reports),decisions
