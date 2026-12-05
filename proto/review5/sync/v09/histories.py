"""Random 3-replica histories over the R13/R19 model (A and B desktops, C a phone), ground truth, invariants.

Invariants (checked online and after settling):
  converge       same causal-state digest (tombstones included) and the same vault files on every replica
  no_loss        every user value is live, unless an op whose author saw it superseded it; carrier mode: the
                 bytes are in a file, a sibling held in custody, or listed by an intended delete. Losses of ops
                 that existed only on a device whose unflushed/rolled-back/lost state destroyed them before any
                 peer received them are reported apart ("written, not received")
  no_delete      every delete op answers explicit intent: engine or plugin delete, an adapter deletion of a file
                 the person really deleted, a person confirming a review, (managed mode) an observed delete of a
                 file the person really deleted
  no_resurrect   no op makes a deleted record alive unless it is a restore; carrier mode: no index shows bytes a
                 live tombstone lists
  forks_fenced   every member id that ever carried one dot with two ops is fenced everywhere, and no device still
                 writes under a fenced id
  no_last_copy   a segment is pruned only while a peer that is durable and active really holds a checkpoint that
                 covers it; at the end every published op is in every replica's state
  revocations    every revocation survives rollbacks, copies, restores and compaction
  assets         a visible asset is a placeholder or bytes with the recorded size and digest
  conflict_from  a conflict copy names a member only when that member authored the value
"""
import copy
import random

import wire
from model import (ALIVE, DESIGN, FOLDERS, PH, TOMB, Carrier, Objects, Replica, canon, is_conflict, parse,
                   rec_text, sha)


