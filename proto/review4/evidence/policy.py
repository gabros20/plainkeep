"""R23 · One policy boundary for every exit.

STRUCTURAL RULE: a module has two kinds of instance.
  local   may read anything its `reads` grant allows; can NEVER call a remote provider.
  remote  may call remote providers it holds a grant for; receives ONLY PUBLIC INPUT. Every input path is
          filtered by the kernel before the instance sees it: record reads, module state, caches, query
          results and snippets, attachments, job arguments, and the results of local providers.
There is no "fresh instance" escape: the input surface, not the instance's lifetime, carries the rule.

LABELS: everything a module writes gets a kernel-assigned label = the set of sources its instance has
read (sticky per instance). Sensitivity is computed at USE time from the label's closure
(provenance07.Kernel.is_private semantics: private record, private type, generated without derived_from,
deleted-but-private, unknown id -> private). Labelled sinks: module state, caches, attachments, module
logs, job arguments, provider requests, derived records (header derived_from), every export.

EXPORTS: export(kind, items) refuses or omits any labelled item that is private for an outside
destination; the decision uses the label at export time.
"""


class Denied(Exception):
    pass


class Kernel:
    def __init__(self):
        self.records = {}
        self.private_types = set()
        self.tombstones = {}
        self.state = {}          # (module, key) -> (value, label)
        self.cache = {}          # (module, key) -> (value, label)
        self.attachments = {}    # name -> (bytes, owner, label)
        self.logs = []           # (module, message, label)
        self.jobs = []           # {"module", "args", "label"}
        self.requests = []       # (provider, payload, label, remote)
        self.sent = []           # what actually left the machine
        self.providers = {"embed-remote": True, "llm-remote": True, "embed-local": False}

    # ---- sensitivity -------------------------------------------------------------------------------
    def put_record(self, rid, header, body="", type_="note"):
        self.records[rid] = {"header": dict(header), "body": body, "type": type_}

    def delete(self, rid):
        self.tombstones[rid] = self.own_private(rid)
        del self.records[rid]

    def own_private(self, rid):
        if rid.startswith("provider:"):
            return False
        if rid in self.tombstones and rid not in self.records:
            return self.tombstones[rid]
        r = self.records.get(rid)
        if r is None:
            return True
        h = r["header"]
        if h.get("sensitivity") == "private" or r["type"] in self.private_types:
            return True
        if h.get("generated_by") and "derived_from" not in h:
            return True
        return False

    def closure(self, label):
        seen, todo = set(), list(label)
        while todo:
            x = todo.pop()
            if x in seen:
                continue
            seen.add(x)
            r = self.records.get(x)
            if r is not None:
                todo.extend(r["header"].get("derived_from", []))
        return seen

    def is_private(self, label):
        return any(self.own_private(x) for x in self.closure(label))

    # ---- the index (rebuildable): query results carry the labels of the records they came from -----
    def search(self, q):
        return [(rid, r["body"][:80], frozenset({rid})) for rid, r in sorted(self.records.items())
                if q.lower() in r["body"].lower()]

    # ---- instances -------------------------------------------------------------------------------
    def instance(self, module, kind):
        return Instance(self, module, kind)

    def run_job(self, module, fn, kind):
        """Hand queued jobs to an instance; private-labelled jobs never go to a remote instance."""
        done, refused = 0, 0
        for job in [j for j in self.jobs if j["module"] == module]:
            if kind == "remote" and self.is_private(job["label"]):
                refused += 1
                continue
            inst = self.instance(module, kind)
            inst.taint |= job["label"]
            fn(Host(inst), job["args"])
            done += 1
        self.jobs = [j for j in self.jobs if j["module"] != module]
        return done, refused

    # ---- exports -----------------------------------------------------------------------------------
    def export(self, items, outside=True):
        """items: [(name, value, label)]. Returns (written, refused names)."""
        out, refused = {}, []
        for name, value, label in items:
            if outside and self.is_private(label):
                refused.append(name)
            else:
                out[name] = value
        return out, refused

    def exportable_logs(self):
        return [(f"log:{m}:{i}", msg, lab) for i, (m, msg, lab) in enumerate(self.logs)]

    def exportable_attachments(self):
        return [(n, b, lab | ({o} if o else set())) for n, (b, o, lab) in self.attachments.items()]

    def exportable_state(self):
        return [(f"state:{m}:{k}", v, lab) for (m, k), (v, lab) in self.state.items()] + \
               [(f"cache:{m}:{k}", v, lab) for (m, k), (v, lab) in self.cache.items()]


