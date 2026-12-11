"""CI pipeline critical-path & slack-shadow X-ray for NagoyAction (stdlib only).

Propagates earliest/latest timing waves through a job dependency DAG to expose
critical-path bottleneck jobs (zero slack) and shadowed parallel jobs waiting
behind them (positive slack).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List


def pipeline_xray(jobs: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Compute critical path, per-job slack, bottleneck jobs, and shadowed jobs."""
    if not isinstance(jobs, dict) or not jobs:
        raise ValueError("jobs must be a non-empty dict")

    needs_map: Dict[str, List[str]] = {}
    dur_map: Dict[str, float] = {}
    for name, spec in jobs.items():
        if not isinstance(name, str) or not name or not isinstance(spec, dict):
            raise ValueError(f"invalid job spec for {name!r}")
        needs = spec.get("needs", [])
        if not isinstance(needs, list) or any(not isinstance(n, str) or n not in jobs for n in needs):
            raise ValueError(f"job {name!r} has unknown or invalid needs")
        dur = spec.get("duration_s", 0.0)
        if type(dur) not in (int, float) or not math.isfinite(float(dur)) or float(dur) < 0.0:
            raise ValueError(f"job {name!r} duration_s must be finite and nonnegative")
        needs_map[name] = list(needs)
        dur_map[name] = float(dur)

    # Topological sort (Kahn)
    indeg = {n: len(needs_map[n]) for n in jobs}
    dependents: Dict[str, List[str]] = {n: [] for n in jobs}
    for n, deps in needs_map.items():
        for d in deps:
            dependents[d].append(n)

    queue = sorted(n for n, deg in indeg.items() if deg == 0)
    order: List[str] = []
    while queue:
        cur = queue.pop(0)
        order.append(cur)
        for nxt in dependents[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                queue.append(nxt)
        queue.sort()

    if len(order) != len(jobs):
        raise ValueError("job dependency graph contains a cycle")

    # Forward pass (earliest start / finish)
    es: Dict[str, float] = {}
    ef: Dict[str, float] = {}
    for n in order:
        start = max((ef[d] for d in needs_map[n]), default=0.0)
        es[n] = start
        ef[n] = start + dur_map[n]

    total_duration = max(ef.values())

    # Backward pass (latest start / finish)
    lf: Dict[str, float] = {}
    ls: Dict[str, float] = {}
    for n in reversed(order):
        finish = min((ls[nxt] for nxt in dependents[n]), default=total_duration)
        lf[n] = finish
        ls[n] = finish - dur_map[n]

    slack = {n: round(ls[n] - es[n], 9) for n in order}
    critical_jobs = [n for n in order if slack[n] <= 1e-9]
    shadowed_jobs = [n for n in order if slack[n] > 1e-9]

    return {
        "total_duration_s": round(total_duration, 9),
        "critical_jobs": critical_jobs,
        "shadowed_jobs": shadowed_jobs,
        "slack_s": slack,
    }
