"""D7: requests (synced) vs effective grants (device-local); sensitivity propagation."""


def combine_requests(requests):
    """requests: list of dicts {device, module, cap, verdict: 'request'|'deny'} synced from devices.
    Returns {(module, cap): 'requested'|'denied'}. Deny on conflict: any deny wins over any number of requests."""
    out = {}
    for r in requests:
        k = (r["module"], r["cap"])
        if r["verdict"] == "deny":
            out[k] = "denied"
        elif out.get(k) != "denied":
            out[k] = "requested"
    return out


def effective(module, sha, cap, provider, *, requests, approvals, revocations):
    """True only if ALL of:
      1. the combined request for (module, cap) is 'requested' (no device denied);
      2. a LOCAL approval (origin 'local' or 'policy-verified') is bound to exactly (sha, cap, provider);
      3. no revocation matching (module, cap, provider|any, sha|any) is absent from approval['seen_revocations']
         (a revocation the approver had not seen cancels the grant; clock-free).
    approvals: list of {module, sha, cap, provider, origin, seen_revocations:set}.
    revocations: list of {id, module, cap, provider|None, sha|None}."""
    if combine_requests(requests).get((module, cap)) != "requested":
        return False
    for a in approvals:
        if a["origin"] not in ("local", "policy-verified"):
            continue  # an approval that arrived by sync is just data
        if (a["module"], a["sha"], a["cap"], a["provider"]) != (module, sha, cap, provider):
            continue
        cancelled = False
        for rv in revocations:
            if rv["module"] == module and rv["cap"] == cap and rv.get("provider") in (None, provider) \
                    and rv.get("sha") in (None, sha) and rv["id"] not in a["seen_revocations"]:
                cancelled = True
        if not cancelled:
            return True
    return False


# ---- sensitivity propagation ----------------------------------------------------------------------
def effective_private(nodes):
    """nodes: {id: {'private': bool, 'derived': bool, 'derived_from': [ids]}}.
    Private if marked private, or if any source is private (transitively), or if derived with unknown/missing
    sources (fail closed). Fixpoint, so cycles are safe. Returns {id: bool}."""
    priv = {}
    for i, n in nodes.items():
        src = n.get("derived_from") or []
        priv[i] = bool(n.get("private")) or (bool(n.get("derived")) and (not src or any(x not in nodes for x in src)))
    changed = True
    while changed:
        changed = False
        for i, n in nodes.items():
            if not priv[i] and any(priv.get(x, True) for x in (n.get("derived_from") or [])):
                priv[i] = True
                changed = True
    return priv


def may_send_external(node_id, nodes):
    return not effective_private(nodes)[node_id]