class Instance:
    def __init__(self, kernel, module, kind):
        assert kind in ("local", "remote")
        self.k, self.module, self.kind = kernel, module, kind
        self.mem = {}
        self.taint = set()


class Host:
    """The ONLY surface a module instance has. For a remote instance every input is filtered to public."""

    def __init__(self, inst):
        self.i, self.k = inst, inst.k

    def _admit(self, label):
        if self.i.kind == "remote" and self.k.is_private(label):
            return False
        self.i.taint |= set(label)
        return True

    # inputs
    def read(self, rid):
        if not self._admit({rid}):
            raise Denied(f"remote instance: {rid} is private")
        return self.k.records[rid]["body"]

    def state_get(self, key):
        v = self.k.state.get((self.i.module, key))
        if v is None or not self._admit(v[1]):
            return None              # the remote instance sees only the public partition
        return v[0]

    def cache_get(self, key):
        v = self.k.cache.get((self.i.module, key))
        if v is None or not self._admit(v[1]):
            return None
        return v[0]

    def query(self, q):
        return [(rid, snip) for rid, snip, lab in self.k.search(q) if self._admit(lab)]

    def read_attachment(self, name):
        b, owner, lab = self.k.attachments[name]
        if not self._admit(lab | ({owner} if owner else set())):
            raise Denied(f"remote instance: attachment {name} is private")
        return b

    # outputs (labelled with the instance's taint)
    def _label(self):
        return frozenset(self.i.taint)

    def state_put(self, key, value):
        self.k.state[(self.i.module, key)] = (value, self._label())

    def cache_put(self, key, value):
        self.k.cache[(self.i.module, key)] = (value, self._label())

    def write_attachment(self, name, data, owner=None):
        self.k.attachments[name] = (data, owner, self._label())

    def log(self, message):
        self.k.logs.append((self.i.module, message, self._label()))

    def enqueue(self, args):
        self.k.jobs.append({"module": self.i.module, "args": args, "label": self._label()})

    def write_record(self, rid, header, body):
        h = {k: v for k, v in header.items() if k not in ("derived_from", "generated_by")}
        h["generated_by"] = self.i.module
        h["derived_from"] = sorted(self.i.taint)
        self.k.put_record(rid, h, body)

    def send(self, provider, payload):
        remote = self.k.providers[provider]
        label = self._label()
        self.k.requests.append((provider, payload, label, remote))
        if remote and self.i.kind != "remote":
            raise Denied("local instance: remote providers are unreachable")
        if remote and self.k.is_private(label):          # defence in depth; unreachable by construction
            raise Denied("private label on a remote request")
        if remote:
            self.k.sent.append((provider, payload))
        self.i.taint.add("provider:" + provider)
        return f"<{provider} result>"


def manifest_verdicts(manifest, private_types):
    """The r7 contradiction, as two checks over one manifest. Returns (r7 §6.2 verdict, r7 §6.5 verdict, R23)."""
    reads_private = any(t in private_types for t in manifest["reads"]) or "*" in manifest["reads"]
    remote = any(p.get("remote_ok") for p in manifest["providers"].values())
    v62 = "allowed: fresh instance for send calls" if reads_private and remote else "allowed"
    v65 = "refused: remote_ok module cannot read private records" if reads_private and remote else "allowed"
    r23 = ("allowed: local instances read private, remote instances get public input only"
           if reads_private and remote else "allowed")
    return v62, v65, r23
