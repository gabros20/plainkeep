"""Random carrier-mode histories for R33: path plans (collection renames, renames) while devices go offline for
long stretches, edit at former paths, create in old folders, sync partially (bytes before the log, the log
before bytes, torn segments), Finder-move and Finder-delete. Compaction on.

Invariants after settling (besides the 0.9 ones in v09/histories.py check(): convergence, no lost write, no
delete without intent, no resurrection):
  no_dup       no replica holds two non-conflict files with one id
  placed       every doc record is in the folder its contract names (redesign only: 0.9 has no such rule)
"""
import random

from paths10 import HOLD, R10, Sim10, copies, path_plan  # noqa: I001  (puts v09/ on the path)
from model import PH, is_conflict, parse, rec_text

FOLDER_POOL = ("docs", "wiki", "kb", "notes", "pages", "ref")


class Hist33(Sim10):
    def __init__(self, seed, r10=None, adapter=False, finder_moves=True):
        super().__init__(seed, "carrier", r10, adapter=adapter, auto_compact=True)
        self.finder_moves = finder_moves
        self.ndoc = 0
        self.plans = self.refused = 0
        self.finder_moved = set()

    def up33(self):
        return [r for r in self.reps if r.online and r.cx() == self.main_cx and r.cx() in r.devs
                and r.dev.bootstrapped]

    def doc_files(self, r):
        return sorted(p for p, t in r.tree.items() if p.endswith(".md") and not p.startswith("plainkeep/")
                      and not p.startswith("types/") and not is_conflict(p) and not t.startswith(PH) and parse(t))

    def contract(self, r):
        t = r.tree.get("types/doc.md")
        pr = parse(t) if t else None
        return pr[1].split("\n")[0][len("folder: "):] if pr else "docs"

    def step(self):
        self.t += 1
        rng = self.rng
        acts = ["sync"] * 30 + ["tick"] * 22 + ["edit"] * 14 + ["create"] * 4 + ["plan"] * 2 + ["rename"] * 3 + \
            ["airplane"] * 3 + ["finder_move"] * 1 + ["finder_delete"] * 1 + ["review"] * 2
        a = rng.choice(acts)
        if a == "finder_move" and not self.finder_moves:
            a = "edit"
        self.count("act_" + a)
        if a == "sync":
            cands = [r for r in self.reps if r.online and r.name not in self.airplane]
            if cands:
                self.carrier.sync(rng.choice(cands), frac=rng.choice([0.3, 0.6, 1.0]), torn=0.1)
            return
        if a == "tick":
            rng.choice(self.reps).tick()
            return
        if a == "airplane":
            n = rng.choice(["B", "C", "C"])
            if n in self.airplane:
                self.airplane.discard(n)
            else:
                self.airplane.add(n)
            return
        ups = self.up33()
        if not ups:
            return
        r = rng.choice(ups)
        files = self.doc_files(r)
        if a == "edit" and files:
            p = rng.choice(files)
            rid, base = parse(r.tree[p])
            self.supersede(rid, base)
            r.write(p, rec_text(rid, self.new_text(rid, r.name)))
        elif a == "create":
            self.ndoc += 1
            rid = f"d{self.ndoc}"
            r.act_create(rid, self.new_text(rid, r.name), f"{self.contract(r)}/{rid}.md")
        elif a == "plan":
            cur = self.contract(r)
            new = rng.choice([f for f in FOLDER_POOL if f != cur])
            st = r.dev.st
            moves = [(rid, f"{new}/{p.rsplit('/', 1)[1]}") for rid, p in sorted(r.dev.index.items())
                     if rid.startswith("d") and st.view(rid).alive and p in r.tree and p.startswith(cur + "/")]
            self.plans += 1
            if not moves or not path_plan(r, moves, contract=new):
                self.refused += 1
        elif a == "rename" and files:
            p = rng.choice(files)
            rid = parse(r.tree[p])[0]
            q = f"{p.rsplit('/', 1)[0]}/{rid}-{rng.randrange(100)}.md"
            r.act_move(rid, q)
        elif a == "finder_move" and files:
            p = rng.choice(files)
            rid = parse(r.tree[p])[0]
            q = f"{rng.choice(FOLDER_POOL)}/{p.rsplit('/', 1)[1]}"
            if q not in r.tree:
                r.write(q, r.tree.pop(p))
                self.finder_moved.add(rid)
        elif a == "finder_delete" and files:
            p = rng.choice(files)
            rid = parse(r.tree[p])[0]
            self.finder_intent.add(rid)
            self.finder_t[rid] = self.t
            self.supersede_file(r, p)
            del r.tree[p]
        elif a == "review":
            self.answer_reviews(r, everything=False)

    def run33(self, steps):
        a = self.reps[0]
        a.tick()
        a.act_create("type-doc", "folder: docs", "types/doc.md")
        for _ in range(8):
            self.ndoc += 1
            rid = f"d{self.ndoc}"
            a.act_create(rid, self.new_text(rid, "A"), f"docs/{rid}.md")
        for _ in range(4):
            for r in self.reps:
                self.carrier.sync(r)
                r.tick()
        for _ in range(steps):
            self.step()
        rounds = self.settle_all()
        for _ in range(HOLD + 2):                      # a held copy becomes an item HOLD scans after it is seen
            for r in self.reps:
                self.carrier.sync(r)
                r.tick()
        v = self.check(rounds)
        dups = dup_items = silent_dups = misplaced = 0
        for r in self.reps:
            items = {(rid, key) for k, key, rid in r.dev.review if k == "duplicate-id"}
            dup_items += len(items)
            cf = r.contract_folder() if self.r10["on"] else None
            for rid, ps in copies(r).items():
                if len(ps) > 1:
                    dups += 1
                    keep = r.dev.index.get(rid)
                    if any(p != keep and (rid, p) not in items for p in ps):
                        silent_dups += 1               # two files, one id, and nothing tells the person
                # placement: the log puts the record outside its contract's folder (a Finder move, which the
                # log never sees, is the person's choice and not counted)
                vw = r.dev.st.view(rid)
                vl = vw.loc
                if cf and vw.alive and rid.startswith("d") and rid not in self.finder_moved and ps == [vl] and \
                        not vl.startswith(cf + "/"):
                    misplaced += 1
        return {"violations": v, "dups": dups, "dup_items": dup_items, "silent_dups": silent_dups,
                "misplaced": misplaced, "plans": self.plans, "refused": self.refused, "rounds": rounds}


