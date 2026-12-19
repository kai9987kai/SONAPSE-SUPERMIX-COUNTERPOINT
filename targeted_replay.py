"""Compatibility entry point for the benchmark's existing trusted-setup device API.

This adapter selects a previously registered policy. It is outside the studies.
No diagram is trusted by default. The caller must know the registered geometry
and its public port order before enabling it.
"""
from apex import replay as apex
from prism import replay as prism
from safe_replay import fit_safe as fit_safe


def fit(anchor, device, seed, budgets, panel="cold", arms=None, *, trusted_layout=False,
        guarded_edits=False):
    """Keep V7 by default and V8 with diagram trust. V9 needs both explicit flags.

    The public port order for a structured panel is apex.layout(seed, panel).
    An untrusted connector uses V7 Cold on the caller's *same device*. Its
    starting labels and eligible coordinates match every structured panel.
    Pass arms=["targeted"] to buy only that policy's questions.

    guarded_edits=True opts into V9 for Ring, Tile, Paired and the restricted
    Pulse, Blackout, Duplex and Rotary schedules. All corresponding devices
    must satisfy the stated connector contract. Partial repairs can lose pairs.
    """
    if type(trusted_layout) is not bool or type(guarded_edits) is not bool:
        raise ValueError("trusted_layout and guarded_edits must be Boolean")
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
