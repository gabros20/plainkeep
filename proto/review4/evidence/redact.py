"""R22 · Redaction removes a line from the CURRENT projection; PURGE is a separate operation over the stores.

A replica of one note holds the places bytes live:
  current     the merged note (what every projection reads)
  log         hash-chained entries; each entry commits to its payload by DIGEST (chain = H(prev, seq,
              payload digest)), so a payload can later be rewritten without breaking the chain
  snapshots   full copies taken every `snap_every` puts (compaction bases)
  custody     copies held during relocation (R14 custody)
  conflicts   conflict copies (siblings) of the note
  backups     generations; `reachable` False = offline media (a USB disk in a drawer)
REDACT (PKF §17, unchanged): append `redacts:^id`; the merged Evidence drops the line in every copy.
  Nothing else changes: the bytes stay in log, snapshots, custody, conflict copies and backups.
PURGE(line id) (new, separate, logged as its own operation `purge`, replicated):
  1. requires a redaction of that line in the current projection (purging un-redacted text would be
     undone by the next merge);
  2. rewrites every reachable payload by removing the exact line(s) ending in ` ^id`: log payloads
     (entry keeps its original digest + a `purged` mark naming the purge op; verification accepts a
     payload that differs from its digest only under a logged purge naming that line), snapshots,
     custody files, conflict copies, reachable backups;
  3. remembers the purged id, so payloads that ARRIVE later (from a peer that has not purged yet) are
     purged on receipt, before they are stored;
  4. reports what it could not reach (offline backups, peers not yet synced) as pending.
"""
import hashlib
import re

import cite


def H(*parts):
    return hashlib.sha256("\x1f".join(str(p) for p in parts).encode()).hexdigest()


def strip_line(text, lid):
    return "\n".join(ln for ln in text.split("\n") if not re.search(r" \^" + re.escape(lid) + r"\s*$", ln))


class Replica:
    def __init__(self, name, snap_every=3):
        self.name = name
        self.current = ""
        self.log = []            # {"seq","prev","digest","payload","purged","chain"}
        self.snapshots = []
        self.custody = {}
        self.conflicts = {}
        self.backups = []        # {"id","reachable","files"}
        self.purged_ids = set()
        self.purge_ops = []
        self.snap_every = snap_every

    # ---- writes -----------------------------------------------------------------------------------
    def _append(self, payload, purged=()):
        prev = self.log[-1]["chain"] if self.log else ""
        seq = len(self.log)
        d = H(payload)
        e = {"seq": seq, "prev": prev, "digest": d, "payload": payload, "purged": list(purged), "chain": H(prev, seq, d)}
        self.log.append(e)
        if seq % self.snap_every == self.snap_every - 1:
            self.snapshots.append({"at": seq, "text": self.current})

    def put(self, text):
        self.current = text
        self._append(text)

    def receive(self, text):
        """A peer's version arrives: merge Evidence by union (redactions apply), store the payload."""
        mine = projections_evidence(self.current)
        theirs = projections_evidence(text)
        merged, _ = cite.merge(mine, theirs)
        head = self.current.split("## Evidence")[0] if "## Evidence" in self.current else text.split("## Evidence")[0]
        incoming = text
        for lid in self.purged_ids:          # purge on receipt
            incoming = strip_line(incoming, lid)
        self._append(incoming)
        self.current = head + "## Evidence\n" + "\n".join(merged) + "\n"
        return incoming != text

    def redact(self, date, lid, reason, rid):
        line = cite.make_redaction(date, lid, reason, lid=rid)
        merged, _ = cite.merge(projections_evidence(self.current), [line])
        head = self.current.split("## Evidence")[0]
        self.put(head + "## Evidence\n" + "\n".join(merged) + "\n")

    # ---- where the bytes are ------------------------------------------------------------------------
    def holders(self, needle):
        out = []
        if needle in self.current:
            out.append("current")
        out += [f"log:{e['seq']}" for e in self.log if e["payload"] and needle in e["payload"]]
        out += [f"snapshot:{s['at']}" for s in self.snapshots if needle in s["text"]]
        out += [f"custody:{p}" for p, t in self.custody.items() if needle in t]
        out += [f"conflict:{p}" for p, t in self.conflicts.items() if needle in t]
        for b in self.backups:
            out += [f"backup:{b['id']}:{p}" + ("" if b["reachable"] else "(offline)") for p, t in b["files"].items() if needle in t]
        return out

    def verify_chain(self):
        prev = ""
        for e in self.log:
            if e["chain"] != H(prev, e["seq"], e["digest"]) or e["prev"] != prev:
                return False
            if H(e["payload"]) != e["digest"]:
                ok = e["purged"] and all(p in {op["line"] for op in self.purge_ops} for p in e["purged"])
                if not ok:
                    return False
            prev = e["chain"]
        return True

    # ---- purge ------------------------------------------------------------------------------------
    def purge(self, lid, op_id="p1"):
        redacted = {p["target"] for p in map(cite.parse_line, projections_evidence(self.current))
                    if p and p["kind"] == "redact"}
        if lid not in redacted:
            raise ValueError("purge needs a redaction of the line first")
        if any(re.search(r" \^" + lid + r"\s*$", ln) for ln in self.current.split("\n")):
            raise ValueError("line still in the current projection")
        self.purged_ids.add(lid)
        self.purge_ops.append({"id": op_id, "line": lid})
        pending = []
        for e in self.log:
            if e["payload"] and re.search(r" \^" + lid, e["payload"]):
                e["payload"] = strip_line(e["payload"], lid)
                e["purged"].append(lid)
        for s in self.snapshots:
            s["text"] = strip_line(s["text"], lid)
        for p in list(self.custody):
            self.custody[p] = strip_line(self.custody[p], lid)
        for p in list(self.conflicts):
            self.conflicts[p] = strip_line(self.conflicts[p], lid)
        for b in self.backups:
            if b["reachable"]:
                b["files"] = {p: strip_line(t, lid) for p, t in b["files"].items()}
            else:
                pending.append(f"backup:{b['id']} (offline)")
        # the purge itself is logged (its payload names only the line id)
        self._append(f"purge ^{lid}")
        return pending


def projections_evidence(text):
    if "## Evidence" not in text:
        return []
    return [ln for ln in text.split("## Evidence", 1)[1].split("\n") if ln.strip()]
