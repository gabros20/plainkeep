"""R36: one attention queue. A year of ordinary use in carrier mode (the default) on the redesign model (0.9 sync
+ R33 path plans), counting what waits for a person, per month and by class, with and without age-out.

Devices: A desktop (every day), B laptop (about half the days: it arrives in batches, like a git pull),
C phone (most days; offline for a week twice and for two months in summer). The carrier is Syncthing-like
(no deletion adapter: every missing file is an observation, PKF 0.9 §16.4).

A day: 3-8 saves on A (Typora/Obsidian: in carrier mode both are bytes), 2-5 on B, 0-2 on C, 25 % of them on a
hot set of 15 records (so offline devices make real conflicts); about one new record a day; a Finder delete
and a plugin delete every week, an engine delete every two weeks, an engine rename twice a month, a Finder
move once a month; collection renames (path plans) on days 80 and 230; a conflict-file cleaner once a
quarter; B excludes one file from sync on day 120 and puts it back on day 170, and excludes a folder on days
280-290. Persona `weekly`: the person opens the queue on A on Sundays (80 % of them) and answers what is there;
persona `never`: adopt-and-forget, nobody ever opens it. `conflict_age` (S9): a sibling unlooked-at for 30 days
closes its item with no operation (the shown version stays, the sibling stays a value in custody).

Age-out (`ageout`) of a carrier-mode absence after 30 days:
  None       no age-out (0.9)
  delete     R36 as staged: the item defaults to "stays deleted": a delete is logged, as a confirmation would
  guarded    S8: as `delete`, but only when no other member reported the record present since the absence
             began (members publish what they index in their acknowledgement); otherwise the item closes
             locally with no operation
  close      the item closes with no operation at all
"""
import random

from paths10 import R10, Sim10, path_plan                # noqa: I001  (puts v09/ on the path)
from model import PH, canon, is_conflict, parse, rec_text, sha

CLASS = {"missing": "absence", "folder-gone": "absence", "mass-absence": "absence",
         "adapter-mass-delete": "absence", "conflict": "conflict", "conflict-copy-removed": "conflict",
         "deleted-record-came-back": "came-back", "duplicate-id": "duplicate-id"}
AGE = 30


