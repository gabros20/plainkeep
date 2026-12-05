"""R33: a path change is a plan. Carrier mode on top of the COPIED 0.9 model (v09/, never edited).

Replica10 changes four things in carrier mode, each behind a flag in Sim10.r10 so a test can switch it off:

  plan      a path change (collection rename, template change, a rename) is ONE ordinary plan of verified moves:
            every source is checked (present, header id = the planned id, destination free) before anything is
            written; the moves go out in one log segment; the contract (types/doc.md) changes in the same plan.
  chain     every move carries `former`: the record's former paths, each with the hash of the bytes moved away
            from it (so A->B->C keeps A after compaction drops the A->B move), plus `src`, `moved`, `plan`.
  late      a file whose id names a live record, at a path the log associates with that record (a former path, or
            the destination of a concurrent move) is judged against the record's copy at its target:
              bytes = the base moved away from that path, or = the target's bytes  -> a stray: into custody
              target still holds that base (unchanged since the move)             -> an EDIT: the target gets it
              otherwise                                                           -> a SIBLING (conflict copy)
            and the stray path is cleared through custody, never deleted. A copy no log explains (the bytes
            beat the log, or a Finder copy) is held for HOLD scans and only then becomes a `duplicate-id` item.
  rank      concurrent locations (two devices ran path plans for the same records) are resolved for the whole
            plan, never per record: the folder is the one the shown contract names (carrier mode converges the
            contract file to one version), the slug is the one a move changed; ties by plan id. 0.9 picks per
            record by (depth, sha(path)), which splits a collection between both folders.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "v09"))

import model as M                                    # noqa: E402
from histories import Sim                            # noqa: E402
from model import ALIVE, PH, Replica, folder, is_conflict, parse, rec_text, sha  # noqa: E402

R10 = dict(on=True, chain=True, late=True, rank=True, contract=True, hold=True, follow=True)
V09 = dict(on=False, chain=False, late=False, rank=False, contract=False, hold=False, follow=False)
HOLD = 4
MAX_FORMER = 16
MAX_TOMB_HASHES = 32


def slug_of(p):
    return p.rsplit("/", 1)[1]


def dir_of(p):
    return p.rsplit("/", 1)[0] if "/" in p else ""


class Replica10(Replica):
    @property
    def f10(self):
        return self.sim.r10

    # ------------------------------------------------------------ what the log says about a record's paths
    def contract_folder(self, typ="doc"):
        t = self.tree.get(f"types/{typ}.md")
        pr = parse(t) if t and not t.startswith(PH) else None
        if pr and pr[1].startswith("folder: "):
            return pr[1].split("\n")[0][len("folder: "):].strip()
        return None

    def contract_former(self, typ="doc"):
        """Former folders: those the contract lists, plus (amendment S2) the folder and former folders of every
        concurrent version of the contract the carrier kept as a conflict (held in custody as a sibling)."""
        out = set()
        texts = [self.tree.get(f"types/{typ}.md")]
        if self.f10.get("contract_sibs", True):
            texts += list(self.dev.sib.get(f"type-{typ}", {}).values())
        for t in texts:
            pr = parse(t) if t and not t.startswith(PH) else None
            for line in (pr[1].split("\n") if pr else []):
                if line.startswith("former: "):
                    out |= set(line[len("former: "):].split())
                elif line.startswith("folder: "):
                    out.add(line[len("folder: "):].strip())
        out.discard(self.contract_folder(typ))
        return out

    def loc_ops(self, rid):
        st = self.dev.st
        return {u: st.live[u] for u in st.view(rid).live.get("loc", {})}

    def known_paths(self, ops):
        """path -> hash of the bytes the log says left (or arrived at) that path."""
        out = {}
        for o in ops.values():
            if self.f10["chain"]:
                out.update(o.get("former", {}))
            elif o.get("src"):
                out[o["src"]] = o.get("moved")
        for o in ops.values():
            if o.get("moved"):
                out.setdefault(o["w"]["loc"], o["moved"])
        return out

    @staticmethod
    def rank(o):
        return (o.get("plan") or o["dot"], o["w"]["loc"])

    def target(self, rid, ops):
        v = self.dev.st.view(rid)
        vals = {o["w"]["loc"] for o in ops.values()}
        if len(vals) <= 1 or not self.f10["rank"]:
            return v.loc
        best = max(ops.values(), key=self.rank)
        fold, slug = dir_of(best["w"]["loc"]), slug_of(best["w"]["loc"])
        if self.f10["contract"] and rid.startswith("d"):
            cf = self.contract_folder()
            if cf:
                fold = cf
        # the slug: the one a move changed relative to the paths every concurrent history shares
        hist = [set(o.get("former", {})) | ({o["src"]} if o.get("src") else set()) for o in ops.values()]
        common = set.intersection(*hist) if hist else set()
        base = {slug_of(p) for p in common}
        changed = [o for o in ops.values() if base and slug_of(o["w"]["loc"]) not in base]
        if changed:
            slug = slug_of(max(changed, key=self.rank)["w"]["loc"])
        return f"{fold}/{slug}"

    def new_plan(self):
        return f"P{self.sim.rng.getrandbits(48):012x}"

    def move_op(self, rid, loc, src, t, plan):
        d = self.dev
        v = d.st.view(rid)
        ops = self.loc_ops(rid)
        former = {}
        if self.f10["chain"]:
            former = self.known_paths(ops)
            former[src] = sha(t)
            former.pop(loc, None)
            while len(former) > MAX_FORMER:
                former.pop(next(iter(former)))
        return self.mk(rid, "move", {"loc": loc, "exist": ALIVE},
                       {"loc": list(ops), **self.ex_ctx(v)}, src=src, moved=sha(t), former=former, plan=plan)

    def _place(self, rid, src, loc):
        d = self.dev
        t = self.tree.pop(src)
        d.self_removed.add(src)
        d.proj.pop(src, None)
        self.write(loc, t)
        d.proj[loc] = (rid, sha(t))
        d.index[rid] = loc
        d.ktext.setdefault(rid, {})[sha(t)] = t

    def _custody(self, p):
        d = self.dev
        d.custody.append((p, self.tree.pop(p)))
        d.self_removed.add(p)
        d.proj.pop(p, None)

    def publish_chunks(self, ops):
        """A plan's outbox can exceed one segment (PKJ1: 64 operations, 32 KiB): consecutive segments."""
        chunk, size = [], 0
        for o in ops:
            n = len(M.canon(o)) + 64
            if chunk and (len(chunk) == M.wire.MAX_OPS or size + n > M.wire.MAX_SEG - 1024):
                self.publish(chunk)
                self.dev.stat("path_plan_extra_segments")
                chunk, size = [], 0
            chunk.append(o)
            size += n
        if chunk:
            self.publish(chunk)

    def delete_op(self, rid, via, removed=None, ctx=None):
        """As 0.9, but the hashes a tombstone lists are capped (S8): a record saved a hundred times in a year
        made a delete of 5.6 KB, over PKJ1's 4 KiB operation limit, and the engine could not delete it."""
        if not self.f10.get("cap_hashes", True):
            return super().delete_op(rid, via, removed, ctx)
        d = self.dev
        v = d.st.view(rid)
        recent = list(d.ktext.get(rid, {}))[-MAX_TOMB_HASHES:]
        hashes = sorted(set(recent) | set(list(d.sib.get(rid, {}))[-8:]) | ({removed} if removed else set()))
        us = self.publish([self.mk(rid, "delete", {"exist": M.TOMB}, ctx if ctx is not None else self.ex_ctx(v),
                                   hashes=hashes, removed=removed, via=via)])
        d.stat("deletes_" + via)
        self.sim.on_delete(self, rid, via)
        return us

    # ------------------------------------------------------------ verbs
    def act_move(self, rid, loc, plan=None):
        if self.mode != "carrier" or not self.f10["on"]:
            return super().act_move(rid, loc)
        return self.act_path_plan([(rid, loc)], plan=plan) is not None

    def act_path_plan(self, moves, contract=None, plan=None):
        """One plan of verified moves (and the contract change). Refused whole, before any write, if any
        source is not where the index says, holds another id, or a destination is taken."""
        d = self.dev
        dests, srcs = set(), {}
        for rid, loc in moves:
            v = d.st.view(rid)
            old = d.index.get(rid)
            if not v.alive or old is None or old not in self.tree or old == loc:
                return None
            t = self.tree[old]
            if t.startswith(PH):
                t = self.tree[old] = t[len(PH):]
                d.stat("materialized_before_move")
            pr = parse(t)
            if not pr or pr[0] != rid or loc in self.tree or loc in dests:
                d.stat("path_plan_refused")
                return None
            dests.add(loc)
            srcs[rid] = (old, t)
        plan = plan or self.new_plan()
        self.publish_chunks([self.move_op(rid, loc, srcs[rid][0], srcs[rid][1], plan) for rid, loc in moves])
        for rid, loc in moves:
            self._place(rid, srcs[rid][0], loc)
        if contract is not None:
            old = self.contract_folder()
            former = sorted((self.contract_former() | {old}) - {contract, None})
            self.write("types/doc.md", rec_text("type-doc", f"folder: {contract}\nformer: {' '.join(former)}"))
        d.stat("path_plans")
        d.stat("path_plan_moves", len(moves))
        return plan

    # ------------------------------------------------------------ the scan: late edits at former paths
    def scan_carrier(self, files, ph, dirs, by_rid):
        if not self.f10["late"]:
            return super().scan_carrier(files, ph, dirs, by_rid)
        d = self.dev
        if not hasattr(d, "hold"):
            d.hold, d.dup_hold = {}, {}
        skip = set()
        for rid, paths in sorted(by_rid.items()):
            v = d.st.view(rid)
            ops = self.loc_ops(rid) if v.alive else {}
            if not ops:
                continue
            paths = sorted(paths)
            tgt = self.target(rid, ops)
            kp = self.known_paths(ops)
            kp.pop(tgt, None)
            vals = {o["w"]["loc"] for o in ops.values()}
            if paths == [tgt]:
                d.hold.pop(rid, None)
                if len(vals) > 1:
                    self.settle_loc(rid, tgt, ops)
                continue
            ref = tgt if tgt in paths else None
            explained = [p for p in paths if p in kp and p != ref]
            if ref is None and explained and (len(vals) > 1 or len(explained) == len(paths)):
                k = d.hold.setdefault(rid, d.scans)
                if len(vals) > 1 or d.scans - k >= HOLD or len(explained) > 1:
                    # nothing at the target here: move the best copy there (an edited copy first)
                    src = sorted(explained, key=lambda p: (sha(self.tree[p]) != kp[p], p))[-1]
                    if self.tree.get(tgt) is None:
                        o = self.move_op(rid, tgt, src, self.tree[src], self.new_plan())
                        self.publish([o])
                        self._place(rid, src, tgt)
                        d.stat("late_copy_moved_to_target")
                        files.pop(src, None)
                        files[tgt] = (rid, self.tree[tgt])
                        ref, paths = tgt, sorted(set(paths) - {src} | {tgt})
                        explained = [p for p in explained if p != src]
                        ops = self.loc_ops(rid)
                if ref is None:
                    skip.update(explained)
                    d.stat("late_copy_waits_for_target")
                    continue
            if ref is None:
                ix = d.index.get(rid)
                ref = ix if ix in paths and ix not in kp else None
            if ref is None:
                continue
            d.hold.pop(rid, None)
            for p in explained:
                self.judge(rid, p, kp[p], ref, files)
                skip.add(p)
            for p in paths:
                if p == ref or p in explained:
                    continue
                k = d.dup_hold.setdefault((rid, p), d.scans)  # a copy no log explains
                if not self.f10["hold"] or d.scans - k >= HOLD:
                    self.review("duplicate-id", p, rid)
                else:
                    d.stat("unexplained_copy_held")
                skip.add(p)
            if len(vals) > 1 and ref == tgt and all(q == tgt or q in skip for q in paths):
                self.settle_loc(rid, tgt, self.loc_ops(rid))
        for p in skip:
            files.pop(p, None)
        by2 = {}
        for p, (fid, t) in files.items():
            if not is_conflict(p):
                by2.setdefault(fid, []).append(p)
        super().scan_carrier(files, ph, dirs, by2)
        if self.f10["follow"]:
            self.follow_up(by2)

    def follow_up(self, by_rid):
        """A record of the type still in a former collection folder (created, or moved, concurrently with the
        path plan, so the plan did not name it) is moved by a follow-up plan, by any engine that sees it."""
        d = self.dev
        cf, former = self.contract_folder(), self.contract_former()
        if not cf or not former:
            return
        moves = []
        for rid, paths in sorted(by_rid.items()):
            if not rid.startswith("d") or len(paths) != 1:
                continue
            v = d.st.view(rid)
            ops = self.loc_ops(rid) if v.alive else {}
            p = paths[0]
            if len({o["w"]["loc"] for o in ops.values()}) != 1 or v.loc != p or d.index.get(rid) != p:
                continue
            if dir_of(p) in former and dir_of(p) != cf and f"{cf}/{slug_of(p)}" not in self.tree:
                moves.append((rid, f"{cf}/{slug_of(p)}"))
        if moves and self.act_path_plan(moves):
            d.stat("follow_up_moves", len(moves))

    def judge(self, rid, p, base, ref, files):
        d = self.dev
        t, cur = self.tree[p], self.tree[ref]
        if sha(t) in (base, sha(cur)):
            d.stat("stray_unchanged_to_custody")
        elif sha(cur) == base:
            d.custody.append((ref, cur))                    # the displaced bytes, kept
            self.write(ref, t)
            files[ref] = (rid, t)
            d.ktext.setdefault(rid, {})[sha(t)] = t
            d.stat("late_edit_applied")
        else:
            body = parse(t)[1]
            cp = f"{dir_of(ref)}/{slug_of(ref)[:-3]}--conflict-{sha(body)[:16]}.md"
            if cp not in self.tree:
                self.write(cp, t)
            files[cp] = (rid, t)
            d.stat("late_edit_sibling")
        self._custody(p)
        d.stat("stray_path_cleared")

    def settle_loc(self, rid, tgt, ops):
        """The record's concurrent locations are resolved: one move that supersedes all of them."""
        d = self.dev
        v = d.st.view(rid)
        former = self.known_paths(ops) if self.f10["chain"] else {}
        former.pop(tgt, None)
        t = self.tree[tgt]
        self.publish([self.mk(rid, "move", {"loc": tgt, "exist": ALIVE}, {"loc": list(ops), **self.ex_ctx(v)},
                              src=None, moved=sha(t), former=former, plan="settle")])
        d.stat("concurrent_locations_settled")


