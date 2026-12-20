"""Optional acquisition for a trusted Tile device on uninspected jobs.

Uses the original V5 space, likelihoods, probe menus, tie order and compiler.
The caller must choose a budget and a workload before seeing the device.
"""
from functools import lru_cache
from pathlib import Path
from random import Random
import json

from challenge.learn import probe_word
from prepared_sentinel import verified_anchor
from prepared_replay import _label
from sentinel import replay as v11,survey

PANELS = ("pulse","blackout")
POLICY = Path(__file__).resolve().parents[1]/"configs/pooled-policy.json"


@lru_cache(1)
def policy():
    doc = json.loads(POLICY.read_bytes())
    if doc["format"]!="counterpoint-pooled-v1" or doc["practice"]!=v11.policy()["practice"]["sha256"]:
        raise ValueError("unmatched policy")
    return doc["policies"]


def select(seed,panel,tag,key):
    weights = policy()[panel].get(tag)
    if not weights:
        return key[2].index(key[1])
    if sum(w for _,w in weights)!=v11.SCALE or any(w<=0 for _,w in weights):
        raise ValueError("invalid plan probabilities")
    # Common randomness with the archived inspection and Standard fits.
    draw = Random(f"sentinel/policy/1/{panel}/{seed}").randrange(v11.SCALE)
    for i,w in weights:
        if draw<w:
            return i
        draw -= w
    raise ValueError("incomplete probability mass")


class Plan:
    choices = v11.Targeted.choices

    def __init__(self,options,targets):
        self.options = options
        self.targets = targets


def prepare(sig,seed,panel):
    world = v11.space(sig)
    order = v11.layout(seed,panel)
    legend = v11.roles(world,sig)
    support = sum(legend[row] for row in v11.layouts(panel,order))
    offers = v11.windows(seed,panel)[:4]
    menus = []
    for window in offers:
        unique = {}
        for q in window:
            unique.setdefault(world.codes[q],q)
        menus.append(unique)
    local = v11.Local(tuple(v11.tests(world,frozenset(menu)) for menu in menus),support)
    public = v11.contexts(world,sig,menus,local)
    tag,key,paths = v11.choices(world,sig,public)
    plan = Plan(local.options,paths[select(seed,panel,tag,key)])
    return world,order,support,offers,menus,plan


def fit(anchor,device,seed,budgets=(1,2),panel="pulse",*,trusted_layout=False):
    """Use two paid answers per replay. Return physical tables and the transcript.

    Anchor receives a trusted input word. Device receives a single coordinate
    (state, physical command, readout). Each callback returns one terminal
    answer. Nothing from an evaluation job or an alternative buyer is needed.
    """
    budgets = tuple(budgets)
    if (trusted_layout is not True or type(seed) is not int or panel not in PANELS or
            not budgets or any(type(b) is not int or b not in (1,2) for b in budgets)):
        raise ValueError("choose a trusted Pulse or Blackout device and one or two replays")
    labels,sig,actions = survey.setup(verified_anchor(anchor))
    world,order,support,offers,menus,plan = prepare(sig,seed,panel)
    ids = world.full
    root = world.leading(ids)
    log = dict(layout=order,setup=list(labels),order=[],labels=[],remaining=[ids.bit_count()])
    models,used = {},set()
    for k in range(2*max(budgets)):
        if ids.bit_count()==1:
            tree,_ = v11.schedule(seed,panel)
            valid = v11.consistent(sig,{edge:dict(enumerate(sig[t])) for edge,t in tree.items()})
            for (s,e,j),(_,y) in zip(log["order"],log["labels"],strict=True):
                valid[e] &= world.rules[:,s,j]==y
            values = v11.fallback(sig,tuple(v.tobytes() for v in valid))
            item = max((q for q in offers[k] if q not in used),
                       key=lambda q:values[54*q[1]+3*q[0]+q[2]])
        else:
            part = v11.choose("targeted",world,ids,menus[k],plan,k,root)
            item = menus[k][part]
            if item in used:
                item = next(q for q in offers[k] if q not in used and len(v11.split(ids,world.codes[q]))==1)
        s,e,j = item
        y = _label(device(item))
        used.add(item)
        log["order"].append(list(item))
        log["labels"].append([list(probe_word((s,e),j)),y])
        ids &= world.votes[item][y-1]
        if not (ids & support):
            raise ValueError("observations contradict the trusted drawing")
        log["remaining"].append(ids.bit_count())
        if (k+1)%2==0 and (k+1)//2 in budgets:
            leaders = world.leading(ids)
            idx = (leaders & -leaders).bit_length()-1
            models[(k+1)//2] = world.compile(idx,sig,actions)
    return models,log
