"""R8 · Kernel-recorded provenance (taint) on everything a module writes.

- Every host call that READS (a record, a module state value, an asset, a provider result) adds what it
  read to the call's taint: record ids, plus the provenance of what was read.
- Every WRITE (state, a derived record, an asset, an embedding, a cached summary) is stamped by the kernel
  with that taint. A module can not choose it: a `derived_from` the module supplies is overwritten.
- Records a module writes carry `derived_from` (record ids) and `generated_by` in their HEADER, written
  by the kernel, so provenance replicates with the record. Device-local state keeps it in a kernel table.
- "Private" is decided at USE time over the closure of provenance (ids, not flags), so a source made
  private later, or deleted (its tombstone keeps its sensitivity), still taints what came from it.
- A generated record whose `derived_from` is missing is of unknown origin: private (fail closed).
- Instance memory persists between calls (a WebAssembly instance's linear memory). So taint is per
  INSTANCE and sticky until the instance is discarded; `mode="per-call"` shows why (it leaks).
- Over-approximation is the price: everything written after a private read in that instance is tainted.
  `declassify` is the explicit human operation that ends it, and is recorded.
"""


class Denied(Exception):
    pass


class Kernel:
    def __init__(self):
        self.records = {}      # id -> {"header": {...}, "body": str, "type": str}
        self.private_types = set()
        self.tombstones = {}   # id -> was_private
        self.state = {}        # (module, key) -> (value, frozenset prov)
        self.assets = {}       # name -> {"bytes": ..., "owner": id|None, "prov": frozenset}
        self.sent = []         # (provider, payload) that left
        self.audit = []

    # ---- privacy -------------------------------------------------------------------------------
    def put_record(self, rid, header, body="", type_="note"):
        self.records[rid] = {"header": dict(header), "body": body, "type": type_}

    def delete(self, rid):
        self.tombstones[rid] = self.own_private(rid)
        del self.records[rid]

    def own_private(self, rid):
        if rid in self.tombstones and rid not in self.records:
            return self.tombstones[rid]
        r = self.records.get(rid)
        if r is None:
            return True  # unknown id: fail closed
        if r["header"].get("sensitivity") == "private" or r["type"] in self.private_types:
            return True
        if r["header"].get("generated_by") and "derived_from" not in r["header"]:
            return True  # generated with unknown provenance
        return False

    def closure(self, prov):
        seen, todo = set(), list(prov)
        while todo:
            x = todo.pop()
            if x in seen:
                continue
            seen.add(x)
            if x.startswith("declassified:"):
                continue
            r = self.records.get(x)
            if r is not None:
                todo.extend(r["header"].get("derived_from", []))
        return seen

    def is_private(self, prov):
        return any(self.own_private(x) for x in self.closure(prov) if not x.startswith("declassified:"))

    def record_private(self, rid):
        return self.is_private({rid})

    def declassify(self, kind, key, by):
        if not by.startswith("human:"):
            raise Denied("only a person can declassify")
        if kind == "state":
            v, _ = self.state[key]
            self.state[key] = (v, frozenset({"declassified:" + by}))
        elif kind == "asset":
            self.assets[key]["prov"] = frozenset({"declassified:" + by})
        self.audit.append(("declassify", kind, key, by))


class Instance:
    """A module instance. `mem` stands for linear memory that survives between calls."""

    def __init__(self, kernel, module, remote_providers=("openai",), mode="sticky"):
        self.k, self.module, self.remote, self.mode = kernel, module, set(remote_providers), mode
        self.mem = {}
        self.taint = set()

    def reinstantiate(self):
        self.mem, self.taint = {}, set()

    def call(self, fn, *args):
        if self.mode == "fresh-per-call":
            self.reinstantiate()
        ctx = Host(self, set(self.taint) if self.mode in ("sticky", "fresh-per-call") else set())
        try:
            return fn(ctx, self.mem, *args)
        finally:
            if self.mode in ("sticky", "fresh-per-call"):
                self.taint |= ctx.taint


class Host:
    def __init__(self, inst, taint):
        self.i, self.k, self.taint = inst, inst.k, taint

    def read(self, rid):
        r = self.k.records[rid]
        self.taint.add(rid)
        return r["body"]

    def state_get(self, key):
        v, prov = self.k.state[(self.i.module, key)]
        self.taint |= prov
        return v

    def state_put(self, key, value):
        self.k.state[(self.i.module, key)] = (value, frozenset(self.taint))

    def read_asset(self, name):
        a = self.k.assets[name]
        self.taint |= a["prov"]
        if a["owner"]:
            self.taint.add(a["owner"])
        return a["bytes"]

    def write_record(self, rid, header, body):
        h = {k: v for k, v in header.items() if k not in ("derived_from", "generated_by")}
        h["generated_by"] = self.i.module
        h["derived_from"] = sorted(self.taint)
        self.k.put_record(rid, h, body)

    def write_asset(self, name, data, owner=None):
        self.k.assets[name] = {"bytes": data, "owner": owner, "prov": frozenset(self.taint)}

    def send(self, provider, payload, declared_ids=()):
        if provider in self.i.remote and self.k.is_private(self.taint):
            raise Denied(f"call tainted by private data: {sorted(x for x in self.k.closure(self.taint) if self.k.own_private(x))}")
        self.k.sent.append((provider, payload))
        result = f"<{provider} result>"
        return result  # the result carries the call's taint: it is in self.taint already