class Sim10(Sim):
    def __init__(self, seed, mode="carrier", r10=None, **kw):
        super().__init__(seed, mode, **kw)
        self.r10 = dict(R10 if r10 is None else r10)
        cls = Replica10 if self.r10["on"] else Replica
        self.reps = [cls(self, "A"), cls(self, "B"), cls(self, "C", kind="phone")]
        for r in self.reps:
            r.adapter = self.adapter and mode == "carrier"
        self.carrier = M.Carrier(self, "log" if mode == "managed" else "all")


def path_plan(rep, moves, contract=None):
    """A path change. Redesign: one plan. 0.9 baseline: the same moves as plain verified moves, one by one."""
    if isinstance(rep, Replica10) and rep.f10["on"]:
        return rep.act_path_plan(moves, contract)
    ok = 0
    for rid, loc in moves:
        ok += bool(rep.act_move(rid, loc))
    if contract is not None and rep.mode == "carrier":
        rep.write("types/doc.md", rec_text("type-doc", f"folder: {contract}"))
    return ok


# ------------------------------------------------------------ measurement
def copies(rep):
    out = {}
    for p, t in rep.tree.items():
        if not p.endswith(".md") or p.startswith("plainkeep/") or is_conflict(p) or t.startswith(PH):
            continue
        pr = parse(t)
        if pr:
            out.setdefault(pr[0], []).append(p)
    return out