def run_many(n, r10=None, seed0=0, steps=(60, 160), adapter=None, finder_moves=True):
    agg, out = {}, {"histories": n, "violating": 0, "with_dups": 0, "dups": 0, "dup_items": 0, "silent_dups": 0,
                    "misplaced": 0,
                    "with_misplaced": 0, "plans": 0, "refused": 0, "examples": []}
    for i in range(n):
        rng = random.Random(77_000 + seed0 + i)
        s = Hist33(seed0 + i, r10, adapter=(i % 2 == 1) if adapter is None else adapter, finder_moves=finder_moves)
        res = s.run33(rng.randint(*steps))
        if res["violations"]:
            out["violating"] += 1
            if len(out["examples"]) < 4:
                out["examples"].append((seed0 + i, res["violations"][:2]))
        out["with_dups"] += res["dups"] > 0
        out["with_misplaced"] += res["misplaced"] > 0
        for k in ("dups", "dup_items", "silent_dups", "misplaced", "plans", "refused"):
            out[k] += res[k]
        for k, c in s.stats().items():
            agg[k] = agg.get(k, 0) + c
    keys = ("late_edit_applied", "late_edit_sibling", "stray_unchanged_to_custody", "stray_path_cleared",
            "late_copy_moved_to_target", "late_copy_waits_for_target", "unexplained_copy_held",
            "concurrent_locations_settled", "follow_up_moves", "path_plans", "path_plan_moves", "path_plan_refused",
            "segments_pruned", "ckpt_gap_filled", "carrier_conflict_files", "carrier_conflicts_imported",
            "ops_dropped_by_compaction")
    out["stats"] = {k: agg.get(k, 0) for k in keys}
    return out


if __name__ == "__main__":
    import sys
    import time
    from paths10 import V09
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    t0 = time.time()
    for lab, f in (("v09", V09), ("r10", R10)):
        print(lab, run_many(n, f))
    print("seconds", round(time.time() - t0, 1))
