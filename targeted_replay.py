"""Compatibility entry point for the benchmark's existing trusted-setup device API.

This adapter selects a previously registered policy. It is outside both studies.
No diagram is trusted by default. The caller must know the registered geometry
and its public port order before enabling it.
"""
from apex import replay as apex
from prism import replay as prism


def fit(anchor, device, seed, budgets, panel="cold", arms=None, *, trusted_layout=False):
    """Keep V7 for existing schedules and opt into V8 only with an explicit contract.

    The public port order for a structured panel is apex.layout(seed, panel).
    An untrusted connector uses V7 Cold on the caller's *same device*. Its
    starting labels and eligible coordinates match every structured panel.
    Pass arms=["targeted"] to buy only that policy's questions.
    """
    if type(trusted_layout) is not bool:
        raise ValueError("trusted_layout must be a Boolean")
    if trusted_layout:
        if panel not in ("ring","tile","paired"):
            raise ValueError("choose a physical connector contract")
        engine = apex
    else:
        engine = prism
        if panel in apex.STRUCTURED:
            panel = "cold"
    return engine.fit(anchor,device,seed,budgets,panel,engine.ARMS if arms is None else arms)