def measure(sim, rids, edits, old_dir):
    """edits: {rid: text} made late at a former path. Counts on every replica after settling."""
    out = {"dup_ids": 0, "old_paths_back": 0, "edit_not_in_record": 0, "edit_lost": 0, "edit_as_sibling": 0,
           "misplaced": 0}
    for r in sim.reps:
        cp = copies(r)
        cf = r.contract_folder() if isinstance(r, Replica10) else None
        for rid in rids:
            ps = cp.get(rid, [])
            out["dup_ids"] += len(ps) > 1
            out["old_paths_back"] += sum(1 for p in ps if p.startswith(old_dir + "/"))
            if cf and ps and any(not p.startswith(cf + "/") for p in ps):
                out["misplaced"] += 1
        for rid, txt in edits.items():
            ix = r.dev.index.get(rid)
            shown = ix and r.tree.get(ix) and parse(r.tree[ix]) and parse(r.tree[ix])[1] == txt
            anywhere_file = any(parse(t) and parse(t)[1] == txt for p, t in r.tree.items() if p.endswith(".md"))
            sib = any(parse(t) and parse(t)[1] == txt for t in r.dev.sib.get(rid, {}).values())
            if not shown:
                out["edit_not_in_record"] += 1
            if sib and not shown:
                out["edit_as_sibling"] += 1
            if not anywhere_file and not sib:
                out["edit_lost"] += 1
    out["review_items"] = sorted({k for r in sim.reps for k, key, rid in r.dev.review})
    return out
