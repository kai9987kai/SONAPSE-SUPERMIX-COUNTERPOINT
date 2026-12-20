"""Independent interpretation of the V11 public plan catalogue.

This path deliberately does not import the sentinel package. Public supports,
question menus, hypotheses and shadow policies come from the earlier auditors.
"""
from functools import lru_cache
from hashlib import sha256
from itertools import product, permutations
import json
from random import Random

from tools import audit_apex as apex, audit_balance as balance
from tools.audit_v2 import check, read

ARMS = ("targeted","guarded","balanced","standard","mean","local","myopic",
        "peak","entropy","random")
NEW = ("targeted","standard","mean")
EXTRA = {"eclipse":"ring","outage":"paired"}
COMMON = {**balance.COMMON,**dict.fromkeys(EXTRA,72)}
DRAWN = (*balance.STRUCTURED,*EXTRA)
SCHEDULED = ("pulse","blackout","duplex","rotary","eclipse","outage")


def schedule(seed,panel):
    binding,base,windows = balance.schedule(seed,EXTRA.get(panel,panel))
    if panel in EXTRA:
        windows[2] = windows[3] = tuple(q for q in windows[0] if q[2]<2)
    return binding,base,windows


def support_for(seed,panel,predictor):
    base = EXTRA.get(panel,panel)
    layout = balance.layout(seed,base)
    possible = balance.possibilities(base,layout) if layout else []
    return layout,sum(predictor.wirings[u] for u in possible) or None


