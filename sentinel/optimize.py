"""Risk-constrained mixtures over public, adaptive four-answer plans.

This is an offline fitting tool. Only the compact distributions, a purpose,
a public menu and the setup signatures are needed for acquisition.
"""
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import block_diag, hstack

from .practice import forecast
from .replay import SCALE

# Design margins inside the consistency thresholds. These apply to training
# forecasts. The evaluation thresholds are fixed separately by the protocol.
SHARE = .84
COVERAGE = .112
CAP = .037
RATES = (1.,3.)


def design(survey,panel,prob,first_tolerance=0.):
    """Forecast all four assignments. Preserve the uniform prior over a drawing."""
    counts = survey["counts"][panel]
    rows,segments = [],[]
    for tag,count in sorted(counts.items()):
        local,guard,choices = map(np.asarray,survey["contexts"][tag])
        scores = prob[:,choices]
        # Keep the Guarded mean in each length at each checkpoint. The
        # last resort allows a small shortfall at checkpoint one only.
        diff = (scores-prob[:,None,guard]).mean(axis=(2,4))
        value = np.dot(RATES,diff.mean(axis=2))
        keep = np.flatnonzero((diff+np.array([first_tolerance,0.])>=-1e-12).all((0,2)))
        mean = int(np.argmax(value))
        segments.append((tag,keep,mean))
        controls = []
        for baseline in (guard,local):
            gap = scores[:,keep]-prob[:,None,baseline]
            gains = gap.mean(axis=-1)
            columns = np.concatenate((gap.mean(axis=2),
                                      (gains>0).mean(axis=2)[...,None],
                                      (gains<0).mean(axis=2)[...,None]),axis=3)
            controls.append(columns)
        rows.append(np.stack(controls)*count/survey["count"])
    # control × workload × checkpoint × (4 families, wins, losses) × plan
    a = np.concatenate(rows,axis=2).transpose(0,1,3,4,2)
    eq = block_diag([np.ones((1,len(keep))) for _,keep,_ in segments],format="csr")
    return a,eq,segments


def solve(design,level):
    """Maximize the worst scaled predicted improvement with a mean tie preference."""
    a,eq,segments = design
    matrix,upper,minimum = [],[],[]
    def add(row,value,coef=0.):
        matrix.append(row)
        upper.append(value)
        minimum.append(coef)
    objective = np.zeros(a.shape[-1])
    for i in range(2):
        for j,rate in enumerate(RATES):
            for k in range(2):
                test = a[i,j,k]
                w,loss = test[4:]
                families = rate*test[:4]
                mean = families.mean(axis=0)
                add(loss,CAP)
                if level==0 or (i==1 and level==1):
                    add(-w-loss,-COVERAGE)
                if level<=2:
                    add(SHARE*loss-(1-SHARE)*w,0.)
                if i==0 and level>0:
                    add(-mean,0.,1.+k)
                else:
                    for family in families:
                        add(-family,0.,1.)
                objective += .003*mean
    res = linprog(-np.append(objective,1.),
                  A_ub=np.column_stack((np.stack(matrix),minimum)),b_ub=upper,
                  A_eq=hstack((eq,np.zeros((len(segments),1)))),b_eq=np.ones(len(segments)),
                  bounds=[(0.,1.)]*len(objective)+[(None,None)],method="highs-ds")
    if res.status==2:
        return None
    if not res.success:
        raise ValueError(res.message)
    return res.x[:-1],res.x[-1]


def quantize(keep,values):
    """Deterministic largest-remainder apportionment in millionths."""
    unrounded = np.maximum(values,0)*SCALE
    mass = np.floor(unrounded).astype(int)
    left = SCALE-int(mass.sum())
    if not 0<=left<=len(keep):
        raise ValueError("invalid solution mass")
    mass[np.argsort(mass-unrounded,kind="stable")[:left]] += 1
    return [[int(i),int(w)] for i,w in zip(keep,mass) if w]


def fit(design):
    """Retain the best feasible protection when full improvement is unavailable."""
    a,eq,segments = design
    # A saturated checkpoint can make a coverage requirement impossible.
    # Back off only in training. Every evaluation still uses the full gate.
    for level in range(4):
        outcome = solve(design,level)
        if outcome is None:
            continue
        x,margin = outcome
        if level>0 or margin>0:
            break
    else:
        raise ValueError("no feasible forecast")
    choices = {}
    for tag,keep,mean in segments:
        choices[tag] = quantize(keep,x[:len(keep)]),mean
        x = x[len(keep):]
    return choices,level,round(float(margin),10)


def train(survey):
    panels = {}
    meta = {}
    for name in survey["counts"]:
        panels[name],meta[name] = {},{}
        for mode in ("targeted","standard"):
            prof = forecast(survey["practice"],mode=="targeted")
            problem = design(survey,name,prof)
            choice,level,margin = fit(problem)
            # If even the two mean gains and Local family floor conflict,
            # allow at most one percentage point on a drawing at replay one.
            # No exact recovery is ever released. Never spend this allowance
            # to meet a coverage target against Guarded.
            allowance = 0.
            if level==1 and margin<0:
                wider = design(survey,name,prof,first_tolerance=.01)
                solution = solve(wider,1)
                if solution is not None and solution[1]>margin:
                    x,new_margin = solution
                    for tag,keep,_ in wider[2]:
                        choice[tag] = quantize(keep,x[:len(keep)]),choice[tag][1]
                        x = x[len(keep):]
                    margin = round(float(new_margin),10)
                    allowance = .01
            print(name,mode,len(choice),level,margin,allowance,flush=True)
            for tag,(options,mean) in choice.items():
                entry = panels[name].setdefault(tag,{})
                entry[mode] = options
                if mode=="targeted":
                    entry["mean"] = mean
            meta[name][mode] = dict(level=level,margin=margin,first_tolerance=allowance)
    records = {k:v for k,v in survey.items() if k!="contexts"}
    return dict(version=11,**records,fit=meta,policies=panels)