class Year(Sim10):
    def __init__(self, seed, ageout=None, persona="weekly", conflict_age=False):
        super().__init__(seed, "carrier", R10, adapter=False, auto_compact=True)
        self.day, self.ageout, self.persona, self.conflict_age = 0, ageout, persona, conflict_age
        self.conflict_first, self.conflict_closed = {}, set()
        self.raised, self.actions, self.open_ = [], [], []
        self.first_missing = {}
        self.ndoc = self.ncap = 0
        self.ageout_wrong = self.ageout_ok = self.ageout_local = 0
        self.wrongly_deleted = set()

    def on_review(self, rep, kind, key, rid):
        super().on_review(rep, kind, key, rid)
        self.raised.append((self.day, rep.name, CLASS.get(kind, kind), str(rid)))

    def act(self, kind, n=1):
        self.actions.append((self.day, kind, n))

    # ------------------------------------------------------------ helpers
    def files(self, r):
        return sorted(p for p, t in r.tree.items() if p.endswith(".md") and not p.startswith(("plainkeep/", "types/"))
                      and not is_conflict(p) and not t.startswith(PH) and parse(t))

    def contract(self, r):
        return r.contract_folder() or "docs"

    def publish_seen(self, r):
        d = r.dev
        r.tree[f"plainkeep/seen/{r.name}.json"] = canon({"day": self.day,
                                                         "rids": sorted(x for x in d.index if x not in d.missing)})

    def seen_by_others(self, r, rid, since):
        for q in self.reps:
            if q is r:
                continue
            t = r.tree.get(f"plainkeep/seen/{q.name}.json")
            if not t:
                continue
            import json
            s = json.loads(t)
            if s["day"] >= since and rid in s["rids"]:
                return True
        return False

    def sync_tick(self, r):
        if r.name not in self.airplane:
            self.carrier.sync(r)
        r.tick()
        self.publish_seen(r)
        d = r.dev
        for rid in d.missing:
            self.first_missing.setdefault((r.name, rid), self.day)
        for k in [k for k in self.first_missing if k[0] == r.name and k[1] not in d.missing]:
            del self.first_missing[k]

    # ------------------------------------------------------------ the person and the defaults
    def age_out(self, r):
        if not self.ageout:
            return
        d = r.dev
        for rid, m in list(d.missing.items()):
            first = self.first_missing.get((r.name, rid))
            if m.get("answered") or first is None or self.day - first < AGE:
                continue
            m["answered"] = True
            wanted = self.wants_deleted(rid)
            if self.ageout == "close" or (self.ageout == "guarded" and self.seen_by_others(r, rid, first)):
                self.ageout_local += 1
                continue
            if d.st.view(rid).alive:
                if wanted:
                    self.ageout_ok += 1
                else:
                    self.ageout_wrong += 1
                    self.wrongly_deleted.add(rid)
                    self.finder_intent.add(rid)               # counted here, so the 0.9 check does not abort
                r.delete_op(rid, via="ageout")
                d.index.pop(rid, None)

    def person(self, r):
        d = r.dev
        n_abs = sum(1 for m in d.missing.values() if not m.get("answered"))
        n_back = len(d.suspect)
        self.answer_reviews(r, everything=True)
        self.act("absence", n_abs)
        self.act("came-back", n_back)
        for rid in sorted(d.sib):
            if any(not r.resolved(rid, h) for h in d.sib[rid]) and d.st.view(rid).alive:
                seen = r.act_resolve(rid)
                if seen:
                    self.act("conflict")
                    keep = parse(r.tree[d.index[rid]])[1] if d.index.get(rid) in r.tree else None
                    for x in seen:
                        if x != keep:
                            self.supersede(rid, x)
        for kind, key, rid in d.review:
            if kind == "duplicate-id" and (rid, key) not in self.dups_done and key in r.tree:
                self.dups_done.add((rid, key))
                body = parse(r.tree[key])[1]
                self.ncap += 1
                nid = f"x{self.ncap}"                          # R27: the later path gets a new id
                r.write(key, rec_text(nid, body))
                self.texts.setdefault(nid, {})[body] = "live"
                if self.texts.get(rid, {}).get(body) == "live" and not any(
                        parse(t) == (rid, body) for t in r.tree.values() if t and not t.startswith(PH)):
                    self.texts[rid][body] = "moved_to_new_id"   # the text now lives under the new id
                self.act("duplicate-id")

    def open_items(self, r):
        d = r.dev
        out = {"absence": sum(1 for m in d.missing.values() if not m.get("answered")),
               "came-back": len(d.suspect),
               "conflict": sum(1 for rid, hs in d.sib.items() for h in hs
                               if not r.resolved(rid, h) and d.st.view(rid).alive
                               and (r.name, rid, h) not in self.conflict_closed)}
        return out

    def age_conflicts(self):
        """A sibling nobody looked at for 30 days: the item closes; the shown version stays shown and the
        sibling stays a value in custody. No `resolve` is logged: a resolve says a person saw the siblings."""
        for r in self.reps:
            d = r.dev
            for rid, hs in d.sib.items():
                for h in hs:
                    k = (r.name, rid, h)
                    if k in self.conflict_closed or r.resolved(rid, h):
                        continue
                    first = self.conflict_first.setdefault(k, self.day)
                    if self.day - first >= AGE:
                        self.conflict_closed.add(k)

    # ------------------------------------------------------------ a day
    def edit(self, r, hot):
        files = self.files(r)
        if not files:
            return
        hotf = [p for p in files if parse(r.tree[p])[0] in hot]
        p = self.rng.choice(hotf if hotf and self.rng.random() < 0.25 else files)
        rid, base = parse(r.tree[p])
        self.supersede(rid, base)
        r.write(p, rec_text(rid, self.new_text(rid, r.name)))

    def create(self, r):
        self.ndoc += 1
        rid = f"d{self.ndoc}"
        r.act_create(rid, self.new_text(rid, r.name), f"{self.contract(r)}/{rid}.md")

    def run_year(self, days=365):
        rng = self.rng
        a, b, c = self.reps
        a.tick()
        a.act_create("type-doc", "folder: docs", "types/doc.md")
        for _ in range(40):
            self.create(a)
        for _ in range(3):
            for r in self.reps:
                self.sync_tick(r)
        hot = {f"d{i}" for i in rng.sample(range(1, 41), 15)}
        self.dups_done = set()
        for day in range(days):
            self.day = day
            self.airplane.clear()
            if rng.random() < 0.5:
                self.airplane.add("B")
            if 40 <= day < 47 or 190 <= day < 250 or 300 <= day < 307:
                self.airplane.add("C")
            for r in self.reps:
                self.sync_tick(r)
            for r, lo, hi in ((a, 3, 8), (b, 2, 5), (c, 0, 2)):
                for _ in range(rng.randint(lo, hi)):
                    self.edit(r, hot)
            if rng.random() < 0.7:
                self.create(a)
            for r in (b, c):
                if rng.random() < 0.3:
                    self.create(r)
            r = rng.choice([a, b])
            files = self.files(r)
            if day % 7 == 2 and files:                           # Finder delete
                p = rng.choice(files)
                rid = parse(r.tree[p])[0]
                self.finder_intent.add(rid)
                self.finder_t[rid] = self.t
                self.supersede_file(r, p)
                del r.tree[p]
            if day % 7 == 4 and self.files(a):                   # deleted in Obsidian with the plugin
                p = rng.choice(self.files(a))
                rid = parse(a.tree[p])[0]
                last = a.tree.pop(p)
                self.supersede(rid, parse(last)[1])
                a.plugin_delete(rid, p, last)
            if day % 14 == 5:                                    # engine delete
                alive = [x for x in a.dev.st.rids() if a.dev.st.view(x).alive and x.startswith("d")]
                if alive:
                    a.act_delete(rng.choice(alive))
            if day % 15 == 7 and self.files(a):                  # engine rename
                p = rng.choice(self.files(a))
                rid = parse(a.tree[p])[0]
                a.act_move(rid, f"{p.rsplit('/', 1)[0]}/{rid}-r{day}.md")
            if day % 30 == 11 and self.files(a):                 # Finder move
                p = rng.choice(self.files(a))
                q = f"inbox/{p.rsplit('/', 1)[1]}"
                if q not in a.tree:
                    a.write(q, a.tree.pop(p))
            if day in (80, 230):                                 # collection rename: one path plan
                cur = self.contract(a)
                new = {"docs": "wiki", "wiki": "kb"}.get(cur, "pages")
                moves = [(rid, f"{new}/{p.rsplit('/', 1)[1]}") for rid, p in sorted(a.dev.index.items())
                         if a.dev.st.view(rid).alive and p in a.tree and p.startswith(cur + "/")]
                path_plan(a, moves, contract=new)
            if day in (90, 180, 270, 360):                       # a conflict-file cleaner
                for p in [p for p in a.tree if ".sync-conflict-" in p]:
                    del a.tree[p]
            if day == 120 and self.files(b):                     # B excludes one file from sync
                self.carrier.sync(b)
                f = rng.choice(self.files(b))
                b.excluded.add(f)
                if self.carrier.cloud.get(f) == b.tree.get(f):
                    del b.tree[f]
                self.carrier.base.setdefault(b.name, {}).pop(f, None)   # as v09 histories.py does
                self.excluded_file = f
            if day == 170:
                b.excluded.clear()
            if day == 280:                                       # B excludes a folder for ten days
                self.carrier.sync(b)
                f = "inbox/"
                b.excluded.add(f)
                for p in [p for p in b.tree if p.startswith(f)]:
                    if self.carrier.cloud.get(p) == b.tree[p] or b.tree[p] == "":
                        del b.tree[p]
                base = self.carrier.base.setdefault(b.name, {})
                for p in [p for p in base if p.startswith(f)]:
                    del base[p]                                # as v09 histories.py does
            if day == 290:
                b.excluded.clear()
            for r in self.reps:
                self.sync_tick(r)
                self.age_out(r)
            if self.persona == "weekly" and day % 7 == 6 and rng.random() < 0.8:
                self.person(a)
            if self.conflict_age:
                self.age_conflicts()
            if day % 30 == 29:
                self.open_.append((day // 30, {r.name: self.open_items(r) for r in self.reps}))
        self.airplane.clear()
        rounds = self.settle_all()
        return self.check(rounds)


def tally(sims):
    months = 12
    raised = {}                       # class -> [per month], device A, and all devices (unique per device)
    raised_all = {}
    records = {}                      # class -> [per month] distinct records with an item raised on A
    acts = {}
    for s in sims:
        seen = set()
        for day, dev, cls, rid in s.raised:
            m = min(day // 30, months - 1)
            raised_all.setdefault(cls, [0] * months)[m] += 1
            if dev == "A":
                raised.setdefault(cls, [0] * months)[m] += 1
                if (m, cls, rid) not in seen:
                    seen.add((m, cls, rid))
                    records.setdefault(cls, [0] * months)[m] += 1
        for day, kind, n in s.actions:
            m = min(day // 30, months - 1)
            acts.setdefault(kind, [0] * months)[m] += n
    k = len(sims)
    f = lambda d: {c: [round(x / k, 1) for x in v] for c, v in sorted(d.items())}  # noqa: E731
    open_end = {}
    for s in sims:
        for m, per in s.open_:
            for dev, cl in per.items():
                for c, n in cl.items():
                    open_end.setdefault(f"{dev}:{c}", [0] * months)[min(m, months - 1)] += n
    return {"raised_on_A": f(raised), "records_with_an_item_on_A": f(records),
            "raised_all_devices": f(raised_all), "person_actions_on_A": f(acts),
            "open_at_month_end": f(open_end)}


def run(n=4, ageout=None, seed0=0, days=365, persona="weekly", conflict_age=False):
    sims, viol = [], []
    wrong = ok = local = 0
    for i in range(n):
        s = Year(seed0 + i, ageout, persona, conflict_age)
        v = s.run_year(days)
        viol += v[:2]
        sims.append(s)
        wrong += s.ageout_wrong
        ok += s.ageout_ok
        local += s.ageout_local
    out = tally(sims)
    out.update({"years": n, "violations": viol[:4], "n_violations": len(viol), "ageout_deletes_intended": ok,
                "ageout_deletes_not_intended": wrong, "ageout_closed_locally": local,
                "records_at_end": sum(len([x for x in s.reps[0].dev.st.rids() if s.reps[0].dev.st.view(x).alive])
                                      for s in sims) // n})
    return out


if __name__ == "__main__":
    import sys
    import time
    t0 = time.time()
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    for mode in (None, "delete", "guarded"):
        r = run(n, mode)
        print(mode, {k: v for k, v in r.items()})
    print("seconds", round(time.time() - t0, 1))