class Predictor(balance.Predictor):
    def __init__(self):
        super().__init__()
        self.policy = read(balance.ROOT/"configs/sentinel-policy.json")["policies"]
        self.registry = {}
        for i,p in enumerate(permutations((4,5,6,8))):
            mapping = tuple(p[(4,5,6,8).index(j)] if j in (4,5,6,8) else j for j in range(9))
            blob = self.table(self.wirings[mapping].bit_length()-1,tuple(range(9)))
            self.registry[blob] = i
        check(len(self.registry)==24,"wrong V11 table catalogue")
        self.relative = {(t,d):self.registry[self.table(d.bit_length()-1,u)]
                         for u,t in self.wirings.items() for d in apex.flags(self.top)}

    @lru_cache(65536)
    def inverse(self,leaders,promises,remaining):
        """Compile a map from reachable deployments to all legal first partitions."""
        tests = {}
        for i in remaining[0]:
            blocks = self.outcomes(leaders)[i]
            tests[blocks] = tests.get(blocks,0) | (1<<i)
        depth = len(remaining)
        answers = {}
        for blocks,first in tests.items():
            children = []
            for mask in blocks:
                active = tuple(r for r in promises if r[0] & mask)
                if not active:
                    continue
                winner = mask & -mask
                if depth==1:
                    if any(t==y and y!=winner for t,_,y in active):
                        break
                    values = [tuple((t,0,winner) for t,_,_ in active)]
                else:
                    if depth==3 and any(t==x and x!=winner for t,x,_ in active):
                        break
                    values = self.inverse(mask,active,remaining[1:])
                    if depth==3:
                        values = [tuple((t,winner,y) for t,_,y in v) for v in values]
                if not values:
                    break
                children.append(values)
            else:
                for group in product(*children):
                    outcome = tuple(sorted(row for part in group for row in part))
                    answers[outcome] = answers.get(outcome,0) | first
        return answers

    @lru_cache(8192)
    def catalogue(self,slots,local,guard):
        legal = self.inverse(self.top,guard,slots)
        check(guard in legal,"unreachable Guarded plan")
        for (u,a,b),(t,x,y) in zip(local,guard,strict=True):
            check(t==u and (t!=a or a==x) and (t!=b or b==y),"missed Local promise")
        def encode(plan):
            return [(self.relative[t,x],self.relative[t,y]) for t,x,y in plan]
        paths = sorted(legal,key=encode)
        evidence = [encode(local),encode(guard),list(map(encode,paths))]
        key = sha256(json.dumps(evidence,separators=(",",":")).encode()).hexdigest()
        return key,paths

    def plan_for(self,seed,panel,slots,local,guard):
        tag,paths = self.catalogue(slots,local,guard)
        name = "ring" if panel=="stress" else panel
        entry = self.policy[name].get(tag)
        if entry is None:
            return {method:guard for method in NEW},True
        draw = Random(f"sentinel/policy/1/{name}/{seed}").randrange(1000000)
        results = {"mean":paths[entry["mean"]]}
        for method in ("targeted","standard"):
            total = 0
            for index,mass in entry[method]:
                check(0<=index<len(paths) and mass>0,"incorrect mixture")
                if total<=draw<total+mass:
                    results[method] = paths[index]
                total += mass
            check(total==1000000,"bad mass")
        return results,False

    def inspected(self,seed,mask,candidates,k,menus,slots,windows,used,support,guard,goal):
        """Choose by the independent Peak tie order over feasible partitions."""
        if not support or mask.bit_count()==1 or k>=4 or not mask & support:
            return apex.Predictor.purchase(self,seed,"local",mask,candidates,k,menus,
                                            windows,used,support)
        active = tuple(row for row in guard if row[0] & mask)
        required = tuple((t,a if k<2 else 0,b) for t,a,b in goal if t & mask)
        permitted = self.inverse(self.top & mask,active,slots[k:])[required]
        values = self.collisions(mask)["peak"][0]
        i = min((j for j in menus[k] if permitted & (1<<j)),key=values.__getitem__)
        q = menus[k][i]
        if q in used:
            # A used coordinate is now a constant. All remaining constant
            # partitions have the same collision score on this survivor set.
            q = next(q for q in windows[k] if q not in used and
                     len(apex.split(mask,self.votes[q]))==1)
        return q

    def examine(self,seed,panel,log,costs):
        """Replay only paid answers. A private binding is used to CHECK answers and translate."""
        name = f"{seed}/{panel}"
        binding,base,windows = schedule(seed,panel)
        layout,support = support_for(seed,panel,self)
        check(log["layout"]==layout and tuple(log["bindings"])==binding,name+" wiring")
        common = apex._common + apex.replies(base,binding,set())
        check(log["common"]==common and len(common)==COMMON[panel],name+" setup")
        check(tuple(log["arms"])==ARMS,name+" missing arms")
        initial = self.all
        rules = list(self.fallback.base)
        for q,(_,y) in zip(base,common[72:],strict=True):
            initial &= self.votes[q][y-1]
            s,e,j = q
            rules[e] &= self.fallback.codes[s,j][y-1]
        unique = {id(w):self.menu(w) for w in {id(m):m for m in windows[:4]}.values()}
        menus = [unique[id(w)] for w in windows[:4]]
        slots = tuple(tuple(sorted(menu)) for menu in menus)
        installed = self.wirings[binding]
        local,guard,plans = None,None,{}
        unseen = False
        if layout:
            local = self.deployments(seed,support,menus,windows)
            protected = self.deployments(seed,support,menus,windows,local)
            guard = tuple(protected.values())
            paths,unseen = self.plan_for(seed,panel,slots,tuple(local.values()),guard)
            plans.update(local=local,guarded=protected,
                         balanced=self.balanced(seed,support,menus,windows,local))
            for method,path in paths.items():
                plans[method] = {row[0]:row for row in path}
                for t,a,b in path:
                    for k,d in enumerate((a,b),1):
                        check(protected[t][k]!=t or d==t,name+" exact recovery lost")
        words = {bytes(w) for w,y in common}
        common_ticks = sum(len(w) for w,y in common)
        paid_costs = {str(b):{} for b in balance.BUDGETS}
        ids = {}
        offered = {id(w):set(w) for w in {id(m):m for m in windows}.values()}
        for arm in ("myopic",*(a for a in ARMS if a!="myopic")):
            row = log["arms"][arm]
            if support is None and arm in (*NEW,"local","balanced","guarded"):
                check(row==log["arms"]["myopic"],name+" wrong fallback")
                for b in balance.BUDGETS:
                    ids[b,arm] = ids[b,"myopic"]
                    paid_costs[str(b)][arm] = paid_costs[str(b)]["myopic"]
                continue
            qs = list(map(tuple,row["order"]))
            check(len(set(qs))==len(qs)==len(windows)==16 and all(
                  q in offered[id(w)] for q,w in zip(qs,windows)),name+" unavailable or repeated test")
            answers = apex.replies(qs,binding,set())
            check(answers==row["labels"],name+" changed answers")
            hypotheses,system = initial,rules.copy()
            used,seen = set(),words.copy()
            ticks = common_ticks
            remaining = [hypotheses.bit_count()]
            for k,(q,(w,y)) in enumerate(zip(qs,answers,strict=True)):
                if arm in NEW:
                    expected = self.inspected(seed,hypotheses,system,k,menus,slots,windows,
                                              used,support,guard,paths[arm])
                else:
                    buyer = "targeted" if arm=="guarded" else arm
                    expected = self.purchase(seed,buyer,hypotheses,system,k,menus,windows,
                                             used,support,local)
                check(expected==q,f"{name}/{arm}/{k} wrong purchase, expected {expected}, got {q}")
                s,e,j = q
                system[e] &= self.fallback.codes[s,j][y-1]
                hypotheses &= self.votes[q][y-1]
                used.add(q)
                seen.add(bytes(w))
                ticks += len(w)
                remaining.append(hypotheses.bit_count())
                if k+1 in (2,4,8,16):
                    b = (k+1)//2
                    selected = self.choose(hypotheses)
                    if b<=2 and arm in plans and (support & installed):
                        check(plans[arm][installed][b]==1<<selected,
                              f"{name}/{arm}/{b} unrealized deployment")
                    program = self.table(selected,binding)
                    ids[b,arm] = self.registry[program]
                    paid_costs[str(b)][arm] = dict(labels=len(common)+k+1,unique=len(seen),ticks=ticks)
            check(remaining==row["remaining"],name+" survivor history")
        check(costs==paid_costs,name+" cost mismatch")
        return bytes(ids[b,a] for b in balance.BUDGETS for a in ARMS),unseen
