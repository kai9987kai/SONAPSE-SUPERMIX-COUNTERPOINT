"""Optional exact-or-identical comparison with Local at the first two replays.

This policy is separate from the registered V9 policy. It uses no case scores.
"""
from functools import lru_cache

from challenge.learn import ACCESS, PROBES, probe_word
from delta.replay import (Local, STRUCTURED, branches, choose, layout, layouts,
                          promises, roles, space, tests, windows)


@lru_cache(32768)
def allowed(mask,k,options,targets):
    """Keep every Local deployment unless the first surviving leader is the truth."""
    scores = {}
    for children,aliases in branches(options[k],mask):
        recoveries = 0
        for child in children:
            active = tuple(row for row in targets if row[0] & child)
            if not active:
                continue
            if k%2:
                first = child & -child
                if any(first not in (row[0],row[1+k//2]) for row in active):
                    break
                if k==3:
                    recoveries += sum(first==row[0] for row in active)
                    continue
            future = allowed(child,k+1,options,active)
            if not future:
                break
            recoveries += max(future.values())[0]
        else:
            for cut in aliases:
                scores[cut] = (recoveries,0)
    return scores


class ExactPlan:
    def __init__(self, world, sig, seed, panel):
        self.root = world.leading(world.full)
        self.order = layout(seed,panel)
        legend = roles(world,sig)
        self.support = sum(legend[key] for key in layouts(panel,self.order))
        self.windows = windows(seed,panel)[:4]
        self.menus = []
        for window in self.windows:
            menu = {}
            for q in window:
                menu.setdefault(world.codes[q],q)
            self.menus.append(menu)
        self.options = tuple(tests(world,frozenset(m)) for m in self.menus)
        local = Local(self.options,self.support)
        self.targets = promises(world,self.menus,local)

    def choices(self, mask, k):
        return allowed(mask,k,self.options,tuple(r for r in self.targets if r[0] & mask))

    def question(self, world, mask, k, used):
        if not mask & self.support:
            raise ValueError("answers contradict the trusted drawing")
        part = choose("targeted",world,mask,self.menus[k],self,k,self.root)
        question = self.menus[k][part]
        if question in used:
            # The chosen test is constant here. Substitute the first equivalent
            # constant test, with the same score and no repeated purchases.
            question = next(q for q in self.windows[k] if q not in used and
                            any(mask & group == mask for group in world.codes[q]))
        return question


def fit_safe(anchor,device,seed,budgets,panel,*,trusted_layout=False):
    """Buy only one path. Protect Local at budgets 1 and 2 on a valid drawing."""
    if trusted_layout is not True or panel not in STRUCTURED or panel=="stress":
        raise ValueError("a verified connector drawing is required")
    if not budgets or len(set(budgets))!=len(budgets) or any(type(b) is not int or b not in (1,2) for b in budgets):
        raise ValueError("choose one or two replays")
    common,labels,order = [],[],[]
    def record(log,word,answer):
        if answer not in (1,2,3):
            raise ValueError("invalid terminal answer")
        log.append([list(word),answer])
        return answer
    rows = [[record(common,p+q,anchor(p+q)) for q in (*PROBES,(11,))] for p in ACCESS]
    sig = tuple(tuple(r[:3]) for r in rows)
    actions = tuple((a,b,x) for a,b,_,x in rows)
    world = space(sig)
    plan = ExactPlan(world,sig,seed,panel)
    mask = world.full
    remaining = [mask.bit_count()]
    results,used = {},set()
    for k in range(2*max(budgets)):
        q = plan.question(world,mask,k,used)
        used.add(q)
        order.append(list(q))
        y = record(labels,probe_word(q[:2],q[2]),device(q))
        mask &= world.votes[q][y-1]
        if not mask & plan.support:
            raise ValueError("answers contradict the trusted drawing")
        remaining.append(mask.bit_count())
        budget = (k+1)//2
        if k%2 and budget in budgets:
            top = world.leading(mask)
            results[budget] = {"targeted":world.compile((top & -top).bit_length()-1,sig,actions)}
    transcript = dict(order=order,labels=labels,remaining=remaining)
    return results,dict(common=common,layout=plan.order,arms={"targeted":transcript})