class Sim:
    def __init__(self, seed, mode="managed", flags=None, adapter=False, auto_compact=True):
        self.rng = random.Random(seed)
        self.seed, self.mode, self.t, self.settle = seed, mode, 0, 3
        self.flags = dict(DESIGN if flags is None else flags)
        self.auto_compact = auto_compact
        self.main_cx = f"cx{self.rng.getrandbits(40):010x}"
        self.airplane = set()
        self.objects = Objects(self)
        self.reps = [Replica(self, "A"), Replica(self, "B"), Replica(self, "C", kind="phone")]
        for r in self.reps:
            r.adapter = adapter and mode == "carrier"
        self.adapter = adapter
        self.carrier = Carrier(self, "log" if mode == "managed" else "all")
        self.nid = self.ntext = self.nrow = self.nasset = self.ngrant = 0
        self.texts, self.author, self.rows = {}, {}, {}
        self.finder_intent, self.restore_pending = set(), set()
        self.finder_t, self.restore_t = {}, {}
        self.engine_intent = set()
        self.cleaned_unimported = set()
        self.revokes = set()
        self.assets = {}
        self.published = {}
        self.text_ops = {}
        self.seg_dots = {}
        self.member_rep = {}
        self.allowed = {}
        self.at_risk = {}
        self.viol = []
        self.counts = {}
        self.reviews = {}
        self.review_keys = set()
        self.actions = 0

    def count(self, k, n=1):
        self.counts[k] = self.counts.get(k, 0) + n

    # ------------------------------------------------------------ hooks from the engine
    def on_op(self, rep, o, u):
        self.published[u] = (o, rep.dev.cx)
        self.member_rep[o["dot"].rsplit(":", 1)[0]] = rep.name
        b = o["w"].get("body")
        if b is not None:
            self.text_ops.setdefault((o["rid"], b), set()).add(u)
        if o["w"].get("exist") == ALIVE and o["kind"] != "restore":
            cx = o["ctx"].get("exist", [])
            if cx and all(self.published.get(c, ({"w": {}},))[0]["w"].get("exist") == TOMB for c in cx):
                self.viol.append(f"resurrection without restore {o['rid']}")
        if o["kind"] == "fence":
            self.count("fence_ops")

    def on_seg(self, member, frm, to, h, uids, cx):
        for i, u in enumerate(uids):
            self.seg_dots.setdefault((member, frm + i), set()).add(u)

    def on_prune(self, rep, path, uids, hits):
        """Oracle: a peer that is durable, active and still has its device state really holds a checkpoint
        covering the pruned segment. A receipt from a member whose device has since lost its state is stale:
        reported apart when the checkpoint is still verified in the shared folder (the second copy)."""
        cx = rep.dev.cx
        ok = False
        for q in self.reps:
            if q is rep or q.kind != "desktop" or cx not in q.devs:
                continue
            qd = q.devs[cx]
            if qd.member in qd.st.members(cx) and any(c in qd.held and c in qd.ckpt and uids <= qd.ckpt[c][2]
                                                      for c in qd.held):
                ok = True
        self.count("prunes_checked")
        if ok:
            return
        lost = {d.member for q in self.reps for d in q.lost_devs if d is not None}
        shared = any(wire.ckpt_read(tr, p) for tr in (self.carrier.cloud, rep.tree) for p in tr
                     if p.endswith("manifest.json") and any(c[:16] in p for c in hits))
        acks = rep.read_acks()
        claim = {m for m, a in acks.items() if any(c in a.get("custody", []) for c in hits)} - {rep.dev.member}
        if shared and claim and claim <= lost:
            self.count("prune_on_stale_receipt_of_lost_device")
        else:
            self.viol.append(f"pruned without durable custody {path}")

    def on_delete(self, rep, rid, via):
        if via in ("engine", "plugin"):
            self.engine_intent.add(rid)
        legit = via in ("engine", "plugin") or rid in self.finder_intent or rid in self.engine_intent
        self.count("delete_via_" + via)
        if not legit:
            self.viol.append(f"delete without intent {rid} via {via}")

    def on_review(self, rep, kind, key, rid):
        self.reviews[kind] = self.reviews.get(kind, 0) + 1
        k = (kind, rid if not isinstance(rid, tuple) else rid)
        if k not in self.review_keys:
            self.review_keys.add(k)
            self.count("review_unique_" + kind)

    # ------------------------------------------------------------ helpers
    def up(self):
        return [r for r in self.reps if r.online and r.cx() == self.main_cx and r.cx() in r.devs
                and r.dev.bootstrapped]

    def new_text(self, rid, who):
        self.ntext += 1
        t = f"{rid} T{self.ntext} by {who}"
        self.texts.setdefault(rid, {})[t] = "live"
        self.author[t] = who
        return t

    def main_files(self, r):
        return sorted(p for p, t in r.tree.items() if p.endswith(".md") and not p.startswith("plainkeep/")
                      and not p.startswith("~") and not is_conflict(p) and not t.startswith(PH) and parse(t))

    def supersede(self, rid, text):
        if text in self.texts.get(rid, {}):
            self.texts[rid][text] = "user_superseded"

    def supersede_file(self, r, p):
        t = r.tree.get(p)
        if t and not t.startswith(PH) and parse(t):
            rid, body = parse(t)
            self.supersede(rid, body)

    def mark_at_risk(self, why):
        """Ops that, after a device lost its state, no current device state holds: only files keep them now.
        If a carrier rewind then removes the files before any peer applies them, that is a double fault."""
        have = set()
        for r in self.reps:
            for d in r.devs.values():
                have |= d.st.seen
        for u in self.published:
            if u not in have and u not in self.at_risk:
                self.at_risk[u] = why

    def mark_allowed(self, why):
        """After a destructive local event: ops that no replica, file or checkpoint still holds were written but
        never received. They may be lost (the phone promises only 'written'; a rollback discards local work)."""
        have = set()
        for r in self.reps:
            for d in r.devs.values():
                have |= d.st.seen
        trees = [self.carrier.cloud] + [r.tree for r in self.reps]
        for tr in trees:
            for p, t in tr.items():
                if p.endswith(".pkj"):
                    try:
                        _, ops = wire.decode(t)
                        have |= {wire.uid(o) for o in ops}
                    except wire.WireError:
                        pass
                elif p.startswith("plainkeep/ckpt/") and p.endswith("manifest.json"):
                    rr = wire.ckpt_read(tr, p)
                    if rr:
                        have |= set(rr[1]["seen"])
        for u, (o, cx) in self.published.items():
            if u not in have and u not in self.allowed:
                self.allowed[u] = why
                self.count("written_not_received_" + why)
        self.mark_at_risk(why)

    # ------------------------------------------------------------ actions
    def step(self):
        self.t += 1
        rng = self.rng
        acts = ["sync"] * 24 + ["tick"] * 20 + ["edit"] * 9 + ["ext_edit"] * 5 + ["create"] * 5 + \
            ["delete"] * 2 + ["plugin_delete"] * 2 + ["finder_delete"] * 4 + ["move"] * 3 + \
            ["finder_move"] * 3 + ["restore"] * 3 + ["row"] * 6 + ["row_del"] * 2 + ["backup"] * 2 + \
            ["stale"] * 2 + ["device_loss"] * 1 + ["airplane"] * 2 + ["retire"] * 2 + ["checkpoint"] * 2 + \
            ["rewind"] * 2 + ["dup"] * 2 + ["review"] * 3 + ["mass_delete"] * 1 + ["resolve"] * 3 + \
            ["phone_kill"] * 2 + ["power_loss"] * 2 + ["writeback"] * 2 + ["persist_image"] * 3 + \
            ["time_machine"] * 3 + ["rollback"] * 1 + ["vm_restore"] * 3 + ["copy_state"] * 1 + ["revoke"] * 1
        if self.mode == "managed":
            acts += ["revert"] * 2 + ["branch"] * 2 + ["branch_back"] * 3 + ["reset"] * 1 + ["rename"] * 1 + \
                ["asset"] * 3 + ["asset_replace"] * 2 + ["open"] * 3 + ["obj_lose"] * 1 + ["stale_plugin"] * 2
        else:
            acts += ["placeholder"] * 3 + ["rehydrate"] * 3 + ["exclude"] * 1 + ["exclude_file"] * 2 + \
                ["include"] * 2 + ["cleaner"] * 1
        a = rng.choice(acts)
        self.actions += 1
        self.count("act_" + a)
        if a == "branch_back":
            away = [r for r in self.reps if r.cx() != self.main_cx]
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
        if a == "obj_lose":
            self.objects.lose(rng)
            return a
        if a == "tick":
            cands = [r for r in self.reps if r.online]
            if cands:
                rng.choice(cands).tick()
            return a
        ups = self.up()
        if not ups:
            return a
        r = rng.choice(ups)
        d = r.dev
        st = d.st
        alive = [x for x in st.rids() if st.view(x).alive and x.startswith("n")]
        files = self.main_files(r)
        if a == "edit" and files:
            p = rng.choice(files)
            rid, base = parse(r.tree[p])
            if self.mode == "managed":
                if st.view(rid).alive and st.view(rid).loc == p:
                    self.supersede(rid, base)
                    r.plugin_edit(rid, self.new_text(rid, r.name), base)   # Obsidian + plugin: base reported
            else:
                self.supersede(rid, base)
                r.write(p, rec_text(rid, self.new_text(rid, r.name)))
        elif a == "stale_plugin" and files:                # an integrated editor saving an old buffer
            p = rng.choice(files)
            rid = parse(r.tree[p])[0]
            olds = sorted(x for x in d.text_uids.get(rid, {}) if x in self.texts.get(rid, {}))
            if olds and st.view(rid).alive and st.view(rid).loc == p:
                base = rng.choice(olds)
                self.supersede(rid, base)
                r.plugin_edit(rid, self.new_text(rid, r.name), base)
        elif a == "ext_edit" and files:                    # Finder, vim, git: no integrated base
            p = rng.choice(files)
            rid, cur = parse(r.tree[p])
            if self.mode == "managed" and rng.random() < 0.2:
                olds = sorted(x for x in d.text_uids.get(rid, {}) if x in self.texts.get(rid, {}) and x != cur)
                if olds:
                    self.supersede(rid, rng.choice(olds))    # a stale buffer: saw an older value only
                    if not self.text_ops.get((rid, cur)) and self.texts.get(rid, {}).get(cur) == "live":
                        self.texts[rid][cur] = "overwritten_before_observed"   # no engine ever saw it
                        self.count("overwritten_before_any_engine_saw_it")
                    r.write(p, rec_text(rid, self.new_text(rid, r.name)))
                    self.count("stale_buffer_saves")
                    return a
            self.supersede(rid, cur)
            r.write(p, rec_text(rid, self.new_text(rid, r.name)))
        elif a == "create":
            self.nid += 1
            rid = f"n{self.nid}"
            r.act_create(rid, self.new_text(rid, r.name), f"{rng.choice(FOLDERS)}/{rid}.md")
        elif a == "delete" and alive:
            r.act_delete(rng.choice(alive))
        elif a == "plugin_delete" and files:
            p = rng.choice(files)
            rid = parse(r.tree[p])[0]
            if self.mode == "carrier":
                last = r.tree.pop(p)
                r.plugin_delete(rid, p, last)
            elif st.view(rid).alive:
                r.act_delete(rid, via="plugin")
        elif a in ("finder_delete", "mass_delete") and files:
            k = 1 if a == "finder_delete" else rng.randint(22, 26)
            for p in rng.sample(files, min(k, len(files))):
                self.finder_intent.add(parse(r.tree[p])[0])
                self.finder_t[parse(r.tree[p])[0]] = self.t
                self.supersede_file(r, p)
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
            dead = [x for x in st.rids() if not st.view(x).alive and st.view(x).tombs and x.startswith("n")]
            if dead:
                rid = rng.choice(dead)
                if r.act_restore(rid) is not None:
                    self.restore_pending.add(rid)
                    self.restore_t[rid] = self.t
        elif a == "revert" and alive:
            rid = rng.choice(alive)
            old = r.act_revert(rid)
            if old:
                self.supersede(rid, old)
        elif a == "resolve":
            rids = [x for x in alive if (st.view(x).sibs if self.mode == "managed" else d.sib.get(x))]
            if rids:
                rid = rng.choice(rids)
                seen = r.act_resolve(rid)
                for x in seen or []:
                    self.supersede(rid, x)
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
                r.act_row_delete(rng.choice(rows))
        elif a == "revoke":
            self.ngrant += 1
            g = f"g{self.ngrant}"
            self.revokes.add(g)
            r.act_revoke(g)
        elif a == "backup":
            r.backups = getattr(r, "backups", []) + [{p: t for p, t in r.tree.items() if p.endswith(".md")
                                                      and not p.startswith("plainkeep/") and not t.startswith(PH)}]
        elif a == "stale" and getattr(r, "backups", None):
            snap = rng.choice(r.backups)
            for p, t in snap.items():
                pr = parse(t)
                if pr is None or is_conflict(p):
                    continue
                rid = pr[0]
                if self.mode == "carrier" and (st.view(rid).alive or
                                               any(parse(x) and parse(x)[0] == rid for x in r.tree.values())):
                    continue                             # carrier mode: only bytes of deleted records
                if r.tree.get(p) != t and rng.random() < 0.5:
                    if self.mode == "managed":
                        self.supersede_file(r, p)
                    r.write(p, t)
                    self.count("stale_files_written")
        elif a == "device_loss":
            r.lost_devs.extend(r.devs.values())
            r.devs = {}
            for p in [p for p in r.tree if p.startswith("~dev/")]:
                del r.tree[p]
            self.mark_allowed("device_loss")
        elif a == "airplane":
            self.airplane.symmetric_difference_update({r.name})
        elif a == "retire":
            others = [o for o in self.reps if o is not r and o.name in self.airplane and self.main_cx in o.devs]
            if others:
                o = rng.choice(others)
                m = o.devs[self.main_cx].member
                if m in st.members(self.main_cx):
                    r.act_retire(m)
                    self.count("retires")
        elif a == "checkpoint":
            r.checkpoint()
        elif a == "review":
            self.answer_reviews(r, everything=False)
        elif a == "phone_kill" and r.kind == "phone":
            r.restart()
            self.mark_at_risk("phone_kill")
        elif a == "power_loss" and r.kind == "phone":
            r.power_loss(rng)
            self.mark_allowed("unflushed")
        elif a == "writeback":
            r.unflushed = {}
        elif a == "persist_image":
            r.persist_image()
        elif a == "time_machine":
            r.dev_backups = [(copy.deepcopy(r.devs), dict(r.marker))]
        elif a in ("rollback", "vm_restore") and r.dev_backups and self.main_cx in r.devs:
            devs, marker = r.dev_backups[-1]
            if a == "vm_restore":
                r.marker = dict(marker)                  # the whole machine went back: undetectable locally
                self.count("vm_restores")
            mine = {p for dv in devs.values() for p in dv.cache}
            cur = r.dev.member
            r.lost_devs.extend(r.devs.values())
            r.devs = copy.deepcopy(devs)
            others = set()
            for o in self.reps:
                if o is not r:
                    for dv in o.devs.values():
                        others |= dv.st.seen
            for p in [p for p in r.tree if p.startswith(f"plainkeep/log/{cur}/") and p not in mine]:
                try:
                    for op in wire.decode(r.tree[p])[1]:
                        if wire.uid(op) not in others:   # discarded by the rollback itself
                            self.allowed.setdefault(wire.uid(op), "rollback")
                except wire.WireError:
                    pass
                del r.tree[p]                            # the restored folder lacks the newer own segments
            self.count("rollbacks")
            self.mark_allowed("rollback")
        elif a == "copy_state":
            q = rng.choice([o for o in self.reps if o is not r])
            if self.main_cx in q.devs and q.devs[self.main_cx] is not None:
                r.lost_devs.extend(r.devs.values())
                r.devs = {self.main_cx: copy.deepcopy(q.devs[self.main_cx])}
                self.count("copied_states")
                self.mark_allowed("copied_over")
        elif a == "branch" and self.mode == "managed":
            self.switch(r)
        elif a == "reset" and self.mode == "managed":
            files_ = self.main_files(r)
            drop = set(rng.sample(files_, min(rng.randint(1, 3), len(files_))))
            own = sorted(p for p in r.tree if p.startswith(f"plainkeep/log/{d.member}/") and p.endswith(".pkj"))
            drop |= set(own[-rng.randint(0, 2):]) if own else set()
            for p in drop:
                if not p.startswith("plainkeep/"):
                    self.supersede_file(r, p)            # reset --hard discards uncommitted changes
                r.tree.pop(p, None)
            r.ref += 1
            self.count("git_resets")
        elif a == "rename" and self.mode == "managed":
            r.head = "trunk" if r.head == "main" else "main"
            self.count("branch_renames")
        elif a == "asset":
            self.nasset += 1
            rid = f"a{self.nasset}"
            data = f"BLOB{self.nasset}-" + "x" * rng.randint(5, 40)
            self.assets.setdefault(rid, set()).add(sha(data))
            r.act_asset(rid, data, f"assets/{rid}.bin")
        elif a == "asset_replace":
            arids = [x for x in st.rids() if x.startswith("a") and st.view(x).alive]
            if arids:
                rid = rng.choice(arids)
                self.nasset += 1
                data = f"BLOB{self.nasset}-" + "y" * rng.randint(5, 40)
                self.assets.setdefault(rid, set()).add(sha(data))
                r.act_asset(rid, data, None)
        elif a == "open":
            arids = [x for x in st.rids() if x.startswith("a")]
            if arids:
                r.hydrate(rng.choice(arids))
        elif a == "placeholder" and files:
            base = self.carrier.base.get(r.name, {})
            synced = [p for p in files if base.get(p) == r.tree[p]]
            for p in rng.sample(synced, min(rng.randint(1, 4), len(synced))):
                r.tree[p] = PH + r.tree[p]
        elif a == "rehydrate":
            for p in [p for p, t in r.tree.items() if t.startswith(PH) and p.endswith(".md")]:
                r.tree[p] = r.tree[p][len(PH):]
        elif a in ("exclude", "exclude_file"):
            if r.name in self.airplane:
                return a
            if a == "exclude":
                f = rng.choice(FOLDERS) + "/"
            else:
                if not files:
                    return a
                f = rng.choice(files)                     # ONE file out of this device's carrier scope
            if f in r.excluded:
                return a
            self.carrier.sync(r)
            r.excluded.add(f)
            for p in [p for p in r.tree if p == f or (f.endswith("/") and p.startswith(f))]:
                if self.carrier.cloud.get(p) == r.tree[p] or r.tree[p] == "":
                    del r.tree[p]                         # selective sync removes only copies the cloud holds
                else:
                    self.count("exclusion_kept_unsynced_local")
            base = self.carrier.base.setdefault(r.name, {})
            for p in [p for p in base if p == f or (f.endswith("/") and p.startswith(f))]:
                del base[p]
            self.count("file_exclusions" if a == "exclude_file" else "folder_exclusions")
        elif a == "include" and r.excluded:
            r.excluded.discard(sorted(r.excluded)[0])
        elif a == "cleaner":
            gone = [p for p in r.tree if ".sync-conflict-" in p]
            for p in gone:
                pr = parse(r.tree[p])
                if pr and not any(sha(r.tree[p]) in d.sib.get(pr[0], {}) for q in self.reps for d in q.devs.values()):
                    self.cleaned_unimported.add(pr)
                del r.tree[p]
            self.count("conflict_files_cleaned", len(gone))
        return a

    # ------------------------------------------------------------ git (managed mode)
    def switch(self, r):
        rng = self.rng
        r.git["main"] = dict(r.tree)
        files = self.main_files(r)
        drop = set(rng.sample(files, min(rng.randint(1, 30), len(files))))
        own = sorted(p for p in r.tree if p.startswith(f"plainkeep/log/{r.dev.member}/") and p.endswith(".pkj"))
        drop |= set(own[-rng.randint(0, 3):]) if own else set()
        r.git["m2"] = {p: t for p, t in r.tree.items() if p not in drop}
        r.git["m2"]["plainkeep/context.json"] = canon({"id": f"cx{rng.getrandbits(40):010x}"})
        r.tree = dict(r.git["m2"])
        r.main_head, r.head = r.head, "m2"
        self.count("branch_switches")

    def switch_back(self, r):
        m2 = r.git.get("m2", {})
        untracked = {p: t for p, t in r.tree.items() if p not in m2 and p not in r.git["main"]}
        r.tree = dict(r.git["main"])
        r.tree.update(untracked)
        r.head = getattr(r, "main_head", "main")

    # ------------------------------------------------------------ the person answers review items
    def answer_reviews(self, r, everything):
        if r.cx() != self.main_cx or self.main_cx not in r.devs:
            return
        d = r.dev
        rng = self.rng
        if self.mode == "carrier":
            for rid, m in list(d.missing.items()):
                if m.get("answered"):
                    continue
                if not everything and rng.random() < 0.5:
                    continue
                m["answered"] = True
                self.count("person_actions")
                v = d.st.view(rid)
                if self.wants_deleted(rid) and v.alive:
                    r.delete_op(rid, via="review")       # the person confirms: deleted on purpose
                    self.count("person_confirmed_deletes")
                    d.index.pop(rid, None)
                else:
                    self.count("person_dismissed")
            for p, h in list(d.suspect.items()):
                rid = parse(r.tree.get(p, "")) and parse(r.tree[p])[0]
                if not rid or self.restore_t.get(rid, -1) > self.finder_t.get(rid, -1) or \
                        (not everything and rng.random() < 0.5):
                    continue
                d.custody.append((p, r.tree.pop(p)))     # keep it deleted: an explicit removal
                d.self_removed.add(p)
                d.suspect.pop(p)
                self.count("person_actions")
                self.count("person_kept_deleted")
            return
        for rid, pd in list(d.pending.items()):
            if not pd["mass"]:
                continue
            if not everything and rng.random() < 0.5:
                continue
            if self.wants_deleted(rid) and d.st.view(rid).alive:
                r.delete_op(rid, via="review")
                self.count("person_confirmed_deletes")
            d.pending.pop(rid)
            d.proj.pop(pd["path"], None)
            self.count("person_actions")

    def wants_deleted(self, rid):
        return rid in self.finder_t and self.finder_t[rid] > self.restore_t.get(rid, -1)

    # ------------------------------------------------------------ settle and check
    def settle_all(self, maxr=80):
        self.airplane.clear()
        for r in self.reps:
            r.online = True
            r.unflushed = {}
            if r.cx() != self.main_cx:
                self.switch_back(r)
            for p, t in list(r.tree.items()):
                if t.startswith(PH) and p.endswith(".md"):
                    r.tree[p] = t[len(PH):]
            r.excluded.clear()
        prev, same = None, 0
        for rnd in range(maxr):
            self.t += 1
            for r in self.reps:
                self.carrier.sync(r)
                r.tick()
                self.answer_reviews(r, everything=True)
                if self.mode == "managed":
                    r.hydrate()
            sig = canon([[r.dev.st.digest(), sorted(self.vault(r).items()), sorted(r.dev.pending)]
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
        v = list(self.viol)
        reps = self.reps
        if rounds is None:
            v.append("did not settle")
        if len({r.dev.st.digest() for r in reps}) != 1:
            v.append("causal states differ")
        vaults = [self.vault(r) for r in reps]
        diff = {p for x in vaults for p in x if any(y.get(p) != x.get(p) for y in vaults)}
        lost_assets = {f"assets/{rid}.bin" for rid in self.assets
                       if all(u in self.allowed or u in self.at_risk for u, (o, cx) in self.published.items()
                              if o["rid"] == rid)}
        if diff - lost_assets:
            v.append("vault files differ")
        elif diff:
            self.count("orphan_asset_twin_after_lost_create")
        st = reps[0].dev.st
        # no_loss
        for rid, texts in self.texts.items():
            vw = st.view(rid)
            live = {x for x, _ in vw.live.get("body", {}).values()}
            for t, status in texts.items():
                if status != "live":
                    continue
                if self.mode == "managed":
                    ok = t in live
                else:
                    tx = rec_text(rid, t)
                    ok = any(parse(x) and parse(x)[1] == t for r in reps for x in self.vault(r).values()) or \
                        any(sha(tx) in d.sib.get(rid, {}) for r in reps for d in [r.dev] + r.lost_devs if d) or \
                        any(sha(tx) in o.get("hashes", []) for (o, cx) in self.published.values()
                            if o["rid"] == rid and o["kind"] == "delete")
                if not ok and self.mode == "carrier":
                    tx = rec_text(rid, t)
                    if any(sha(tx) in d.ktext.get(rid, {}) for r in reps for d in r.devs.values()):
                        self.count("values_only_in_local_version_retention")
                        continue
                    if (rid, t) in self.cleaned_unimported:
                        self.count("lost_by_cleaner_before_any_engine_imported")
                        continue
                if not ok:
                    ops = self.text_ops.get((rid, t), set())
                    if ops and all(u in self.allowed for u in ops):
                        self.count("lost_written_not_received")
                    elif ops and all(u in self.allowed or u in self.at_risk for u in ops):
                        self.count("double_fault_losses")
                    else:
                        v.append(f"lost write {rid}: {t}")
        for rid, vals in self.rows.items():
            have = {o["w"]["row"] for u, (o, cx) in self.published.items() if o["rid"] == rid and "row" in o["w"]
                    and u in st.seen}
            for val in vals - have:
                us = [u for u, (o, cx) in self.published.items() if o["w"].get("row") == val]
                if us and all(u in self.allowed for u in us):
                    self.count("lost_written_not_received")
                elif us and all(u in self.allowed or u in self.at_risk for u in us):
                    self.count("double_fault_losses")
                else:
                    v.append(f"lost row {rid} {val}")
        # every published op of the main context is in the final state (nothing pruned past its last copy)
        for u, (o, cx) in self.published.items():
            if cx == self.main_cx and u not in st.seen and u not in self.allowed:
                if u in self.at_risk:
                    self.count("double_fault_ops")
                    continue
                v.append(f"op missing from final state {u}")
                break
        # forks fenced
        forked = {m for (m, n), us in self.seg_dots.items() if len(us & st.seen) > 1}
        self.count("invisible_forks", len({m for (m, n), us in self.seg_dots.items() if len(us) > 1} - forked))
        fenced = st.fenced()
        for m in forked:
            if self.flags["fence"] and m not in fenced and any(self.published[u][1] == self.main_cx
                                                               for (mm, n), us in self.seg_dots.items()
                                                               if mm == m for u in us):
                v.append(f"fork not fenced {m}")
        self.count("forked_members", len(forked))
        for r in reps:
            if self.flags["fence"] and r.dev.member in fenced:
                v.append(f"device still writes as fenced {r.dev.member}")
        # revocations
        revoked = st.meta()[3]
        for g in self.revokes:
            if g not in revoked:
                us = [u for u, (o, cx) in self.published.items() if o.get("grant") == g]
                if us and all(u in self.allowed for u in us):
                    self.count("revocation_written_not_received")
                elif us and all(u in self.allowed or u in self.at_risk for u in us):
                    self.count("double_fault_revocations")
                else:
                    v.append(f"revocation lost {g}")
        # carrier: no index shows bytes a live tombstone lists
        if self.mode == "carrier":
            for r in reps:
                d = r.dev
                for rid, p in d.index.items():
                    vw = d.st.view(rid)
                    if vw.tombs and not vw.alive and p in r.tree and sha(r.tree[p]) in r.tomb_hashes(vw):
                        v.append(f"index shows deleted bytes {rid}")
        # assets
        if self.mode == "managed":
            for r in reps:
                for rid in st.rids():
                    vw = st.view(rid)
                    if vw.blob is None or not vw.alive:
                        continue
                    t = r.tree.get(vw.loc)
                    if t is None:
                        continue
                    if t.startswith(PH):
                        h_ = vw.blob["sha"]
                        good = self.objects.get(h_) is not None and sha(self.objects.get(h_)) == h_
                        held = any(h_ in d.blobs for q in reps for d in list(q.devs.values()) + q.lost_devs if d)
                        if good or any(h_ in d.blobs for q in reps for d in q.devs.values()):
                            v.append(f"asset unavailable although a verified copy exists {rid}")
                        else:
                            self.count("asset_blob_unrecoverable_" + ("held_by_lost_state" if held else "never_uploaded"))
                    elif sha(t) != vw.blob["sha"] or len(t) != vw.blob["size"]:
                        v.append(f"asset shown with wrong bytes {rid}")
                    else:
                        self.count("assets_verified_at_end")
            # conflict_from names the author
            for p, t in vaults[0].items():
                if "--conflict-" in p and "conflict_from: " in t:
                    m = t.split("conflict_from: ", 1)[1].split("\n", 1)[0]
                    body = parse(t)[1]
                    carriers = {u.split(":")[0] for u in self.text_ops.get((parse(t)[0].split("--")[0], body), ())}
                    if m not in carriers:
                        v.append(f"conflict_from names a non-author {p}")
                    self.count("conflict_from_named")
                elif "--conflict-" in p:
                    self.count("conflict_from_omitted")
        return v

    def stats(self):
        tot = dict(self.counts)
        for r in self.reps:
            for d in list(r.devs.values()) + r.lost_devs:
                if d is None:
                    continue
                for k, n in d.stats.items():
                    tot[k] = tot.get(k, 0) + n
        for k, n in self.carrier.stats.items():
            tot["carrier_" + k] = tot.get("carrier_" + k, 0) + n
        for k, n in self.objects.stats.items():
            tot["objects_" + k] = tot.get("objects_" + k, 0) + n
        for k, n in self.reviews.items():
            tot["review_raised_" + k] = tot.get("review_raised_" + k, 0) + n
        st = self.reps[0].dev.st
        tot["ops_dropped_by_compaction"] = st.dropped
        tot["ops_live_at_end"] = len(st.live)
        tot["ops_seen_at_end"] = len(st.seen)
        return tot


def run_many(n, mode, flags=None, seed0=0, steps=(30, 70), adapter=None):
    viol, agg, rounds, bad = {}, {}, [], []
    per = []
    for i in range(n):
        rng = random.Random(10_000 + seed0 + i)
        ad = (i % 2 == 1) if adapter is None else adapter
        s = Sim(seed0 + i, mode, flags, adapter=ad)
        r, v = s.run(rng.randint(*steps))
        rounds.append(r or 0)
        if v:
            bad.append((seed0 + i, v[:3]))
        for x in set(" ".join(k.split(" ")[:3]) for k in v):
            viol[x] = viol.get(x, 0) + 1
        st = s.stats()
        for k, c in st.items():
            agg[k] = agg.get(k, 0) + c
        per.append({"adapter": ad, "reviews": sum(c for k, c in st.items() if k.startswith("review_unique_")),
                    "absence_reviews": sum(st.get("review_unique_" + k, 0) for k in
                                           ("missing", "folder-gone", "mass-absence", "adapter-mass-delete")),
                    "absence_raised": sum(st.get("review_raised_" + k, 0) for k in
                                          ("missing", "folder-gone", "mass-absence", "adapter-mass-delete")),
                    "person_actions": st.get("person_actions", 0),
                    "confirmed": st.get("person_confirmed_deletes", 0), "dismissed": st.get("person_dismissed", 0),
                    "kept_deleted": st.get("person_kept_deleted", 0), "adapter_deletes": st.get("delete_via_adapter", 0),
                    "finder_deleted": len(s.finder_intent), "suspect": st.get("review_unique_deleted-record-came-back", 0),
                    "conflicts": st.get("review_unique_conflict", 0), "unknown_base": st.get("unknown_base_values", 0),
                    "edits_ext": st.get("act_ext_edit", 0)})
    return {"histories": n, "violating": len(bad), "violations": viol, "max_rounds": max(rounds),
            "stats": agg, "examples": bad[:5], "per": per}


if __name__ == "__main__":
    import sys
    import time
    mode = sys.argv[1] if len(sys.argv) > 1 else "managed"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    t0 = time.time()
    res = run_many(n, mode)
    for k, v in res.items():
        if k != "per":
            print(k, v)
    print("seconds", round(time.time() - t0, 1))
