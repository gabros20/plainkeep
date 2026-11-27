"""Random 3-replica histories over the R1/R4 model, with ground truth and the four invariants.

Invariants checked after settling:
  converge   every replica: same operation set, same vault files (and same rows)
  no_loss    every user write is a value in the final log (plainkeep mode) or in a file (carrier mode),
             unless an operation that saw it superseded it (a later edit by the same person, a delete
             that listed it)
  no_delete  every tombstone answers a user's delete intent; every record that is gone has a tombstone
  no_resurrect  no value causally after a tombstone without a restore op on the path; in carrier mode
             no file shows bytes a live tombstone lists
"""
import random

from causal import (ALIVE, AMENDED, FOLDERS, PH, TOMB, Carrier, Replica, canon, folder, is_conflict,
                    parse, rec_text, sha)


class Sim:
    def __init__(self, seed, mode="plainkeep", flags=None, settle=3):
        self.rng = random.Random(seed)
        self.seed, self.mode, self.t, self.settle = seed, mode, 0, settle
        self.flags = dict(AMENDED if flags is None else flags)
        self.reps = [Replica(self, n) for n in "ABC"]
        self.carrier = Carrier(self, "log" if mode == "plainkeep" else "all")
        self.nid = self.ntext = self.nrow = 0
        self.texts = {}            # rid -> {text: status}  status: live | user_superseded
        self.rows = {}             # rid -> set(values)
        self.deleted_intent = set()
        self.finder_intent = set()
        self.restored = set()
        self.ops_seen = 0
        self.counts = {}
        self.airplane = set()
        self.at_risk = set()       # dots held only by a device whose state was then lost

    def count(self, k, n=1):
        self.counts[k] = self.counts.get(k, 0) + n

    # hooks from the engine
    def record_op(self, rep, o):
        self.ops_seen += 1

    def note_mass(self, rep, rids):
        self.count("mass_or_scope_reviews")

    def truth_restored(self, rid, body):
        self.restored.add(rid)

    # ------------------------------------------------------------ helpers
    def up(self):
        return [r for r in self.reps if r.online and r.head == "main" and r.dev.bootstrapped]

    def new_text(self, rid, who):
        self.ntext += 1
        t = f"{rid} T{self.ntext} by {who}"
        self.texts.setdefault(rid, {})[t] = "live"
        return t

    def main_files(self, r):
        return sorted(p for p, t in r.tree.items() if p.endswith(".md") and not p.startswith("plainkeep/")
                      and not is_conflict(p) and not t.startswith(PH) and parse(t))

    def supersede_file(self, r, p):
        """The person replaces the text they see at p: that text is superseded by someone who saw it."""
        t = r.tree.get(p)
        if t and not t.startswith(PH) and parse(t):
            rid, body = parse(t)
            if body in self.texts.get(rid, {}):
                self.texts[rid][body] = "user_superseded"

    # ------------------------------------------------------------ actions
    def step(self):
        self.t += 1
        rng = self.rng
        ups = self.up()
        acts = ["sync"] * 24 + ["tick"] * 20 + ["edit"] * 10 + ["ext_edit"] * 8 + ["create"] * 5 + \
               ["delete"] * 4 + ["finder_delete"] * 4 + ["move"] * 3 + ["finder_move"] * 3 + \
               ["restore"] * 4 + ["row"] * 6 + ["row_del"] * 2 + ["backup"] * 2 + ["stale"] * 3 + \
               ["device_loss"] * 2 + ["airplane"] * 2 + ["retire"] * 2 + ["snapshot"] * 3 + ["compact"] * 3 + \
               ["rewind"] * 2 + ["dup"] * 2 + ["review"] * 2 + ["mass_delete"] * 1
        if self.mode == "plainkeep":
            acts += ["revert"] * 2 + ["resolve"] * 3 + ["branch"] * 2 + ["branch_back"] * 3
        else:
            acts += ["placeholder"] * 3 + ["rehydrate"] * 3 + ["exclude"] * 1 + ["include"] * 2
        a = rng.choice(acts)
        if a == "branch_back":
            away = [r for r in self.reps if r.head != "main"]
            if away:
                self.switch_back(rng.choice(away))
            return a
        if a == "sync":
            cands = [r for r in self.reps if r.online and r.name not in self.airplane]
            if cands:
                self.carrier.sync(rng.choice(cands), frac=rng.choice([0.3, 0.6, 1.0]), torn=0.1)
            return a
        if a == "rewind":
            ms = sorted({p.split("/")[2] for p in self.carrier.cloud if p.startswith("plainkeep/log/")})
            if ms:
                self.carrier.rewind(rng.choice(ms), rng.randint(1, 3))
            return a
        if a == "dup":
            self.carrier.dup(rng)
            return a
        if a == "tick":
            cands = [r for r in self.reps if r.online and r.head == "main"]
            if cands:
                rng.choice(cands).tick()
            return a
        if not ups:
            return a
        r = rng.choice(ups)
        st = r.dev.store
        alive = [x for x in st.rids() if st.view(x).alive and not x.startswith("row")]
        files = self.main_files(r)
        if a == "tick":
            r.tick()
        elif a == "edit" and alive:
            rid = rng.choice(alive)
            if self.mode == "plainkeep":
                v = st.view(rid)
                base = r.dev.based.get(rid, v.main)
                if base in self.texts.get(rid, {}):
                    self.texts[rid][base] = "user_superseded"
                r.act_put(rid, self.new_text(rid, r.name))
            else:
                ps = [p for p in files if parse(r.tree[p])[0] == rid]
                if ps:
                    self.supersede_file(r, ps[0])
                    r.write(ps[0], rec_text(rid, self.new_text(rid, r.name)))
        elif a == "ext_edit" and files:
            p = rng.choice(files)
            rid = parse(r.tree[p])[0]
            self.supersede_file(r, p)
            r.write(p, rec_text(rid, self.new_text(rid, r.name)))
        elif a == "create":
            self.nid += 1
            rid = f"n{self.nid}"
            r.act_create(rid, self.new_text(rid, r.name), f"{rng.choice(FOLDERS)}/{rid}.md")
        elif a == "delete" and alive:
            rid = rng.choice(alive)
            if r.act_delete(rid):
                self.deleted_intent.add(rid)
        elif a in ("finder_delete", "mass_delete") and files:
            k = 1 if a == "finder_delete" else rng.randint(22, 26)
            for p in rng.sample(files, min(k, len(files))):
                self.finder_intent.add(parse(r.tree[p])[0])
                self.supersede_file(r, p)                # the person saw what they deleted
                del r.tree[p]
        elif a == "move" and alive:
            rid = rng.choice(alive)
            r.act_move(rid, f"{rng.choice(FOLDERS)}/{rid}.md")
        elif a == "finder_move" and files:
            p = rng.choice(files)
            rid = parse(r.tree[p])[0]
            q = f"{rng.choice(FOLDERS)}/{rid}.md"
            if q != p and q not in r.tree:
                r.write(q, r.tree.pop(p))
        elif a == "restore":
            dead = [x for x in st.rids() if not st.view(x).alive and st.view(x).tombs and not x.startswith("row")]
            if dead:
                r.act_restore(rng.choice(dead))
        elif a == "revert" and alive:
            rid = rng.choice(alive)
            v = st.view(rid)
            if v.main in self.texts.get(rid, {}):
                self.texts[rid][v.main] = "user_superseded"
            r.act_revert(rid)
        elif a == "resolve" and alive:
            rid = rng.choice(alive)
            v = st.view(rid)
            if v.sibs:
                for x in [v.main] + v.sibs:
                    if x in self.texts.get(rid, {}):
                        self.texts[rid][x] = "user_superseded"
                r.act_resolve(rid)
        elif a == "row":
            rows = [x for x in st.rids() if x.startswith("row") and st.view(x).alive]
            if rows and rng.random() < 0.7:
                rid = rng.choice(rows)
            else:
                self.nrow += 1
                rid = f"row{self.nrow}"
            self.ntext += 1
            val = f"{rid}=V{self.ntext}"
            self.rows.setdefault(rid, set()).add(val)
            r.act_row(rid, val)
        elif a == "row_del":
            rows = [x for x in st.rids() if x.startswith("row") and st.view(x).alive]
            if rows:
                rid = rng.choice(rows)
                if r.act_row_delete(rid):
                    self.deleted_intent.add(rid)
        elif a == "backup":
            r.backups.append({p: t for p, t in r.tree.items() if p.endswith(".md") and not p.startswith("plainkeep/")
                              and not t.startswith(PH)})
        elif a == "stale" and r.backups:
            snap = rng.choice(r.backups)
            for p, t in snap.items():
                rid = parse(t)[0] if parse(t) else None
                if rid is None or is_conflict(p):
                    continue
                if self.mode == "carrier" and (st.view(rid).alive or
                                               any(parse(x) and parse(x)[0] == rid for x in r.tree.values())):
                    continue                             # carrier mode: only bytes of deleted records (see RESULTS)
                if r.tree.get(p) != t and rng.random() < 0.5:
                    self.supersede_file(r, p) if self.mode == "plainkeep" else None
                    r.write(p, t)
                    self.count("stale_files_written")
        elif a == "device_loss":
            old = r.devs["main"]
            held = set()                                 # ops some other replica has applied (can republish)
            for o in self.reps:
                if o is not r and "main" in o.devs:
                    held |= set(o.devs["main"].store.ops)
            self.at_risk |= {x for x in old.store.ops if x.startswith(old.member + ":") and x not in held}
            r.lost_devs.append(r.devs.pop("main"))
            r.new_dev("main")
            self.count("device_losses")
        elif a == "airplane":
            if r.name in self.airplane:
                self.airplane.discard(r.name)
            else:
                self.airplane.add(r.name)
        elif a == "retire":
            others = [o for o in self.reps if o is not r and o.name in self.airplane and "main" in o.devs]
            if others:
                o = rng.choice(others)
                m = o.devs["main"].member
                if m in st.members("main"):
                    r.act_retire(m)
                    self.count("retires")
        elif a == "snapshot":
            r.snapshot()
        elif a == "compact":
            r.compact()
        elif a == "review":
            self.resolve_reviews(r)
        elif a == "branch" and self.mode == "plainkeep":
            self.switch(r)
        elif a == "placeholder" and files:
            base = self.carrier.base.get(r.name, {})
            synced = [p for p in files if base.get(p) == r.tree[p]]     # only uploaded files are evicted
            for p in rng.sample(synced, min(rng.randint(1, 4), len(synced))):
                r.tree[p] = PH + r.tree[p]
        elif a == "rehydrate":
            phs = [p for p, t in r.tree.items() if t.startswith(PH)]
            for p in phs:
                r.tree[p] = r.tree[p][len(PH):]
        elif a == "exclude":
            f = rng.choice(FOLDERS) + "/"
            if f not in r.excluded and r.name not in self.airplane:
                self.carrier.sync(r)                     # the service uploads pending changes first
                r.excluded.add(f)
                for p in [p for p in r.tree if p.startswith(f)]:
                    del r.tree[p]
                base = self.carrier.base.setdefault(r.name, {})
                for p in [p for p in base if p.startswith(f)]:
                    del base[p]
                self.count("folder_exclusions")
        elif a == "include" and r.excluded:
            r.excluded.discard(sorted(r.excluded)[0])
        return a

    # ------------------------------------------------------------ git
    def switch(self, r):
        rng = self.rng
        r.git["main"] = dict(r.tree)
        files = self.main_files(r)
        drop = set(rng.sample(files, min(rng.randint(1, 30), len(files))))
        own = sorted(p for p in r.tree if p.startswith(f"plainkeep/log/{r.dev.member}/") and p.endswith(".seg"))
        drop |= set(own[-rng.randint(0, 3):]) if own else set()
        r.git["m2"] = {p: t for p, t in r.tree.items() if p not in drop}
        r.tree = dict(r.git["m2"])
        r.head = "m2"
        self.count("branch_switches")
        self.count("branch_notes_absent", len([p for p in drop if not p.startswith("plainkeep/")]))

    def switch_back(self, r):
        m2 = r.git.get("m2", {})
        untracked = {p: t for p, t in r.tree.items() if p not in m2 and p not in r.git["main"]}
        r.tree = dict(r.git["main"])
        r.tree.update(untracked)
        r.head = "main"

    # ------------------------------------------------------------ reviews: the person answers
    def resolve_reviews(self, r):
        d = r.devs.get("main")
        if not d or r.head != "main":
            return
        for rid, pd in list(d.pending.items()):
            if not pd["mass"]:
                continue
            if rid in self.finder_intent and d.store.view(rid).alive:
                r.delete_op(rid)                         # the person confirms: these were deletions
                self.deleted_intent.add(rid)
            d.pending.pop(rid)
            d.proj.pop(pd["path"], None)

    # ------------------------------------------------------------ settle and check
    def settle_all(self, maxr=80):
        self.airplane.clear()
        for r in self.reps:
            r.online = True
            if r.head != "main":
                self.switch_back(r)
            for p, t in list(r.tree.items()):
                if t.startswith(PH):
                    r.tree[p] = t[len(PH):]
            r.excluded.clear()
        prev, same = None, 0
        for rnd in range(maxr):
            self.t += 1
            for r in self.reps:
                self.carrier.sync(r)
                r.tick()
                self.resolve_reviews(r)
            sig = canon([[r.dev.store.digest(), sorted(self.vault(r).items()), sorted(r.dev.pending)]
                         for r in self.reps])
            same = same + 1 if sig == prev else 0
            prev = sig
            if same >= 3:
                return rnd + 1
        return None

    def vault(self, r):
        return {p: t for p, t in r.tree.items() if not p.startswith("plainkeep/") and not p.endswith("/")
                and not p.startswith("~")}

    def run(self, steps):
        a = self.reps[0]
        a.tick()
        for _ in range(6):
            self.nid += 1
            rid = f"n{self.nid}"
            a.act_create(rid, self.new_text(rid, "A"), f"{self.rng.choice(FOLDERS)}/{rid}.md")
        for _ in range(4):
            for r in self.reps:
                self.carrier.sync(r)
                r.tick()
        for _ in range(steps):
            self.step()
        rounds = self.settle_all()
        return rounds, self.check(rounds)

    def check(self, rounds):
        v = []
        reps = self.reps
        if rounds is None:
            v.append("did not settle")
        digs = {r.dev.store.digest() for r in reps}
        if len(digs) != 1:
            v.append("stores differ")
        vaults = [self.vault(r) for r in reps]
        if any(x != vaults[0] for x in vaults[1:]):
            v.append("vault files differ")
        st = reps[0].dev.store
        allops = {}
        for r in reps:
            allops.update(r.dev.store.ops)
        for rid, texts in self.texts.items():
            vw = st.view(rid)
            for t, status in texts.items():
                if status != "live":
                    continue
                if self.mode == "plainkeep":
                    if t not in vw.texts:
                        v.append(self.loss_kind(rid, "body", t) + f" {rid}: {t}")
                else:
                    present = any(parse(x) and parse(x)[1] == t for r in reps for x in self.vault(r).values())
                    listed = any(o["rid"] == rid and o["w"].get("exist") == TOMB and
                                 sha(rec_text(rid, t)) in o.get("hashes", []) for o in st.ops.values())
                    if not present and not listed:
                        v.append(("DOUBLEFAULT" if self.lost_tomb(rid, t) else "lost write") + f" {rid}: {t}")
        for rid, vals in self.rows.items():
            have = {o["w"]["row"] for o in st.ops.values() if o["rid"] == rid and "row" in o["w"]}
            for val in vals - have:
                v.append(self.loss_kind(rid, "row", val) + f" {rid}")
        intent = self.deleted_intent | self.finder_intent
        for o in st.ops.values():
            if o["w"].get("exist") == TOMB and o["rid"] not in intent:
                v.append(f"tombstone without intent {o['rid']} ({'observed' if o.get('observed') else 'explicit'})")
        for rid in st.rids():
            vw = st.view(rid)
            gone = (not vw.alive) if self.mode == "plainkeep" or rid.startswith("row") else \
                not any(parse(t) and parse(t)[0] == rid for p, t in vaults[0].items() if not is_conflict(p))
            if gone and not vw.tombs and not any(o["rid"] == rid and o["w"].get("exist") == TOMB
                                                 for o in st.ops.values()):
                if vw.known and (vw.texts or vw.row is not None or self.mode == "carrier"):
                    if rid in self.finder_intent:
                        self.count("blind_finder_delete_no_tombstone")
                    elif self.lost_tomb(rid, None):
                        v.append(f"DOUBLEFAULT tomb {rid}")
                    else:
                        v.append(f"gone without delete op {rid}")
            v += self.resurrections(st, rid)
            if self.mode == "carrier" and vw.tombs and not vw.alive:
                listed = set()
                for td in vw.tombs:
                    listed |= set(st.ops[td].get("hashes", []))
                for p, t in vaults[0].items():
                    if not is_conflict(p) and parse(t) and parse(t)[0] == rid and sha(t) in listed:
                        v.append(f"old bytes shown for deleted {rid}")
        if st.reused:
            v.append("dot reused")
        return v

    def lost_tomb(self, rid, text):
        """A delete op held only by a lost device state and its own (rewound) log files."""
        for r in self.reps:
            for dv in r.lost_devs:
                for o in dv.store.ops.values():
                    if o["rid"] == rid and o["w"].get("exist") == TOMB and o["dot"] in self.at_risk:
                        if text is None or sha(rec_text(rid, text)) in o.get("hashes", []):
                            return True
        return False

    def loss_kind(self, rid, reg, val):
        """A value whose only copies were a device's state (lost) and its own log files (then removed by a
        carrier rewind) is a double fault, reported apart from violations."""
        for r in self.reps:
            for dv in r.lost_devs:
                for o in dv.store.ops.values():
                    if o["rid"] == rid and o["w"].get(reg) == val and o["dot"] in self.at_risk:
                        return "DOUBLEFAULT"
        return "lost write" if reg == "body" else "lost row"

    def resurrections(self, st, rid):
        """An 'alive' value made while the record was deleted (every exist value it superseded was a
        tombstone) must be a restore."""
        out = []
        for d in st.by_rid.get(rid, ()):
            o = st.interp(st.ops[d])
            if not o or o["w"].get("exist") != ALIVE or o["kind"] == "restore":
                continue
            cx = o["ctx"].get("exist", [])
            if cx and all(st.ops.get(c, {}).get("w", {}).get("exist") == TOMB for c in cx):
                out.append(f"resurrection without restore {rid}")
        return out

    def stats(self):
        tot = {}
        for r in self.reps:
            for dv in list(r.devs.values()) + r.lost_devs:
                for k, n in dv.stats.items():
                    tot[k] = tot.get(k, 0) + n
                tot["review_items"] = tot.get("review_items", 0) + len(dv.review)
        for k, n in self.counts.items():
            tot[k] = tot.get(k, 0) + n
        for k, n in self.carrier.stats.items():
            tot["carrier_" + k] = tot.get("carrier_" + k, 0) + n
        st = self.reps[0].dev.store
        for o in st.ops.values():
            k = "op_" + o["kind"] + ("_cand" if st.interp(o) is not o else "")
            tot[k] = tot.get(k, 0) + 1
        return tot


def run_many(n, mode, flags=None, seed0=0, steps=(30, 70)):
    viol, agg, rounds = {}, {}, []
    bad = []
    for i in range(n):
        rng = random.Random(10_000 + seed0 + i)
        s = Sim(seed0 + i, mode, flags)
        r, v = s.run(rng.randint(*steps))
        rounds.append(r or 0)
        dbl = [k for k in v if k.startswith("DOUBLEFAULT")]
        agg["double_fault_losses"] = agg.get("double_fault_losses", 0) + len(dbl)
        v = [k for k in v if not k.startswith("DOUBLEFAULT")]
        if v:
            bad.append((seed0 + i, v[:3]))
        for x in set(k.split(" ")[0] + " " + k.split(" ")[1] if " " in k else k for k in v):
            viol[x] = viol.get(x, 0) + 1
        for k, c in s.stats().items():
            agg[k] = agg.get(k, 0) + c
    return {"histories": n, "violating": len(bad), "violations": viol, "max_rounds": max(rounds),
            "stats": agg, "examples": bad[:5]}


if __name__ == "__main__":
    import sys
    mode = sys.argv[1] if len(sys.argv) > 1 else "plainkeep"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 50
    res = run_many(n, mode)
    for k, v in res.items():
        print(k, v)
