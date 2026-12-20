"""Compatibility entry point for the benchmark's existing trusted-setup device API.

This adapter selects a previously registered policy. It is outside the studies.
No diagram is trusted by default. The caller must know the registered geometry
and its public port order before enabling it.
"""
from apex import replay as apex
from prism import replay as prism
from safe_replay import fit_safe as fit_safe


def fit(anchor, device, seed, budgets, panel="cold", arms=None, *, trusted_layout=False,
        guarded_edits=False, balanced=False, workload=None):
    """Keep V7 by default and V8 with diagram trust. V9 needs both explicit flags.

    The public port order for a structured panel is apex.layout(seed, panel).
    An untrusted connector uses V7 Cold on the caller's *same device*. Its
    starting labels and eligible coordinates match every structured panel.
    Pass arms=["targeted"] to buy only that policy's questions.

    guarded_edits=True opts into V9 for Ring, Tile, Paired and the restricted
    Pulse, Blackout, Duplex and Rotary schedules. All corresponding devices
    must satisfy the stated connector contract. Partial repairs can lose pairs.
    balanced=True opts into V10 for those same trusted schedules. The replay
    planner uses synthetic, unlabelled workloads. It can trade partial scores.

    Set workload to 'inspected' (two write checks) or 'standard' (none)
    to use V11. These calls buy just the chosen Targeted path by default.
    The targeted key always refers to that path. The ledger also names its
    registered arm. Pass additional control names only for separate trials.
    """
    if type(balanced) is not bool or (balanced and guarded_edits):
        raise ValueError("choose one Boolean replay option")
    if type(trusted_layout) is not bool or type(guarded_edits) is not bool:
        raise ValueError("trusted_layout and guarded_edits must be Boolean")
    if workload is not None:
        from sentinel import replay as policy
        from prepared_sentinel import verified_anchor
        if (not trusted_layout or guarded_edits or balanced or type(seed) is not int or
                panel not in policy.STRUCTURED or panel == "stress" or
                workload not in ("inspected","standard")):
            raise ValueError("V11 requires one workload and a trusted connector and schedule")
        names = ("targeted",) if arms is None else tuple(arms)
        if "standard" in names:
            raise ValueError("select standard by workload or compare both via sentinel.replay.fit")
        method = "targeted" if workload=="inspected" else "standard"
        trial = tuple(method if name=="targeted" else name for name in names)
        models,log = policy.fit(verified_anchor(anchor),device,seed,budgets,panel,trial)
        def labeled(row):
            return {name:row[a] for name,a in zip(names,trial,strict=True)}
        return ({b:labeled(row) for b,row in models.items()},
                dict(log,arms=labeled(log["arms"]),workload=workload,registered_arms=dict(zip(names,trial))))
    if balanced:
        from balance import replay as planner
        if not trusted_layout or panel not in planner.STRUCTURED or panel == "stress":
            raise ValueError("balanced replay requires a trusted connector and schedule")
        return planner.fit(anchor,device,seed,budgets,panel,planner.ARMS if arms is None else arms)
    if guarded_edits:
        from delta import replay as guarded
        if not trusted_layout or panel not in guarded.STRUCTURED or panel == "stress":
            raise ValueError("guarded edits require a trusted V9 connector and schedule")
        return guarded.fit(anchor,device,seed,budgets,panel,guarded.ARMS if arms is None else arms)
    if panel not in apex.COMMON:
        raise ValueError("unknown legacy schedule, use trusted_layout and guarded_edits for V9")
    if trusted_layout:
        if panel not in ("ring","tile","paired"):
            raise ValueError("choose a physical connector contract")
        engine = apex
    else:
        engine = prism
        if panel in apex.STRUCTURED:
            panel = "cold"
    return engine.fit(anchor,device,seed,budgets,panel,engine.ARMS if arms is None else arms)
