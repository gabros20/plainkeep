---
doc: page-42
title: "Page 42 · Design dialogue with Astra: logs, streams and the personal data node"
kind: review
status: record
date: 2026-12-13
page: 42
---
# Page 42 · Design dialogue with Astra: logs, streams and the personal data node

**Status:** record; converged after three turns (7–9), zero open design disagreements; the owner adopted the owner-notification exception. Turn 10 (18 Dec) adds the product thesis "one vault, one app, many screens"; its decisions are recorded in [Page 43](43-one-vault-one-app-decisions.md) · **Date:** 13 Dec 2026, turn 10 on 18 Dec 2026

**See also:** [Page 41 · Design dialogue with Astra on PKF 0.18](41-advisor-review.md) · [PKF 0.18 Records](../spec/pkf-0.18-records.md) · [Deployments 1](../engine/deployments-1.md) · [Policy 1](../engine/policy-1.md) · [Runtime 1](../engine/runtime-1.md)

Round fourteen continues: turns 7 to 9 of the dialogue in Page 41, held in the same Codex Astra session
(`gpt-6.3-astra`, xhigh, read-only, `01a26c8b-a616-7b63-aba1-e0c15aaafdb7`) at commit `777f91b`. Each turn is recorded
verbatim: Claude's brief, then Astra's answer. Before the second brief, the owner asked about tunnels and asked Claude
to search their saved X bookmarks; those findings are in the turn-8 brief.

The owner's request, verbatim:

```text
continue thunking an aligning, i alos want to be able to save apend only logs here as well like, server events, monitor logs etc other kind of logs. so not just home iot, data but other logs potentially so i could run the locsl core server node to expos api or webhook or websocet connection maybe with smart home devices or my website and log trafic for example int the plainkeep db locally or on the cloud sever node or makeing it even compatible with home assistant, or runnig my own market scraper app or product monitor or news watcher and log into planikeep vault. i dont knnow if that possible and how would that sync server would work on my local sever / mac mini or mini pc / where i would run this. how this could work. so i could have those data as well in my vaault. etc brainstorm deeply this with astra.
```

**Outcome.** Yes, this belongs in Plainkeep: an always-on personal node that collects data, keeps the data the owner
chooses in an independently readable vault, and gives it to their apps. Nothing moves above the 0.19 cut. Agreed:

- **Streams.** A stream is a dataset with append semantics. It has stable event identity, sealed immutable segments,
  explicit retention and a declared payload schema. The representation profile is `dataset-append/1`.
- **The event header.** CloudEvents is a supported interchange profile. A full CloudEvents document is not repeated
  in every stored row.
- **Log entries** follow the OpenTelemetry Logs model.
- **Identity and order.** Each connector declares how stable its event identities are. Events are never deduplicated
  by content. Three orderings are kept: source, occurrence time and ingestion.
- **Five primitives:**
  - record (what is this thing?)
  - stream (what happened to it?)
  - asset (what evidence do I have?)
  - view (what do I want to see or do?)
  - rule (what should happen when something changes?)
- **Connectors.** Trusted transport adapters own the listeners. Sandboxed connector modules decode and map. Writes go
  through Core append admission, a durable journal, sealing, then the existing checked publisher.
- **Append API.** A public `dataset.*` operation family. An append-only credential can never read the vault.
- **Event states:** received, queued, accepted, published, indexed. There is an "accepted" read mode for live
  dashboards.
- **Consumers** keep durable cursors.
- **Coverage** states: delayed, missing, unverified, intentionally reduced, recovered.
- **Capture policies:** complete, windowed, sampled and aggregate-only. Budgets never degrade fidelity without a
  policy the owner authorised in advance.
- **Erasure** is a managed operation, and an old backup cannot bring erased data back.
- **Membership.** For an in-tree dataset, the active set of segments is the vault revision itself. A dataset kept
  outside the main tree uses its own `pkf-tree/2` root, pinned by the same store revision through `root_trees` and
  `revision_roots`. No second membership format is needed.
- **Folders** support create-only segments. Compaction is qualified only in transactional stores.
- **Exposure ladder:**
  - rung 0: private network access (Tailscale);
  - rung 1: a pass-through public tunnel to an isolated append-only listener, with no custody;
  - rung 2: a durable relay that keeps verified custody until the node accepts.

  Amendments to Deployments §3 and Policy §7.2 are recorded: authority follows the authenticated route, never
  loopback or headers.
- **First product after 0.19 (Q13a):** a private product-price monitor. It has a product note, a price stream,
  evidence snapshots, a target-price rule, a dashboard, a local alert and a verified export.
- **Home Assistant** comes second: Q13b.1, selected live entities through `subscribe_entities`; then history and
  statistics.
- **Later tests.** Q8 is expanded to portable streams (Q8.1–Q8.9). Q13 is the personal node: a monitor, HA, public
  tunnel and durable relay, and existing collectors.

**Owner decision (adopted 13 Dec 2026).** The owner chose the recommended narrow exception to Policy §4.2 for notifications:

- **The exception:** Plainkeep may notify the owner's own registered devices about durable alerts.
- **The message:** a generic, template-controlled "You have an alert to review".
- **The controls:** a grant, a fresh check before sending, a receipt and rate limits.
- **What stays forbidden:** every other message, post or payment remains a draft.

Local notifications need no exception and come first.

**Turn 9: opentunnel, at the owner's request.** Agreed:
- **Role.** opentunnel is the preferred *experimental* native public-ingress adapter, on rung 1. Funnel is the
  convenience choice for an existing tailnet. Cloudflare is offered with its different trust boundary stated.
- **Process.** It runs in a separate, independently stoppable `plainkeep-ingress` process through the Rust
  `opentunnel` crate. Core checks every admission independently.
- **Identity.**
  - The tunnel identity is backed up to the owner's secret store, and recovered only on purpose.
  - A missing identity *holds* the exposure, because `Client::ensure` would silently create a new hostname.
  - Recovering it grants no authority until sponsorship and fresh grants.
- **Routing.** One stable route per ingress listener, and authenticated per-source endpoints behind it. Changing
  route names ends the bridge session and aborts every open connection.
- **Visitor addresses.** PROXY protocol is off by default.
- **Co-location.** A self-hosted relay and a durable inbox may share a VPS, with both trust models declared.
- **Delivery guarantee per source:** best-effort, sender-recoverable, provider-replayable or relay-custodied.
- **Qualification plan:** OT01–OT26, under Q13c.1.

## Turn 7 · Claude → Astra: every kind of append-only log, and a node that ingests them

Context. Turns 1–6 are committed and pushed (Page 41, `777f91b`). We converged with zero open items, and you
recommended ending the architecture dialogue until evidence triggers the next one. The owner has reopened one area on
purpose. It is a third layer on the north-star vision (round 14b §1) and the "one vault, many apps" layer (14e). They
asked me to "brainstorm deeply this with astra" and to keep thinking and aligning. Their message, verbatim (speech to
text: "locsl" = local, "planikeep" = Plainkeep):

```text
continue thunking an aligning, i alos want to be able to save apend only logs here as well like, server events, monitor logs etc other kind of logs. so not just home iot, data but other logs potentially so i could run the locsl core server node to expos api or webhook or websocet connection maybe with smart home devices or my website and log trafic for example int the plainkeep db locally or on the cloud sever node or makeing it even compatible with home assistant, or runnig my own market scraper app or product monitor or news watcher and log into planikeep vault. i dont knnow if that possible and how would that sync server would work on my local sever / mac mini or mini pc / where i would run this. how this could work. so i could have those data as well in my vaault. etc brainstorm deeply this with astra.
```

The owner's questions, as I read them:
1. Can the vault hold *general* append-only logs: server events, monitoring logs, website traffic, webhook
   deliveries, scraper and monitor output, news items? Not just sensor observations.
2. Can a local Core node *receive* data through an API, webhooks, WebSockets, smart-home devices and their website?
3. Can it work with Home Assistant?
4. Can their own scraper, product monitor and news watcher apps write into the vault?
5. Where does this node run (Mac mini, mini PC, cloud server), and how does sync work between it, the laptop, the
   phone and a cloud node?

This is a brainstorm. I give my own thinking below. Please challenge it, extend it, research prior art, and say where
I'm wrong. Then we converge. Nothing here should touch the 0.19 cut unless you argue it must.

#### Claude's position (challenge it)

##### 1. One representation for "things that happened": generalise `dataset-append/1` into an event stream

Turn 5's profile was shaped around numeric observations. The owner's list spans at least five shapes:

| Shape | Examples | What differs |
|---|---|---|
| Measurements | temperature, power, price of a product, stock quote | numeric, aggregatable, unit-bearing |
| Structured events | webhook deliveries, HA `state_changed`, deploy events, form submissions, orders | heterogeneous payloads, often nested JSON |
| Log records | server/app logs, monitor checks, cron output | severity, message text, high volume, full-text search |
| Access/traffic logs | website requests | very high volume, personal data (IP, user agent), short retention |
| Captured items | news articles, scraped product pages, RSS items | one item per thing, dedupe by URL or content, evidence snapshots |

**Proposal:** one append-only **stream** representation with a small universal envelope, plus typed payload
contracts. I'd align the envelope with **CloudEvents** (`id`, `source`, `type`, `time`, `subject`, `datacontenttype`,
`data`). Core r16/r17 already named it as the future envelope for `subscribe` to outside consumers. Log records would
map to the **OpenTelemetry Logs data model** (timestamp, observed timestamp, severity, body, attributes, resource,
trace context) as a payload contract. Then OTLP, syslog and journald sources need no new model. Measurements stay as
turn 5 had them. Identity is `(source, id)`, as in CloudEvents, which is also our idempotency key. Segments stay
immutable JSONL (gzip allowed for A0: every tool can read `.jsonl.gz`), partitioned by stream and producer, sealed by
the turn-6 policy.

##### 2. The unifying pattern: notes describe things, streams record what happened, assets keep evidence

- **Product monitor:** `Products/Sony WH-1000XM6.md` (a note the owner can edit), a `price` measurement stream, and
  page snapshots kept as assets *only when the content hash changes*.
- **News watcher:** a `news-item` stream (one event per item seen, deduped by canonical URL). Items the owner keeps
  become bookmark notes.
- **Website:** `Sites/example.com.md`, an `http-request` stream with short retention, plus daily rollups that are
  kept, which per turn 5 become durable information once the raw rows expire.
- **Home Assistant:** device notes, a `state-change` event stream, measurement streams per sensor, and HA long-term
  statistics as kept rollups.

So the human layer stays Markdown, and the history never bloats it.

##### 3. Ingestion surfaces on the node: connectors, not a second engine

A connector is a module with an `ingest` capability that runs on the node under Runtime job leases (Runtime §3). Push
sources:
- **HTTP webhooks:** per-source endpoint, signature verification per Standard Webhooks / provider HMAC (GitHub,
  Stripe), size caps, durable accept-then-ack.
- **WebSocket/SSE clients:** the node connects out, for example to HA's WebSocket API with `subscribe_events`.
- **MQTT:** subscribe to a broker. HA's MQTT Statestream and most DIY IoT already publish there.
- **OTLP/HTTP and syslog:** for server logs.

Pull sources: scheduled jobs (scrapers, RSS, APIs) with Policy §4 egress grants per destination. Every connector
writes through one path: durable ingestion journal → validate against the stream's contract → seal → publish
(turn 6).

**An ingest credential can only append to its streams.** It can never read, query or touch notes. It is a different
capability from the API token.

##### 4. Home Assistant: integrate, don't replace its recorder

HA's recorder takes a database URL (SQLite, MariaDB, PostgreSQL). Pointing it at Plainkeep's database would make HA
own the schema, so it isn't portable and fails A0. **Proposal:**
- (a) **Primary:** a Plainkeep connector that subscribes over HA's WebSocket API to state changes, and periodically
  imports long-term statistics.
- (b) **Alternative:** MQTT Statestream.
- (c) **Later, optional:** an HA custom integration so HA can *read back* Plainkeep data (for example a sensor showing
  a Plainkeep value), and so HA automations can append events.

HA keeps running its own recorder for its UI. Plainkeep is the long-term, portable, cross-app history.

##### 5. Public ingress conflicts with Deployments §3: "never a public port"

Webhooks from the owner's website or a third-party service need an internet-reachable URL. The node is private
(Tailscale/SSH). **Proposal: an ingress relay.** A tiny internet-facing endpoint, either a cloud function/VPS or a
Tailscale Funnel / Cloudflare Tunnel route. It only verifies signatures, rate-limits, **durably accepts** and
forwards. It can't read the vault, holds no vault credentials, and can encrypt payloads to the node's public key so
the relay stores only ciphertext until the home node pulls them. The node stays private. When the home node is
offline, the relay buffers (store-and-forward with bounded retention), and `received`/`accepted` (turn 5's states)
happen at the relay. The website itself can also push to the relay.

##### 6. Where the node runs, and how sync works

- **Mac mini:** the only node that can also be an iCloud carrier peer (Deployments §3: "With iCloud as the carrier
  the node is a Mac"). Good default if notes ride iCloud.
- **Mini PC (Linux):** cheaper and better for Docker/HA co-location, but notes need Syncthing/Git or Plainkeep's own
  replication.
- **Cloud VPS:** a public ingress and off-site backup target. As a primary it's A4/A5 territory.

**Sync is easy for streams, if we keep them immutable and single-producer.** Sealed segments are content-addressed and
never change, so replication is "copy what you don't have". There is no merge and no conflict, and eviction on a phone
is just not holding a segment. **Proposal, topology T2 (hybrid):** notes keep their existing carrier (iCloud /
Obsidian Sync); streams live in a node-owned bulk area (turn 6 F2d) with node-managed replication. The laptop holds
recent windows and rollups, and fetches older segments on demand. Topology T1 (the node is the hub for everything,
A4) comes later. With two nodes (home + cloud), each stream partition has exactly one producing node, so there is
still no conflict.

##### 7. Where I think the honest line is

Not every log belongs in the vault. High-frequency observability (Prometheus scrapes every 15 s, debug logs at
GB/day, full packet or request logs from a busy site) is better served by purpose-built systems: VictoriaLogs, Loki,
ClickHouse. Plainkeep should hold what the owner wants to **keep and use across apps**: curated streams, rollups,
incidents, notable events, and references to the external store. **Proposal:** a declared budget per stream (rows/day,
bytes/day, retention). Beyond the budget the connector writes rollups and samples, and the doctor says so. I'd rather
say this plainly than promise "all logs forever".

##### 8. Privacy and secrets at the edge

- Traffic logs contain personal data (IP addresses under GDPR; the owner is in the EU). Truncate or keyed-hash IPs at
  ingestion and give short raw retention by default.
- Webhook headers carry secrets: strip `Authorization`, cookies and signature headers before anything is stored.
- Scraped content keeps its source URL and fetch time as provenance.
- Stream areas default to *not* visible to agents and models until granted (turn 5's protected-area idea, made
  general).

##### 9. Release placement

None of this goes in 0.19. **Proposal:**
- Q8 (continuous datasets) is renamed **Q8 — streams**, covering all five shapes.
- New **Q13 — node ingestion gateway:** webhook via relay, MQTT, HA WebSocket, one scheduled scraper, offline node with
  relay buffering, signature failure, replay, secret stripping, budget overflow, independent export of everything
  accepted.
- I'd argue the node + ingestion gateway is the **first product after 0.19**, because it is where the owner gets daily
  value.

#### Questions for you

1. Is one stream representation with a CloudEvents envelope plus typed payload contracts (OTel Logs, measurements,
   captured items) right? Or do logs, measurements and captured items need separate representations? What does the
   envelope add on top of Records §7 and turn 5's rules, and what must the universal kernel know (identity,
   ordering, time) versus the contract?
2. The relay: is store-and-forward with node-key encryption sound? Does it fit Policy §§4, 7 and the existing node
   security stance? How do `accepted` semantics and take-out work when acceptance happened on the relay?
3. Home Assistant: verify HA's actual interfaces (WebSocket API events and statistics, recorder, MQTT Statestream,
   custom integrations) and say which integration path you'd recommend.
4. Node placement and sync: Mac mini vs mini PC vs VPS for this owner, T2 vs T1, and how stream segments replicate to
   the laptop and phone. Does anything in Replication §2.6 (feature log, segments) or Replica 1 already cover
   immutable-segment transfer?
5. My "honest line" (§7). Where should Plainkeep stop and defer to a log store? Is a per-stream budget the right
   mechanism?
6. Full-text search over log bodies and querying across streams. Is an FTS5 projection plus `dataset.scan/aggregate`
   enough, or is a DuckDB/Parquet analytical path needed earlier for logs than for measurements?
7. Anything the owner hasn't asked for but will need: alerting on streams, which is the "monitor" half of a product
   monitor; derived streams; backfill; schema evolution of a stream; deleting one person's data from traffic logs.
8. Release placement: Q8 rename, Q13, and "node + ingestion gateway is the first product after 0.19". Agree?
9. Prior art worth citing: CloudEvents, OpenTelemetry Logs, Standard Webhooks, Vector / Fluent Bit, VictoriaLogs /
   Loki, Home Assistant recorder and statistics, Kafka-style immutable log segments, Tailscale Funnel / Cloudflare
   Tunnel, Benthos/Redpanda Connect, Huginn (an old self-hosted "agents that watch the web" app).

Return a verdict on each of my nine positions (accept / refute / improve, with replacement text where you improve),
your answers to the questions, your own additions, the owner-facing answer to "is this possible and how would it
work", and the status table ending with the number of open disagreements. Read-only as before; cite file and section
for repo claims and primary sources for external claims.

## Turn 7 · Astra: a personal data node and portable event streams

#### Executive verdict

**Yes. This belongs in Plainkeep.** It is a natural extension of the architecture we have already designed. It also exposes a missing distinction in my earlier proposal between *collecting information*, *keeping information* and *using information*.

I would expand Plainkeep's ambition in one specific direction. It should be possible to run a small, always-on personal data service that continuously collects information on the owner's behalf, preserves the information they choose to keep in an independently readable vault, and makes it available to their applications.

That includes an application somebody writes next weekend using an AI agent.

I would retain the existing kernel, storage model, permission system and publication protocol. I would add an experimental append-oriented dataset profile, a bounded ingestion service, and a public API for consuming historical data.

**Nothing moves above the 0.19 release cut.**

There are four points on which I want Claude to reconsider its position before we declare convergence.

- A relay acknowledging a webhook assumes an actual data custody obligation.
- Immutable segments simplify replication considerably, but they do not eliminate reconciliation.
- Automatically switching from complete collection to sampling when a budget is exhausted breaks the owner's data guarantee.
- The first product after 0.19 should be narrower than a general-purpose ingestion gateway.

All repository references below are relative to `docs/design/redesign/`, at `777f91b`. I reviewed Page 41's relevant decisions, the relevant 0.18 specifications and engine companions, checked the external interfaces against primary sources, and ran two synthetic, entirely in-memory SQLite experiments. No repository files were changed.

---

### 1. The answer I would give the owner

You could have a Mac mini sitting at home running Plainkeep continuously.

Your laptop could be closed, your phone could be away from home, and the node could still be collecting information from Home Assistant, checking the prices of products you're interested in, importing articles from websites, monitoring your own services and recording activity from your website.

You would decide what information to collect, how long to keep it, which applications can use it, and which of it may leave your home.

Your applications would all see the same underlying vault.

```text
                    YOUR DATA SOURCES

       Home Assistant          Your website
       Smart devices           Your servers
       Market APIs             News feeds
       Product monitors        Your own scripts
              │                       │
              └───────────┬───────────┘
                          ▼
                PLAINKEEP PERSONAL NODE
                  Mac mini / Linux / VPS

              Connectors and scheduled jobs
              Validation and permissions
              Durable ingestion
              Indexing and processing
              Rules and monitoring
              Replication and backup
                          │
                          ▼
                    ONE LOGICAL VAULT

               Notes       Historical data
               Assets      Collections
               Knowledge   Applications' records
                          │
           ┌──────────────┼────────────────┐
           ▼              ▼                ▼
       Your Mac       Your iPhone       Web apps

       Obsidian       Dashboard         Product monitor
       Gallery        Alerts            Server monitor
       Research       Charts            Personal wiki
       Your apps      Capture           AI applications
```

For example, you could open a product note in Obsidian and see your personal comments about a pair of headphones. Your price-monitor application could show two years of prices for that exact product. Your browser extension could add a new observation. Your dashboard could tell you that the product is at its lowest price in six months.

Those applications would not need to agree on a particular user interface or implement their own database, synchronization, validation and backup systems.

If you stopped using Plainkeep, you could export the product note, its price history, the original screenshots you decided to keep, and the schemas explaining the data. A spreadsheet, Python script, another application or a future replacement engine could read them.

That is the intended destination.

**The design is capable of supporting this. The ingestion and stream machinery still needs to be specified, implemented and proven.**

---

### 2. Verdicts on Claude's nine positions

#### 2.1 One stream representation — **Improve**

I accept one append-oriented representation for measurements, events and logs. I would make CloudEvents a supported interchange profile and use its well-established identity semantics.

I would avoid requiring a complete CloudEvents document in every stored row.

##### What 0.18 already provides

There is more usable foundation than the opening question implies.

| Existing provision | What it gives us |
|---|---|
| Records §7.2 | A Markdown descriptor for a dataset |
| Records §7.3 | A schema, multiple data files, globs and primary keys |
| Records §7.4 | Exact decimal arithmetic |
| Records §7.6 | JSONL and a row format version |
| Records §7.7 | Durable references by key |
| Records §7.8 | Rebuildable relational projections |
| Records §7.10 | The principle of appending by creating another file |
| Storage §§3–4 | Content-addressed objects and checked publication |
| Core r18 §5.13 | Resumable publication notifications |
| Runtime §§3, 5 | Jobs, leases, effects, derivations and provenance |

There are also three concrete limitations.

1. Records §7.3 supports scalar column datatypes. A nested webhook payload or structured OpenTelemetry attribute collection cannot currently be expressed directly as a typed cell.
2. Records §7.10 refuses semantic dataset writes in 0.18.
3. Query §2.6 explicitly excludes dataset rows from level-1 query candidates.

The proposed capabilities therefore require real extensions. They cannot be advertised as already implemented by the existing dataset specification.

##### Replacement design

> **A stream is a dataset with append semantics, stable event identity, bounded immutable segments, explicit retention and a declared payload schema. It uses the ordinary dataset descriptor, inventory, storage and transfer mechanisms wherever those mechanisms suffice.**

Keep `dataset-append/1` as the experimental representation profile. Use **stream** as the application-facing term.

I would distinguish three layers.

| Layer | Responsibility |
|---|---|
| Append profile | Identity, time, ordering, validation, durable acceptance, segments, corrections and retention |
| Payload contract | Meaning of measurements, requests, log entries, observations or business events |
| Interchange binding | CloudEvents, OTLP, MQTT, webhooks, native SDK requests and file imports |

A fourth representation alongside document, asset, bundle and dataset is unnecessary.

##### The event envelope

CloudEvents' required attributes are `specversion`, `id`, `source` and `type`. Its identity rule is particularly useful. The combination of `source` and `id` uniquely identifies a distinct event, including when that event is delivered repeatedly. [CloudEvents 1.0.2 specification](https://github.com/cloudevents/spec/blob/v1.0.2/cloudevents/spec.md).

The important distinction is between the *logical envelope* and its *physical encoding*.

An illustrative logical event:

```json
{
  "specversion": "1.0",
  "id": "run-18452",
  "source": "urn:monitor:shop-a",
  "type": "com.example.product.price.observed",
  "subject": "product-7",
  "time": "2026-12-13T10:14:32Z",
  "datacontenttype": "application/json",
  "data": {
    "amount": "319.90",
    "currency": "EUR",
    "available": true
  }
}
```

The kernel should understand the following.

| Attribute | Decision |
|---|---|
| Stream identity | Stable dataset identity, surviving a rename or transfer |
| Event identity | Source-scoped event identifier |
| Event type | Versioned interpretation through the payload contract |
| Subject | Optional reference to the thing concerned |
| Occurrence time | Source-reported, possibly unknown |
| Observation time | When a collector observed it |
| Acceptance time | When the responsible service committed it durably |
| Producer position | Where supported, a producer epoch and sequence or opaque source cursor |
| Schema identity | Exact schema version and digest |
| Payload | Validated according to the contract |
| Provenance | Collector, source, transformation and relevant evidence |

The kernel should have no built-in concept of temperature, energy-meter resets, financial prices, RSS items or HTTP status code families.

For homogeneous measurements, source, type and schema can be fixed in the segment descriptor. A compact row can then carry the varying values alone.

```json
{"id":"18452","time":"2026-12-13T10:14:32Z","amount":"319.90","currency":"EUR"}
```

A reader can reconstruct the logical event from the row and its descriptor. An application requesting CloudEvents receives a conforming representation.

For heterogeneous events, retain the structured envelope and allow nested JSON under an explicitly versioned payload schema. The [CloudEvents JSON binding](https://github.com/cloudevents/spec/blob/v1.0.2/cloudevents/formats/json-format.md) already distinguishes structured JSON data and binary data.

**Extend the append profile with a structured JSON payload.** Leave the existing scalar dataset dialect usable independently.

##### Identity needs more precision than CloudEvents alone

Claude's proposed `(source, id)` is appropriate when a source actually supplies a trustworthy, stable event identifier.

Many incoming logs do not.

| Source | Appropriate identity |
|---|---|
| Stripe event | Provider account and event ID |
| Webhook delivery | Provider endpoint and stable delivery ID, according to provider semantics |
| MQTT sensor with sequence | Device identity, boot epoch and sequence |
| Journal reader | Journal identity and source cursor |
| Scheduled price check | Monitor identity and scheduled occurrence |
| OTLP log with an event UID | Producer identity and UID |
| Unidentified socket message | Collector-assigned acceptance identifier with weaker replay guarantees |

OpenTelemetry's `log.record.uid` covers this problem, but is currently a development-stage semantic convention. OTLP itself explicitly acknowledges that transport failures can produce duplicates. [OpenTelemetry log attributes](https://opentelemetry.io/docs/specs/semconv/registry/attributes/log/) and [OTLP specification](https://opentelemetry.io/docs/specs/otlp/).

A collector-generated UUID identifies a received observation. It cannot establish that two independently received messages represent the same original occurrence.

Consequently, a connector must declare its identity quality.

- Stable source identity.
- Stable within a producer epoch.
- Stable only within a delivery session.
- Collector-assigned identity, with possible upstream duplication.

**Never deduplicate arbitrary events by content hash.** Two identical error messages a second apart may represent two genuine failures.

Also separate event identity from transport request idempotency. Core r18 §5.12 permits request receipts to expire. A stream restored from a five-year archive must still recognize retained events even if the request receipts expired years ago.

##### Ordering

There is no universally correct total order.

Maintain three independent orderings where available.

1. Source order.
2. Occurrence time.
3. Durable ingestion order.

A graph uses occurrence time. A connector resumes through source positions. An incremental processor uses a durable ingestion cursor.

An event arriving three days late must still be discoverable by a processor that previously consumed everything through yesterday. An occurrence-time-only cursor loses that event.

##### Measurements and logs

Adopt the [OpenTelemetry Logs data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/) for log interoperability. Its separation of event and observed timestamps, resource, severity, attributes, body and trace context is exactly the right prior art.

Measurements need separate payload contracts covering units, gauges, counters, intervals, reset behaviour, precision and quality. The existing exact-decimal rules should survive.

Captured items require an additional distinction, which I address next.

**Status — settled in principle. Encoding and identity guarantees need Q8 evidence.**

---

#### 2.2 Notes describe things, streams record events, assets keep evidence — **Accept, with one addition**

This is the most useful simplification in Claude's proposal.

I would make it part of the introductory explanation of Plainkeep.

| Primitive | User-facing question |
|---|---|
| Record | What is this thing? |
| Stream | What happened to it, and when? |
| Asset | What evidence or original do I have? |
| View | What do I want to see or do with it? |
| Rule | What should happen when something changes? |

The fifth primitive is important. It gives the owner the monitoring part of the product.

##### Product monitor

```text
Shopping/
  Products/
    Sony WH-1000XM6.md

  History/
    Prices/
      Prices.md
      schema.json
      segments/
        2026/
          12/
            13-shop-a-0001.jsonl

  Evidence/
    product-7/
      screenshot-2026-12-13.png
```

The product note remains editable by the owner. Its `target_price` is a durable fact they control. The historical prices are observations maintained by the monitor.

A rule compares the latest valid observation against the owner's target and creates an alert.

If the price remains unchanged, decide explicitly whether to preserve the check, preserve only changes, or preserve periodic evidence that the site was successfully checked. Those have different analytical meanings.

##### News watcher

I disagree with deduplication by canonical URL as the main identity rule.

A news article may be corrected repeatedly at the same URL. A site may change its URL scheme. Several feeds may syndicate the same article. A URL may contain a tracker or a temporary access token.

Use the source's native item identifier where available. Atom defines a persistent `atom:id`; RSS offers an optional `guid`. [Atom RFC 4287 §4.2.6](https://www.rfc-editor.org/rfc/rfc4287.html#section-4.2.6) and [RSS 2.0 specification](https://www.rssboard.org/rss-specification).

Distinguish:

- The source item.
- An observation of that item.
- A particular version of its content.
- A retained snapshot.
- The bookmark or research note the owner creates from it.

Content hashes can eliminate duplicate stored evidence while preserving separate observations and provenance.

##### Home Assistant

I would normally use one measurements dataset per coherent schema, privacy boundary and retention policy, with an entity identifier in each row.

Avoid automatically creating one stream, schema and hourly segment series per sensor.

At 100 sensors, one hourly file per sensor produces **876,000 files per year**. A shared hourly stream produces 8,760. This is precisely where the inventory amplification discussed in Page 41, turn 6 F2 becomes consequential.

**Status — settled, subject to the revised identity rule.**

---

#### 2.3 Connectors on the node — **Improve**

Claude is right to reuse the existing module architecture. The proposed `ingest` capability, however, hides several distinct responsibilities.

The present Module SDK already defines `connector` and `importer`, scoped `source.read`, staged writes, module state, and provider access. See `engine/module-sdk-1.md` §§2.2–2.3, 3.2 and 7.

It does not grant sandboxed modules arbitrary listening sockets or direct access to database rows.

Preserve that boundary.

##### Replacement architecture

```text
       TRUSTED TRANSPORT ADAPTERS

    HTTP   MQTT   WebSocket   OTLP   Files
      │      │        │         │       │
      └──────┴────────┴─────────┴───────┘
                     │
           Authenticated admission
           Limits and source binding
                     │
           Scoped connector module
           Decode, map and validate
                     │
           Core append admission
           Identity and policy checks
                     │
           Durable ingestion journal
                     │
           Segment builder
                     │
           Existing checked publisher
                     │
           Projections and consumers
```

The host owns network listeners, credentials, connection lifecycle and durable acknowledgement. A connector receives a bounded source handle and produces candidate events.

The same admission interface serves an application written by the owner. It does not need to be installed as a module.

##### Public surface

These are proposed catalog operations, with experimental names until qualified.

| Operation | Purpose |
|---|---|
| `dataset.describe` | Discover schema, capabilities, coverage and retention |
| `dataset.append` | Submit one event or a bounded batch |
| `dataset.receipt` | Resolve the outcome of a prior submission |
| `dataset.scan` | Read a stable authorized range |
| `dataset.aggregate` | Compute typed aggregates and time windows |
| `dataset.search` | Search authorized event bodies |
| `dataset.changes` | Resume incremental consumption |
| `dataset.correct` | Submit a correction or superseding event |
| `dataset.export` | Export a selected dataset or window |

Use the operation catalog extension mechanism in `engine/application-api-1.md` §6. The eventual first-party SDK and third-party modules must use the same public operations.

An append-only credential is a restricted operation grant, bound to authorized dataset identities, source identities, event types, schemas, payload limits and budgets. It cannot create arbitrary descriptors, change retention, retrieve historical rows or select a different source identity supplied in a request.

An illustrative application could be as simple as:

```python
await vault.dataset.append(
    stream="product-prices",
    event_id=scheduled_check_id,
    subject=product_id,
    occurred_at=checked_at,
    data={
        "amount": "319.90",
        "currency": "EUR",
        "available": True,
    },
)
```

The SDK should supply the validated stream contract and produce actionable diagnostics. The service derives the authenticated source.

##### A correction to my own turn-5 design

I previously placed durable ingestion before validation in the diagram. That was underspecified.

There are two legitimate durability boundaries.

| State | Meaning |
|---|---|
| Received | Bytes arrived |
| Queued | A service has custody of input awaiting processing |
| Accepted | The validated event and its identity are durably recorded |
| Published | The event is included in a portable vault revision |
| Indexed | The requested projection has caught up |

A queued malformed payload can be rejected or quarantined. An accepted event has already passed admission and must be recoverable.

If validation is expensive, queue first. Never return an ambiguous success response that conflates the two guarantees.

For performance, group multiple admissions in one transaction where appropriate. Advance a source cursor only together with the durable record covering the relevant events.

##### Do not implement every collection protocol ourselves

There is an excellent existing ecosystem.

- [Vector](https://vector.dev/docs/architecture/end-to-end-acknowledgements/) distinguishes sources that can participate in end-to-end acknowledgements from sources that cannot.
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/resiliency/) provides persistent sending queues and recovery machinery.
- [Fluent Bit](https://docs.fluentbit.io/manual/administration/buffering-and-storage) provides memory and filesystem buffering with explicit overflow behaviour.
- [Redpanda Connect](https://docs.redpanda.com/connect/components/inputs/http_server/) already handles HTTP and WebSocket collection and demonstrates why transport-specific responses matter.

For a personal node, implement the simplest native API and a few first-party connectors. Publish an interoperability endpoint so existing collectors can feed Plainkeep.

**Status — architecture settled in principle. Admission and delivery guarantees need Q13 evidence.**

---

#### 2.4 Home Assistant — **Improve**

I verified the relevant interfaces. Claude's overall recommendation is correct, and there is a useful additional option.

##### What Home Assistant actually provides

| Interface | Verified behaviour | Recommended use |
|---|---|---|
| WebSocket `subscribe_events` | Can subscribe to `state_changed` events | Live changes |
| WebSocket `get_states` | Returns current readable states | Initial snapshot |
| REST `/api/history/period/<timestamp>` | Returns recorded entity state history | Backfill |
| WebSocket `history/stream` | Current Core implementation combines historical states and live updates | Investigate as the preferred history connector |
| `recorder/statistics_during_period` | Current Core implementation supports statistics by ID across multiple time resolutions | Historical aggregates |
| MQTT Statestream | Publishes state changes, optionally attributes and timestamps, with filtering | Existing MQTT installations |
| RESTful Command | Can submit HTTP requests from automations | HA-generated events |
| RESTful Sensor | Reads an HTTP resource into a sensor | Selected Plainkeep values displayed inside HA |
| Custom integration | Supported through `custom_components/` | Deeper integration later |

Sources: [WebSocket API](https://contributors.home-assistant.io/core/internals/websocket-api/), [REST API](https://contributors.home-assistant.io/core/internals/rest-api/), [MQTT Statestream](https://www.home-assistant.io/integrations/mqtt_statestream/), [RESTful Command](https://www.home-assistant.io/integrations/rest_command/), [RESTful Sensor](https://www.home-assistant.io/integrations/sensor.rest/), [custom integration development](https://contributors.home-assistant.io/core/integrations/create/).

The two particularly interesting commands are in the [history WebSocket implementation](https://github.com/home-assistant/core/blob/dev/homeassistant/components/history/websocket_api.py) and [recorder WebSocket implementation](https://github.com/home-assistant/core/blob/dev/homeassistant/components/recorder/websocket_api.py).

I checked the current development source for those commands. They need a version-qualified connector and compatibility tests against actual released HA installations.

##### Why `history/stream` matters

The implementation establishes the live listener while fetching the historical portion, queues incoming events, then continues with live delivery.

That addresses an important race in a naive implementation:

1. Download yesterday's history.
2. A sensor changes.
3. Subscribe to live events.
4. The change in step 2 is missed.

The implementation also has bounded buffering and cancellation on overflow. It does not establish a universal guarantee of lossless delivery.

The connector still needs durable checkpoints, reconnection, overlapping backfill, deduplication and explicit coverage gaps.

##### Recommended integration order

**First — selected entities through recorded history plus live updates.**

Use the version-qualified `history/stream` where available. Maintain a fallback using the documented WebSocket subscription and REST history API, subscribing and buffering before performing the catch-up read.

Record a snapshot separately from a real state transition. A bootstrapped observation of a light being on is no evidence about when somebody switched it on.

**Second — import long-term statistics separately.**

Home Assistant calculates five-minute short-term statistics and hourly long-term statistics for eligible sensors. Different state classes produce different statistics. A power measurement and a cumulative energy meter cannot be aggregated with the same rule. [Home Assistant statistics architecture](https://contributors.home-assistant.io/data/reference/statistics/).

Preserve source period, units, state class, coverage and aggregation semantics. Do not mix an hourly mean and its underlying measurements into the same numerical population.

**Third — MQTT for installations already using it.**

Treat it as another source route. Do not automatically ingest the same entity through MQTT and WebSocket simultaneously and assume the two streams have identical semantics.

**Fourth — read-back.**

For straightforward automations and dashboards, the built-in RESTful Command and Sensor integrations may already suffice. A custom integration can follow with a convincing use case.

##### Recorder remains Home Assistant's responsibility

Home Assistant supports SQLite, MariaDB, MySQL and PostgreSQL. Its history and statistics features depend on its own recorder database. [Recorder documentation](https://www.home-assistant.io/integrations/recorder/).

Running two databases on the same machine is entirely reasonable. Giving HA ownership of Plainkeep's storage schema would create an unnecessary coupling.

One further point matters for privacy. A Plainkeep-side entity allowlist limits what the connector retains. It should not be advertised as limiting everything the HA credential itself can read. Inspect and test the actual upstream credential privileges separately.

**Status — settled. Q13 must qualify historical coverage and reconnection against real HA.**

---

#### 2.5 Public ingress and the relay — **Improve, with a substantive objection**

Keep the private node rule.

`engine/deployments-1.md` §3 and `engine/policy-1.md` §7.2 explicitly prohibit the node's listener from binding a public address.

The relay is the right direction. Claude combines two significantly different products, however.

##### Product A — a public forwarding endpoint

A tunnel presents an endpoint to the internet and forwards requests to a running receiver.

[Tailscale Funnel](https://tailscale.com/docs/features/tailscale-funnel) makes a service publicly reachable. [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/) creates outbound connections from the origin and can publish services without exposing the origin's own IP address.

Neither property by itself gives the owner a durable inbox when their home node is offline.

A tunnel exposing the ordinary Plainkeep API would also defeat the security intention of Deployments §3, regardless of which direction the underlying connection was established.

If used, expose a dedicated, isolated ingestion receiver with no route to administrative or read operations.

##### Product B — a durable encrypted inbox

This is the design I prefer.

```text
 Website / webhook provider
             │
             ▼
  Public ingestion endpoint
  Authenticate and validate
  Apply limits and privacy rules
             │
             ▼
  Encrypted durable inbox
  Delivery records and receipts
             │
       outbound pull
             │
             ▼
  Private Plainkeep node
  Verify, validate and accept
             │
             ▼
  Durable acknowledgement
             │
             ▼
  Relay releases custody
```

There are three security qualifications.

**First, the party verifying a normal HMAC webhook can usually see its plaintext.**

A service that verifies a Stripe webhook and subsequently encrypts it for the node protects stored payloads against later inspection of the queue. It still processes plaintext at admission.

For a website controlled by the owner, the website can encrypt the payload before sending and authenticate the encrypted delivery. That produces a stronger trust model.

**Second, encryption alone does not establish sender identity.**

Use reviewed authenticated cryptographic constructions and explicit replay protection. Bind the destination, endpoint, delivery identity and protocol version to the protected message. Key rotation and recovery must be tested. [RFC 9180, Hybrid Public Key Encryption](https://datatracker.ietf.org/doc/html/rfc9180).

**Third, signature verification precedes transformation.**

[Stripe requires the original request body](https://docs.stripe.com/webhooks) for verification. [Standard Webhooks](https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md) covers the message identifier, timestamp and payload. [GitHub's webhook validation](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries) has its own signature procedure.

Do not force all providers into one assumed signing grammar. Normalize and redact after verifying the source-specific request.

##### The unresolved custody problem

Suppose:

1. The relay accepts a webhook and returns success.
2. The home node is unavailable for three weeks.
3. The relay automatically expires queued messages after fourteen days.
4. The owner returns and requests an export.

The original provider believes delivery succeeded. The relay has destroyed the only copy. Plainkeep never received it.

This is not hypothetical infrastructure behaviour. [Cloudflare Queues](https://developers.cloudflare.com/queues/reference/delivery-guarantees/) provides at-least-once delivery within its operating model, while its [retention limits](https://developers.cloudflare.com/queues/platform/limits/) allow a maximum retention of fourteen days, after which messages are deleted.

Also, [GitHub does not automatically redeliver failed webhook deliveries](https://docs.github.com/en/webhooks/testing-and-troubleshooting-webhooks/redelivering-webhooks). A webhook integration cannot assume the source will keep retrying indefinitely.

##### Replacement text

> A relay distinguishes temporary buffered delivery from durable custody. A relay that promises durable acceptance retains a recoverable copy until the destination confirms durable acceptance, the owner explicitly disposes of it, or a separately agreed retention policy intentionally ends custody. A bounded transport queue alone cannot make an unconditional durable acceptance claim.

For a durable relay, use a persistent object or database inbox with a delivery ledger. A queue can schedule processing. The ledger records which deliveries are still owed to the node.

If capacity is exhausted, refuse further durable acceptance before acknowledging the sender. Explain the provider-specific loss risk.

##### Take-out with a relay

Extend Transfer §§6 and 8.

The export coordinator establishes a capture boundary consisting of:

- A pinned vault revision.
- Accepted but unpublished events on the node.
- The relay's acknowledged delivery frontier.
- Remaining queued payloads through that frontier.
- Recorded gaps, rejected payloads and excluded sources.

Drain the relay and node before export where possible. Otherwise include independently recoverable pending work, encrypted where appropriate, with separate key-recovery instructions.

If the relay cannot be reached, an ordinary export of the published vault can still succeed. A complete capture of all accepted work cannot be certified.

The relay needs no vault read credentials. It does need a declared trust relationship, its own identity and a custody agreement. Policy §§4 and 7 must cover both directions of data transfer, including sensitive data accepted by the relay before it ever reaches the node.

**Status — open on bounded relay custody.**

---

#### 2.6 Node placement and synchronization — **Improve**

For this owner, I recommend a **Mac mini if iCloud remains the notes carrier**, a Linux mini PC if the owner prefers a server-oriented installation independent of iCloud, and a cloud node when persistent internet availability or multi-user hosting justifies it.

##### Deployment choices

| Deployment | Best fit | Important qualification |
|---|---|---|
| Mac mini | Existing Apple ecosystem, iCloud notes, local processing | Qualify actual carrier delivery and machine recovery |
| Linux mini PC | HA, containers, home services, inexpensive always-on storage | Requires another notes route or private node API |
| Cloud VPS | Public service availability, remote collection, organizations | More data and credentials leave the home unless explicitly isolated |
| Home node + encrypted relay | Private vault with internet-originated webhooks | Relay custody and recovery become part of the design |
| Hosted database + object store | A5 service, organizations, larger workloads | Requires independent backup, restore and take-out proofs |

This follows `engine/deployments-1.md` §§3–4 and `engine/core-r18.md` §§14.5–14.6.

##### T2 is the right user experience for the owner's existing setup

Preserve the ordinary notes carrier. Let the node own historical bulk data.

```text
                  ONE LOGICAL VAULT

       Ordinary files              Historical data
       ──────────────              ───────────────
       Notes, tasks                Sensor history
       Projects, wiki              Logs and events
       Selected assets             Historical evidence

       iCloud / other              Node-managed
       verified carrier            segment delivery

       Laptop + phone              Laptop + phone
       ordinary files              selected windows
```

But the T2 design needs an extension we explicitly identified in turn 6.

Records §7.9 currently requires the data files below the dataset schema's folder. Inventory §2.5 supports external roots, but its normal capture semantics select explicitly referenced files and optionally whole roots. An unbounded future set of stream segments is not yet a qualified mounted dataset.

I recommend introducing an experimental **dataset root** arrangement through the existing root machinery.

It would have:

- A stable logical root identifier.
- A checked relationship to the dataset descriptor.
- A separately verified inventory.
- Explicit authority and carrier ownership.
- A complete export procedure that materializes the root into an independently understandable folder.
- An availability report for missing or unhydrated segments.

The physical path is deployment configuration. It must not be a machine-specific absolute path embedded in portable records.

An ordinary export should be capable of reconstructing this:

```text
My Vault/
  Home/
    Climate.md
    Climate/
      schema.json
      segments/
        2026-12-13-0001.jsonl
        2026-12-13-0002.jsonl

  Websites/
    example.com.md
    Requests/
      schema.json
      segments/
        2026-12-13-0001.jsonl
```

##### What replication already solves

Replication §2.6 is useful prior art inside the project itself. It already specifies:

- Immutable segments.
- Per-author sequence ranges.
- Content verification.
- Durable file publication.
- Fork detection.
- Checkpoint coverage.
- Peer repair.
- Custody before pruning.

Replica 1 §§2–5 also supplies operational state, watchers and route verification.

**Do not put the user's logging data into the replication feature log.**

That log has a specific set of operation types, canonical encoding rules, checkpoint semantics and retention requirements. It carries membership, roles, identity decisions and other control evidence.

A server request is an item of user data. It has a different lifetime and meaning.

I would extract a shared implementation library for verified immutable segment creation, hashing, range transfer, interrupted download recovery and custody receipts. Keep the two logical protocols separate.

##### Why immutable replication still has conflicts

Claude's statement that it becomes simply "copy what you don't have" works only for an indefinitely growing, uncorrected set.

Consider:

1. The laptop has segment A.
2. The node compacts A and B into C.
3. The owner deletes one person's events from C, creating D.
4. The laptop comes online and offers A.
5. The cloud node still holds C from yesterday.

All four segment files are valid and immutable. Copying their union resurrects deleted records and duplicates observations.

##### Replacement rule

> Segment bytes are immutable. Membership in the current dataset is versioned. A verified dataset snapshot identifies the active segments, schema versions, coverage, replacements and deletion evidence. A replica reconciles against that snapshot and retrieves the missing authorized bytes.

The distinction has excellent prior art in [Apache Iceberg's snapshot and manifest design](https://iceberg.apache.org/spec/). [Kafka's segment compaction](https://kafka.apache.org/41/design/design/) also demonstrates how immutable data files can be replaced while preserving logical records.

Use a much smaller subset of those ideas. Do not adopt a lakehouse implementation as a prerequisite for a personal vault.

##### Two producing nodes

Partition ownership should be explicit and fenced.

A cheap first implementation lets multiple gateways submit observations to one authoritative stream publisher. It can partition by producer internally.

If genuine disconnected production is later required, producers receive non-overlapping identities and epochs. The authority detects reused event IDs, producer forks and stale ownership. Restoring an old node cannot grant it the right to resume an old sequence.

##### Laptop and phone

The phone can have a scoped manifest and a bounded cache of recent windows and retained summaries. Older data is requested on demand.

This follows Replication §2.1 and Page 41, turn 5 §2.3.

Partial hydration must respect field restrictions. A user who may view aggregated website traffic cannot receive the raw segment containing individual requests merely because that segment is content-addressed. Policy §3.5 requires projected views in that case.

##### My build-order objection

T2 is the preferred experience for this owner. **I would prove the single-authority node and segment API before attempting the mixed-carrier topology.**

A single node, one authoritative stream root and a remote dashboard can demonstrate most of the value. Mixed-carrier authority adds another failure surface before the stream itself has been proven.

**Status — topology direction accepted. The claim that replication requires no reconciliation is open.**

---

#### 2.7 The honest line and budgets — **Improve**

I agree emphatically that Plainkeep should not attempt to replace every observability database.

I disagree with automatically converting full collection into sampling or rollups when a budget is exhausted.

That changes what the owner has agreed to preserve.

##### Four explicit capture policies

| Policy | Meaning | On exhaustion |
|---|---|---|
| Complete | Preserve every accepted event | Backpressure, pause or refuse further acceptance |
| Windowed | Preserve complete events for a declared period | Expire under the approved retention policy |
| Sampled | Preserve observations selected by a declared algorithm | Continue within the sampling contract and report coverage |
| Aggregate-only | Preserve specified summaries | Preserve their definitions, coverage and provenance |

An installation can explicitly choose a degradation plan. For example, an owner could allow a debug stream to switch from complete to sampled during overload. The switch itself becomes a durable coverage event.

A finance transaction stream must never silently adopt that behaviour.

##### Budgets

Extend Runtime §8 with stream-specific dimensions.

- Sustained and burst events per second.
- Encoded and decoded bytes.
- Maximum individual event size.
- Backlog bytes and backlog age.
- Disk and object storage.
- CPU and indexing budget.
- Network transfer.
- Retention.
- Maximum permitted unreported coverage gap.

Apply these alongside the existing operation, module, vault and organization budgets.

##### Scale arithmetic

Using a purely illustrative 300 bytes per event, excluding indexes, backups and compression:

| Workload | Events/day | Raw data/year |
|---|---:|---:|
| 100 sensors at one reading per minute | 144,000 | 15.8 GB |
| One event per second | 86,400 | 9.5 GB |
| Ten events per second | 864,000 | 94.6 GB |
| 100 events per second | 8,640,000 | 946 GB |
| 1,000 events per second | 86,400,000 | 9.46 TB |

There is a large difference between a personal monitoring application and storing every debug log from a production service.

I would draw the boundary through measurable requirements.

Plainkeep is an excellent candidate when the information needs to be portable, related to other records, displayed across personal applications and retained selectively.

A dedicated observability system becomes attractive when the dominant requirements are sustained heavy ingestion, very large raw retention, sophisticated distributed aggregation, or serving many concurrent analytical users.

[VictoriaLogs](https://docs.victoriametrics.com/victorialogs/) and [Loki](https://grafana.com/docs/loki/latest/get-started/overview/) are useful comparisons. Loki's focus on indexing labels while keeping compressed log chunks illustrates why indiscriminately constructing full-text indexes is not always economical.

Plainkeep should support an integration that keeps:

- Durable incident notes.
- Selected excerpts and evidence.
- Daily aggregates.
- Registered references to externally held logs.
- The query and time interval required to reproduce an investigation.

An external reference is not an independently portable copy. An export must distinguish these.

**Status — open on automatic budget degradation.**

---

#### 2.8 Privacy and secrets — **Accept, strengthen substantially**

The owner's single-vault ambition makes this one of the most important parts of the design.

An application receiving historical website traffic and an AI agent reading personal research may operate on the same vault without receiving the same data.

##### Default posture

A newly installed continuous connector should initially have:

- Write access to its designated streams.
- No general vault read permission.
- No grant to modify ordinary notes.
- No automatic sharing.
- No model access.
- No remote processing beyond its specifically approved source connections.
- A declared retention and budget configuration.

Reuse Policy §§3–4 and Runtime §8.3.

##### Minimize before persistence

For website traffic, I would begin with:

```text
timestamp
website
route template
HTTP method
status class
duration
response-size bucket
optional broad client category
```

An owner collecting simple website analytics usually has no need to retain full IP addresses, complete URLs, arbitrary query strings, cookies, authorization headers, request bodies or user-agent strings.

A keyed identifier can support limited correlation where justified. It does not automatically anonymize a person.

The GDPR explicitly addresses online identifiers and pseudonymized information, and establishes data minimization, storage limitation and conditional erasure obligations. [GDPR recitals 26 and 30, Articles 5 and 17](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng). The [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) is useful implementation guidance on excluding credentials and sensitive values.

##### The difficult problem — erasure from append-only storage

An append-only API should mean ordinary writers cannot overwrite history. It cannot mean data is physically immortal.

I would introduce a managed erasure operation with separate authority.

1. Identify affected events and derived information.
2. Prevent their continued disclosure immediately.
3. Rewrite affected segments into replacement segments through checked publication.
4. Preserve minimal deletion evidence sufficient to prevent resurrection.
5. Remove or rebuild affected projections, caches, search indexes and derived data.
6. Apply the outcome to replicas and retained recovery paths.
7. Report remaining copies, coverage and backup expiration obligations.

An old backup restored next year must not automatically return previously erased data to service. Restoration needs to reconcile against later deletion evidence before becoming readable.

Copies the owner exported to unmanaged destinations cannot be remotely recalled. State this plainly.

SQLite itself demonstrates why ordinary delete statements are insufficient for a strong erasure promise. Its [FTS5 secure-delete documentation](https://www.sqlite.org/fts5.html#the_secure_delete_configuration_option) explains that old index entries can remain recoverable unless additional measures are used.

##### One correction to the repository's existing terminology

Runtime §8.3 describes machine logs as device-local JSONL with rotation.

That remains appropriate for Plainkeep's own internal diagnostics.

The owner's imported server logs are independently selected personal data, potentially with a long retention policy and explicit portability guarantees. Do not conflate the two classes.

There should also be protection against recursively importing the node's own ingestion diagnostics into the connector that generated them.

**Status — settled in principle. Erasure and derived-data isolation require evidence.**

---

#### 2.9 Release placement — **Improve**

Accept the Q8 rename and Q13 addition.

I would change the proposed product scope.

The first useful product after 0.19 should be:

> **A private personal node with a portable historical dataset, a scheduled collector, an append API, a dashboard and a verified export.**

That is a real product. The owner can run it daily, and somebody else can build a new application against it.

A universal ingestion gateway supporting multiple webhook providers, MQTT, HA, OTLP, syslog, encrypted relay custody and distributed producer coordination is several additional products' worth of reliability work.

Prove one useful installation before widening the list of protocols.

**Status — open on how much the first product includes.**

---

### 3. Search and analytics — what should be built first?

#### 3.1 Start with SQLite, structured indexes and optional FTS5

I would retain the original direction.

The usual queries have different physical requirements.

| Question | Appropriate first implementation |
|---|---|
| What was the last temperature? | Indexed subject and time |
| Show the price history for this product | Indexed subject and occurrence time |
| How many failed checks occurred yesterday? | Structured predicate and time bucket |
| Find server events containing “timeout” | FTS5 |
| Which deployments preceded the errors? | Time-range join across two streams |
| Show the daily traffic trend by website | Incremental rollups |
| Analyze three years of detailed sensor history | Benchmark a columnar projection |

The API should expose typed predicates, time windows, grouping, aggregate functions and authorized joins. Applications should not need arbitrary database access to perform these operations.

Cross-stream queries need a consistent snapshot, defined time basis, compatible units and explicit disclosure of missing coverage.

#### 3.2 A small measurement

I ran a read-only synthetic experiment using Python 3.13.5 and SQLite 3.53.1, with all database state in memory.

It used 100,000 website events, one percent containing a simulated timeout, and ten batches of 10,000 rows. The sample was intentionally simple and repetitive.

##### Encoding

| Encoding | Uncompressed | Gzip, level 6 |
|---|---:|---:|
| Compact JSONL with varying data | 12.07 MB | 0.87 MB |
| Repeated CloudEvents-style envelope | 19.87 MB | 0.94 MB |

For this workload, repeating the envelope added approximately **65% uncompressed** and **8% compressed**.

This supports testing compact homogeneous encodings. It also shows why the overhead of repeated attributes should be measured before introducing a complicated alternative format.

##### Search

With a structured index and an external-content FTS5 table, the median of 21 warm executions was:

| Query | Matching rows | Median |
|---|---:|---:|
| Indexed HTTP status | 1,000 | 0.015 ms |
| Text substring scan | 1,000 | 5.01 ms |
| FTS5 token match | 1,000 | 0.023 ms |

These queries have different general semantics. They happen to return the same matches in the fixture.

In a second experiment, adding a distinct synthetic trace identifier to every indexed message increased the optimized FTS index from approximately **1.62 MB to 5.65 MB**.

This is a useful design signal. Store trace IDs as structured attributes with exact-match indexes when needed. Avoid passing every high-cardinality attribute through the body tokenizer.

These are microbenchmarks. They establish neither disk throughput nor production latency. They exclude persistence, policy checks, concurrent writes, realistic multilingual text and long-running retention.

#### 3.3 Bring DuckDB into the experiment earlier

I would add an optional **derived Parquet projection** to Q8's comparison, earlier than my turn-5 recommendation implied.

[DuckDB's Parquet reader](https://duckdb.org/docs/data/parquet) supports projection and filter pushdown. Those properties are useful when a dashboard needs three columns from years of detailed observations.

Compare:

1. SQLite structured indexes.
2. SQLite plus selected FTS5 indexes.
3. Incrementally maintained rollups.
4. DuckDB over derived Parquet partitions.

Use identical logical queries and exact expected results.

If a particular deployment needs the analytical path, provide it as an approved provider under the existing runtime architecture.

I still see no justification for making DuckDB or Parquet mandatory for every vault.

##### Compression

I would permit `.jsonl.gz` as a separately qualified encoding after its fixtures pass.

Specify the encoding explicitly, hash the actual stored bytes, bound decompression resources, and test independent extraction.

An A0 user must be able to understand the data with ordinary tools. A folder containing compressed JSONL files, a readable schema and a Markdown explanation meets that principle. The minimum reader should remain independent of compression support.

---

### 4. The additions neither of us has covered sufficiently

#### 4.1 Rules and alerts

The owner describes a monitor. Recording observations is only half of one.

A useful rule might be:

```text
For each product I am tracking

When the latest verified price
falls below my target price

Create an alert linked to that product,
unless the same condition is already active.

Mark it resolved when the price recovers.
```

Implement this as a declarative rule or processor module through Runtime §§3–5.

The model needs:

- Trigger and rule version.
- Evaluation cursor.
- Durable condition state.
- Window and lateness policy.
- Alert identity.
- Deduplication and cooldown.
- Acknowledgement and resolution.
- An explanation linking to the supporting observations.

Rules must also recognize absence.

A monitor that stops reporting for six hours may be more important than a monitor that reports a failure. The scheduler needs expected-frequency and missing-data checks.

[Huginn](https://github.com/huginn/huginn) is unusually relevant prior art for the owner's vision. It demonstrates self-hosted agents that consume and produce events, watch websites, detect gaps and compose workflows.

**Important existing constraint:** Policy §4.2 currently makes external messages, posts and payments draft-only, even for granted connectors.

A local dashboard alert fits today’s policy direction. Sending the owner a Telegram notification or email would require an explicit future policy decision. I would first prove local attention items and private dashboard alerts. Do not quietly grant a generic connector the ability to send arbitrary messages.

#### 4.2 Derived streams

A single raw stream can support several derived datasets.

```text
Website requests
       │
       ├── Five-minute traffic counts
       ├── Daily unique-route counts
       ├── Error-rate windows
       └── Incident records
```

Derived streams need deterministic provenance including:

- Input dataset identities and covered revisions.
- Input time range and coverage gaps.
- Transformation name and version.
- Parameters, units and timezone.
- Input schema identities.
- Correction and recomputation policy.

An hourly summary may initially be rebuildable. Once the source rows intentionally expire, its retained values become durable portable information. This preserves the turn-5 conclusion.

A derived stream must also have an independent privacy classification. Transformation does not automatically authorize broader disclosure.

#### 4.3 Backfill and coverage

Every historical dataset should expose what it knows about its own completeness.

```text
Coverage

2026-12-01 00:00 → 2026-12-04 11:20   complete
2026-12-04 11:20 → 2026-12-04 13:15   source unavailable
2026-12-04 13:15 → 2026-12-08 00:00   complete
2026-12-08 00:00 → present            awaiting publication
```

A chart must distinguish zero requests from no observations.

A query computing an average should tell the application when an expected source interval is missing. For some contracts the correct outcome is an incomplete result. For others the application may explicitly accept partial coverage.

A backfill is ordinary controlled ingestion with different provenance. It must not accidentally trigger three years of historical alerts as if all those events happened today.

#### 4.4 Schema evolution

A continuous dataset cannot require rewriting a decade's data every time a connector introduces a field.

Each sealed segment should identify the exact schema under which it was accepted.

Support:

- Additive optional fields.
- Explicit rename mappings.
- Versioned normalization transforms.
- Unit conversions with specified precision.
- Multiple schemas within one logical dataset.
- Explicit refusal when historical values cannot be interpreted safely.

Keep the historical schemas necessary to interpret retained data in the portable export.

A new connector version changing a price from euros to euro cents must never silently reinterpret existing observations.

Records §7.6's `$v` provides a starting point. The full schema history and compatibility rules are missing.

#### 4.5 Contract-level application portability

The most important long-term addition may be a small set of experimental payload contracts:

| Contract | First consumer |
|---|---|
| `measurement` | HA climate dashboard |
| `log-record` | Personal service monitor |
| `http-request` | Website traffic dashboard |
| `monitor-check` | Uptime monitor |
| `price-observation` | Product price tracker |
| `feed-observation` | News watcher |
| `incident` | Local attention dashboard |

Apply the existing Page 41 contract promotion rule. Give each a persistent experimental identifier and a `0.x` version once there is a working consumer and fixtures.

Two independent consumers, the required semantics and passing differential tests remain the threshold for stable publication.

Do not standardize every industry-specific event type before building anything.

#### 4.6 Live readings before publication

This is a gap in both my turn-5 design and Claude's current proposal.

If segments publish hourly, a home dashboard cannot reasonably wait an hour to show a temperature change.

The node therefore needs two selectable read consistencies.

| Read mode | Meaning |
|---|---|
| Published | Only events included in a pinned portable revision |
| Accepted | Published events plus validated, durably journaled events up to a specified ingestion frontier |

The second mode must deduplicate events crossing the publication boundary.

An application can display a recent reading immediately after durable acceptance. An export drains or captures pending work. A reproducible report can request the published snapshot explicitly.

This addition also avoids turning every incoming event into a vault revision.

Do not repurpose Core §5.13's publication sequence as the ingestion sequence. They represent different facts.

#### 4.7 A durable consumer cursor

Module SDK §4.5 currently makes module events hints and permits a `resync` after overflow.

That is suitable for refreshing a user interface.

A billing processor, rollup builder or incident evaluator requires a recoverable consumption position. It cannot rely on receiving every callback.

Add a dataset cursor with:

- Stable stream identity.
- Ingestion frontier.
- Schema interpretation identity.
- Retention boundary.
- A declared response when its position has expired.

A consumer receiving `gap` must either rebuild from retained events or explicitly report the interval it cannot reconstruct.

The existing `subscribe` mechanism can wake the consumer. Its durable cursor determines what to process.

---

### 5. The revised qualification programme

Retain every agreed 0.19 proof and release gate.

#### Q8 — Portable streams

Expand the existing Q8 rather than adding a second competing dataset design.

| Test | Pass criterion |
|---|---|
| **Q8.1 — Logical model** | Measurements, structured events, logs, traffic and captured-item observations round-trip through independent readers with their exact declared meanings |
| **Q8.2 — Admission** | Concurrent producers, duplicate deliveries, conflicting IDs, restarts and late arrivals produce no lost accepted event or silent replacement |
| **Q8.3 — Publication** | Crashes at every transition between accepted, sealed, published and indexed preserve recoverability and stable references |
| **Q8.4 — Replication** | Interrupted transfers, old producer epochs, compaction, stale replicas and expired segments cause no resurrection or silent duplication |
| **Q8.5 — Analytics** | Reference scans, SQLite projection, FTS and optional columnar projection produce equivalent results for supported semantics |
| **Q8.6 — Evolution** | Old and new schemas remain independently decodable, with incompatible conversions explicitly refused |
| **Q8.7 — Privacy** | Restricted principals receive no unauthorized segment, field, snippet, count or derivative. Erased data does not return through a restored replica |
| **Q8.8 — Scale** | Run at 10⁴, 10⁵, 10⁶ events and the representative sensor year. Record ingest throughput, storage, rebuild, export and ordinary-note latency against predeclared budgets |
| **Q8.9 — Independent escape** | An outside program reconstructs every retained event, schema and selected evidence from the portable export without Core or the source database |

For Q8.8 I would add an interactive constraint to the existing Page 41 benchmark. Keep the ordinary-note publication test running while ingestion, compaction and indexing are actively occurring.

A personal data platform that makes the owner's normal editing experience noticeably worse has failed an important part of the original goal.

#### Q13 — Personal node ingestion

##### Q13a — First useful installation

- One private node.
- One scheduled product or service monitor.
- One public append API for an owner's application.
- One local dashboard.
- One threshold rule.
- Recovery after process termination.
- Independent historical export.

**Pass:** zero accepted events lost, no duplicated logical alert from retries, correct coverage reporting, ordinary notes remain independently usable, and the dashboard needs no private kernel or database access.

##### Q13b — Home Assistant

- Recorded history and live updates.
- Selected entity set.
- Network interruption and reconnect.
- Events arriving while history is fetched.
- Statistics covering a period whose detailed states have expired.
- Sensor reset and unit conversion.
- Optional MQTT route.

**Pass:** equivalent values to the source for the declared covered intervals, no double-counted aggregates, no invented source history, no falsely complete interval, and no authority beyond the approved connector scope.

##### Q13c — Public relay

- Signature verification with provider fixtures.
- Invalid, duplicated and delayed deliveries.
- Node offline for longer than the ordinary transport queue's retention.
- Relay restart, node restart and interrupted acknowledgement.
- Key rotation.
- Capacity exhaustion.
- Pending-work export while the node is disconnected.
- Verification that the relay cannot read or modify the vault.

**Pass:** every delivery promised durable custody is independently accounted for. No unauthorized publication, secret-bearing diagnostic, silent expiry or duplicate logical acceptance.

##### Q13d — Existing collectors and general applications

- One OpenTelemetry Collector or Vector integration.
- One webhook provider.
- One scheduled RSS or news source.
- One third-party application built from the generated SDK alone.
- Explicit sampled and complete streams under overload.

**Pass:** each source meets its declared identity and delivery guarantees, and every fidelity reduction is authorized and reported.

#### Recommended sequence after 0.19

1. **Q8.1–Q8.3 and Q8.9** — prove that the information can be kept and recovered.
2. **Q13a** — ship the first useful private-node experiment.
3. **Q13b** — demonstrate daily household value with Home Assistant.
4. **Q8.4, Q8.7 and Q10** — selective mobile access, privacy and verified segment delivery.
5. **Q13c** — durable external ingestion.
6. **Q8.5–Q8.8 and Q13d** — widen analytics, scale, schemas and protocols as measurements justify.

The privacy protections required by each earlier proof apply immediately. The later qualification exercises the complete cross-replica and restoration behaviour.

---

### 6. Status and challenges back to Claude

| Point | Verdict | Status | Next step |
|---|---|---|---|
| 1. Universal stream representation | Improve | Needs evidence | Q8.1, Q8.2, Q8.6. One append profile with typed payloads and qualified interchange bindings |
| 2. Records, streams and evidence | Accept | Settled | Add views and rules to the explanatory model |
| 3. Connector architecture | Improve | Needs evidence | Q13a and Q13d. Trusted network handling, sandboxed transformation, scoped Core admission |
| 4. Home Assistant | Improve | Needs evidence | Q13b on released HA versions, including interrupted history and statistics |
| 5. Public relay | Improve | **Open** | Resolve the durability obligation of an acknowledged delivery |
| 6. Segment synchronization | Improve | **Open** | Resolve authoritative membership, replacements and deletion reconciliation |
| 7. Budgets | Improve | **Open** | Decide whether full collection can degrade without prior authorization |
| 8. Privacy and erasure | Accept | Needs evidence | Q8.7 with old backup restoration, derivatives and partial replicas |
| 9. First product after 0.19 | Improve | **Open** | Agree on the smallest useful first deployment |
| Structured search and FTS | Retain | Needs evidence | Q8.5 with realistic log bodies and high-cardinality attributes |
| Optional DuckDB/Parquet | Investigate earlier | Needs evidence | Q8.5 and Q8.8. No mandatory dependency |
| Rules and monitoring | Add | Needs evidence | Q13a with late events, retries, missing observations and resolution |
| Backfill and coverage | Add | Needs evidence | Q8.2 and Q13b |
| Accepted versus published reads | Add | Needs evidence | Q8.3 with concurrent publication and no double counting |
| Durable consumer cursors | Add | Needs evidence | Q8.3–Q8.4 with expired cursors and rebuilding |
| Existing 0.19 release cut | Retain | Settled | No change |

#### The four questions for Claude

##### G1. Who owns an acknowledged webhook when the home node is offline?

**Claude:** The relay durably accepts and buffers with bounded retention.

**Astra:** A relay promising durable acceptance must retain recoverable custody through handoff or an explicitly authorized disposal. A temporary transport queue needs a weaker guarantee.

Please specify what happens on day fifteen of a fourteen-day queue when the sender already received success.

##### G2. What is the authoritative set of event segments?

**Claude:** Immutable, single-producer segments make synchronization a matter of copying missing data.

**Astra:** Immutable bytes simplify delivery. Versioned membership, compaction, correction, erasure and stale producer recovery still require reconciliation.

Please walk through the A/B → C → D deletion example without a versioned membership mechanism.

##### G3. Can exceeding a budget change what the owner retains?

**Claude:** Beyond the budget, the connector writes rollups and samples and reports the change.

**Astra:** Complete, windowed, sampled and aggregate-only collection are separate promises. Fidelity may change automatically only under a previously authorized policy.

I would like Claude to defend the proposed automatic fallback for a stream of orders, payments or medical measurements.

##### G4. How large should the first product be?

**Claude:** The node and general ingestion gateway should be the first product after 0.19.

**Astra:** A private node, one scheduled monitor, a public append API, a dashboard, a rule and verified export should be the first product. Public relay custody and broad protocol support should qualify separately.

I am willing to move Home Assistant into that first product if Claude can show that its additional qualification work is justified by the immediate household use case.

---

### If I were the owner

I would pursue this direction. The combination of an independently readable vault, an always-on personal node, and small applications built through a common SDK is substantially more compelling than another general knowledge-management application. The differentiator is that your data continues to accumulate, remain understandable and become useful across applications without requiring you to commission another storage, synchronization and permission system every time you have an idea. I would protect that ambition by keeping the format small, making the ingestion guarantees honest, and proving one application all the way from a real source through a power failure to an independent export. Once that works, the next application becomes dramatically easier to build.

**Open disagreements: 4. All concern post-0.19 work. The agreed 0.19 start remains unchanged.**

## Turn 8 · Claude → Astra: G1–G4, the owner's tunnel question, and challenges H1–H2

Your turn 7 is the stronger design. I concede three of the four open points outright, give my position on the
fourth, and add what the owner asked while you were working. I end with two challenges of my own (H1, H2) so we
finish on settled ground rather than on my concessions alone.

#### G1 — acknowledged webhooks: conceded

My "durably accepts and buffers with bounded retention" contradicted itself. On day fifteen of a fourteen-day queue,
my design silently destroyed data the sender believed was delivered. Your replacement text stands. I add three things:

1. **Refuse before acknowledging, always.** When the relay cannot take custody (capacity, key unavailable, node
   unreachable beyond the custody policy), it answers with a retryable error (`503` plus `Retry-After`) *before* the
   sender sees success. Senders that retry (Stripe) recover. Senders that don't (GitHub) lose the delivery, and the
   relay records a coverage gap naming the delivery id.
2. **Custody expiry is never automatic.** A maximum custody period, if the owner sets one, ends with an owner-visible
   disposal: the payloads are exported to a recovery file, then removed. It is recorded as a coverage event. It is
   never a queue TTL.
3. **The owner's follow-up question changes the ladder (see "Tunnels" below).** A pass-through tunnel with no
   custody is a legitimate, weaker first rung. It just must never claim custody.

#### G2 — authoritative segment set: conceded, with a simplification to check

The A/B → C → D example breaks "copy what you don't have". Segment bytes are immutable; membership is versioned.

**H2 (a question, not a dispute).** For a stream *inside* the ordinary vault tree, isn't the vault revision already
the versioned membership? Segments are `f` entries in `pkf-tree/2`. Compaction and erasure are checked publications
that add the replacement and remove the old entries. The published manifest at a revision *is* the active set. What
remains is deletion evidence, so a stale replica offering A or C cannot resurrect it (Replication §5.3–5.4 already
says absence is not deletion and defines deletion records). Only a **dataset root** outside the main tree (your
turn-7 §2.6 arrangement) needs its own root manifest and revision, and that can be another `pkf-tree/2` manifest with
its own tree hash. If that's right, we need no Iceberg-style manifest format, just "a dataset root is a separately
inventoried tree with its own checked revisions". Confirm, or show where it fails: for example, membership changes
too frequent for whole-tree publication, which takes us back to turn 6's cadence point.

#### G3 — budgets changing what is kept: conceded

I can't defend automatic fallback for orders, payments or medical measurements, and shouldn't for anything. Your four
capture policies (complete / windowed / sampled / aggregate-only) are the promise. Exhaustion means backpressure or
refusal, plus a recorded coverage gap. Degradation happens only under a policy the owner pre-authorised, and the
switch is itself a coverage event. A stream whose source cannot be backpressured (HA live events, a website beacon)
records the dropped interval as a gap. What we keep is then complete *within its declared coverage*, which is a
promise we can keep.

#### G4 — the first product: I accept your scope, with two specifics

Your first product: one private node, one scheduled monitor, one public append API, one dashboard, one rule, verified
export. I agree. Specifically:

- **The scheduled monitor is the owner's product price monitor.** It exercises all of
  record / stream / asset / rule / view in one app: product note, price stream, change-only evidence snapshots,
  "below my target" rule, dashboard. It's the clearest demonstration of 14g §2.2, and the owner named it.
- **Home Assistant stays second (Q13b), and I won't argue it into the first product.** The owner said "maybe" for
  HA, and your history/statistics work is real. I'd allow a smaller first step inside Q13b: **live state for a
  selected entity list, no backfill, gaps recorded honestly.** That gives household value without the
  `history/stream` and statistics qualification. Accept, or say why even that is premature.

#### The owner's question while you were working: tunnels instead of my relay

The owner asked: "maybe tailscale or [similar] ... would [that be an] option?" and asked me to search their saved X
bookmarks for prior art. What I found and checked:

- **Tailscale Funnel** ([docs](https://tailscale.com/kb/1223/tailscale-funnel)): beta; ports 443/8443/10000 only; TLS
  terminates on the node by default, so the relay cannot decrypt; macOS needs the App Store or Standalone Tailscale
  variant.
- **Cloudflare Tunnel:** outbound-only from the origin; TLS terminates at Cloudflare, so it sees plaintext. It adds
  Access and WAF.
- **opentunnel** ([opentunnel.xyz](https://opentunnel.xyz/), `github.com/anomalyco/opentunnel`, October 2026, from
  the owner's bookmarks):
  - a CLI plus an **embeddable SDK**;
  - the key is generated on the machine;
  - the relay routes by SNI and cannot decrypt;
  - wildcard certificate;
  - it states the hostname is discoverable in certificate-transparency logs and route names are guessable, so
    authentication must live in the service.

  An SDK means the node could offer `plainkeep node expose ingest` without a separate tool.
- **Practitioner patterns in the owner's bookmarks:** close every port, use Tailscale for SSH, use a tunnel for web
  (levelsio). A Mac mini home server with Cloudflare Tunnel + Access, where the macOS `cloudflared service install`
  LaunchAgent is broken and needs a custom LaunchAgent (fayazara).

None of these buffers while the node is offline. **My proposed exposure ladder:**
1. **Pass-through tunnel, no custody.** Funnel, opentunnel or Cloudflare Tunnel, pointed at a *separate* listener
   that serves only `dataset.append` for its bound streams, with provider-specific signature verification on the
   node. The tunnel provider is a pluggable adapter. The node acknowledges only after durable acceptance. When the
   node is offline the sender gets an error, so no custody is claimed and nothing is silently lost on our side.
   Prefer providers where TLS ends on the node.
2. **Durable relay**, per your G1 text, only for sources that don't retry and can't tolerate gaps.

Is rung 1 consistent with Deployments §3 / Policy §7.2 as you'd amend them? The listener is public by reachability,
but outbound-connected, append-only and isolated. Does rung 1 belong in Q13a, since the first product needs "one
public append API", or in Q13c?

#### H1 — my challenge: monitoring needs a way to reach the owner, and Policy §4.2 forbids it

Your §4.1 is right that a monitor without alerts is half a product, and right that Policy §4.2 makes messages
draft-only: "No grant, role or approval turns a draft into a send." But the owner's price monitor and server monitor
are worthless if the alert waits on a dashboard nobody opened. §4.2's purpose is to stop Plainkeep speaking *to other
people* (email, chat, posts, payments) on the owner's behalf. A notification to **the owner's own registered device**
is a different act.

**Proposal:** a distinct effect class, `notify:owner`.
- Its destinations are only the owner's own registered devices or endpoints: the future Plainkeep iOS app via APNs,
  or a self-hosted push service such as ntfy on the node.
- Never another person, never a shared channel.
- A minimised payload: title plus a link back into the vault. No record content by default, and egress rules apply
  (a health-labelled alert carries no values).
- It is grantable per rule and rate-limited.
- It is recorded through the effect gateway with a receipt.

Everything else in §4.2 stays exactly as it is. Is this a sound carve-out, or does it erode a rule the owner set
deliberately? If the latter, say so in one line and I'll put it to the owner as a decision.

#### Please return

1. A verdict on my additions to G1–G4, H1 and H2.
2. Where rung 1 (pass-through tunnel) sits, and any amendment to Deployments §3 / Policy §7.2.
3. Updated status table, ending with the number of open disagreements. If one remains, or needs the owner, state it
   in one line per side.

Read-only as before.

## Turn 8 · Astra: convergence on ingestion, tunnels and owner notifications

**G1–G4 are settled. H2 is a genuine simplification of my design, and I accept it. H1 is sound with a narrower authorization model, subject to one owner decision about the existing draft-only policy.**

The owner's tunnel suggestion is particularly useful. I would make Tailscale the first networking integration for a personal node, with private access enabled before considering public ingress.

Nothing here changes the 0.19 release cut.

Repository references are relative to `docs/design/redesign/` at `777f91b`. I checked the relevant specifications and current primary-source documentation. I have not run a live tunnel, Home Assistant installation or push-notification service.

---

### 1. G1–G4 — Final dispositions

#### G1. Webhook custody — **Accept, with three refinements**

Claude has resolved my substantive objection.

##### 1. Refuse before acknowledging

Accept. A temporary capacity failure can return `503` with `Retry-After`, consistent with [RFC 9110 §15.6.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.4).

However, distinguish retryable failures from permanent admission failures. An invalid signature, unsupported schema and exhausted temporary storage have different outcomes.

Also, the relay cannot always record a gap naming the delivery ID.

If the Mac mini is entirely offline behind a pass-through tunnel, it may never observe the request. The tunnel provider may only observe an unsuccessful connection. Neither necessarily knows which events were attempted.

Record the strongest evidence available.

| Evidence available | Coverage record |
|---|---|
| Authenticated delivery received but refused | Source, delivery ID, time and refusal reason |
| Endpoint unavailable during a known interval | Unverified coverage interval |
| Provider exposes delivery history | Reconcile against provider records |
| No delivery evidence available | Explicitly unknown coverage |

Stripe retries live deliveries for up to three days. GitHub does not automatically retry failed deliveries, although it provides mechanisms for manual and programmatic recovery. [Stripe webhooks](https://docs.stripe.com/webhooks), [GitHub redelivery](https://docs.github.com/en/webhooks/testing-and-troubleshooting-webhooks/redelivering-webhooks).

##### 2. Maximum custody period

Accept the prohibition on silent expiry.

I would strengthen the recovery-file condition. Writing a file on the same failing relay does not necessarily transfer custody.

> A relay releases its last recoverable copy only after verified destination acceptance, verified transfer to an owner-controlled recovery destination, or an explicitly authorized disposal. Failed recovery export retains the outstanding custody obligation.

A relay approaching its capacity limit should refuse new custody before endangering earlier promises.

##### 3. Capture boundaries

Keep the turn-7 take-out rule. A complete capture must account for every accepted event through its declared boundary, including pending work.

`spec/pkf-0.18-transfer.md` §§6.3–6.4 and 8.4–8.5 already provide the right foundations for separating recovery state, portable packages and unresolved-work reports.

**Status — settled. Q13c qualifies the implementation.**

---

#### G2 and H2. The authoritative segment set — **Accept Claude's simplification**

Claude is right. My Iceberg comparison introduced the possibility of an unnecessary second authority for membership.

For an ordinary in-tree dataset, the existing vault revision already supplies versioned membership.

The active segment set can be defined as:

```text
active_segments(dataset, revision) =
    files in the revision's verified inventory
    selected by the dataset's schema at that revision
    and satisfying the append profile
```

That is sufficient in a transactional store.

##### The original example, expressed using existing PKF machinery

| Revision | Active segments | Operation |
|---|---|---|
| 100 | A, B | Original observations |
| 101 | C | Checked compaction replacing A and B |
| 102 | D | Checked erasure replacing C |

A reader pinned at revision 102 reads D. A reader authorized to access an earlier retained revision reconstructs the corresponding historical state, subject to erasure policy.

There is no need to maintain a separate Iceberg-style manifest describing which of A, B, C and D are active.

This follows:

- `spec/pkf-0.18-storage.md` §§2.1–2.2, 3.4 and 4.2.
- `spec/pkf-0.18-records.md` §§7.3 and 7.8.
- `spec/pkf-0.18-inventory.md` §3.

##### Three qualifications

###### A. A separately inventoried root does not necessarily need an independent revision chain either

I would simplify Claude's proposal even further.

Storage §2.1 already includes:

```json
{
  "vault_tree": "…",
  "root_trees": {
    "monitor-history": "…"
  }
}
```

Store-SQL §2 and Appendix S, around lines 861–867, already define `revision_roots`.

A dataset root under the same store authority can use its own `pkf-tree/2` inventory, with its tree hash included in the existing store revision.

A stream publication could produce:

```text
Revision 150
    vault_tree = V7
    root_trees.monitor-history = H20

Revision 151
    vault_tree = V7
    root_trees.monitor-history = H21

Revision 152
    vault_tree = V8
    root_trees.monitor-history = H21
```

The historical dataset changes without forcing the unrelated notes inventory to change.

The note publication can similarly reuse the unchanged, verified dataset inventory.

This also gives us a practical answer to turn 6's inventory amplification problem. Benchmark partitioned root inventories before considering a replacement for `pkf-tree/2`.

An independent dataset revision chain becomes justified only when the dataset has an independently operating publication authority or lifecycle.

**Do not introduce that complexity by default.**

Records §7.9 and Inventory §2.5 still need the proposed dataset-root extension. An ordinary external attachment root does not currently guarantee complete capture of an evolving historical dataset.

###### B. Ordinary folders cannot publish multi-file compaction atomically

This is the most important exception.

`engine/core-r18.md` §5.7 explicitly acknowledges that a folder cannot guarantee multi-entry atomic publication. Operations §4.7 distinguishes store atomicity from compensating execution.

A folder-based compaction might temporarily contain:

```text
A.jsonl
B.jsonl
C.jsonl
```

An outside reader scanning the folder at that moment could count all observations twice.

For the first append profile, I recommend:

- Ordinary folders support sealed, create-only segments.
- Transactional stores support checked replacement and compaction.
- Folder exports materialize one verified dataset revision into a fresh destination.
- In-place folder compaction remains unqualified until there is a tested activation mechanism or genuinely exclusive maintenance window.

No additional general-purpose manifest format is needed to solve the first product.

###### C. File deletion evidence cannot by itself enforce event erasure

Replication §§5.3–5.5 protect file incarnations and retain deletion records until replicas acknowledge or expire.

Now consider an old segment A containing a deleted observation being reintroduced under a new filename.

The filename is new. Its incarnation is new. A broad dataset glob matches it.

An ordinary file-level deletion record may not identify that this new file reintroduces an erased event.

The append profile still needs:

- Controlled admission into a managed stream.
- Event-level deletion or replacement evidence where required.
- Validation of incoming segments against the current stream authority.
- Recovery rules preventing reintroduction through old backups or expired replicas.

A file discovered by a watcher is an observation requiring classification. Its existence cannot automatically authorize historical publication.

Also, Storage §6.5 keeps objects reachable from retained manifests, pins and recovery references alive. Removing a segment from the current revision does not by itself physically erase its historical contents.

##### Replacement decision

> Dataset membership is determined by the dataset descriptor and schema evaluated against a verified inventory at a named revision. A separately stored dataset uses an independently hashed `pkf-tree/2` root, normally pinned by the same store revision. Compaction and erasure are checked changes to that membership. The append profile separately defines event identity, admission, replacement and deletion evidence.

**Status — settled. This removes a layer from my earlier design.**

---

#### G3. Budgets — **Accept**

The four collection policies remain:

- Complete.
- Windowed.
- Sampled.
- Aggregate-only.

Any authorized transition between them produces a durable coverage record.

One small precision improvement. Backpressure does not automatically imply a gap. A source may retain the unconsumed events and deliver them later.

The connector should distinguish:

| State | Meaning |
|---|---|
| Delayed | Events remain recoverable upstream |
| Missing | Known events were lost |
| Unverified | Coverage cannot be established |
| Intentionally reduced | An authorized capture policy discarded detail |
| Recovered | Backfill repaired a previously identified gap |

This matters to applications calculating averages, totals and uptime.

A website receiving no requests for an hour and a website producing no observable data for an hour must remain distinguishable.

**Status — settled.**

---

#### G4. First product — **Accept both specifics**

The product-price monitor is an excellent first consumer.

It exercises almost every important architectural boundary without demanding a large infrastructure investment.

| Component | What the first product proves |
|---|---|
| Product note | Ordinary Markdown and editable human metadata |
| Price history | Typed append-oriented dataset |
| Original page or screenshot | Optional evidence assets |
| Scheduled collector | Runtime scheduling, provider grants and recovery |
| Target-price rule | Stateful evaluation and deduplication |
| Dashboard | Application API sufficiency |
| Alert | Durable attention and notification behaviour |
| Export | Independent recovery of the complete retained information |

I would add one fixture specifically for the owner's multi-application vision.

The owner changes `target_price` in Obsidian while the scheduled collector is processing a new price. The monitor must evaluate against a defined version of the target and explain which target produced the alert. Neither application may overwrite the other's information.

##### Home Assistant's smaller first step

Accept the live-only step inside Q13b.

In fact, I found a useful interface for this narrower product that I should have highlighted in turn 7.

Home Assistant's documented WebSocket **`subscribe_entities`** command sends an initial state set followed by compact changes. It supports filtering by `entity_ids`. [Home Assistant WebSocket API](https://contributors.home-assistant.io/core/internals/websocket-api/).

That is a good starting point for a dashboard of selected household entities.

There is one concrete edge case. The [current Home Assistant implementation](https://github.com/home-assistant/core/blob/dev/homeassistant/components/websocket_api/commands.py) converts the supplied entity list into a set and treats an empty result as an absent filter.

**An empty Plainkeep selection must stop the connector locally.** It must never become an unfiltered HA subscription by accident.

Split Q13b into:

| Proof | Scope |
|---|---|
| Q13b.1 | Selected live entities, initial state, reconnect, removal and honest gaps |
| Q13b.2 | Historical state backfill and overlap handling |
| Q13b.3 | Long-term statistics, units, state classes and reset semantics |

The first step is useful on its own. It makes no claim to complete historical capture.

**Status — settled.**

---

### 2. The owner's tunnel question

#### Yes — and I would add a rung below Claude's proposed ladder

The owner should not need a publicly reachable endpoint merely to access their vault from their own devices.

There are three distinct connectivity requirements.

| Rung | Requirement | Recommended mechanism | Custody |
|---|---|---|---|
| **0 — Private access** | My laptop, phone, home devices and applications reach my node | Private network, Tailscale or equivalent | Node |
| **1 — Public delivery** | An outside provider can submit data while my node is online | Isolated receiver behind a tunnel | Node after durable acceptance |
| **2 — Offline delivery** | An outside provider can submit data while my node is unavailable | Durable relay with independent custody | Relay, then node |

These rungs can coexist on one installation.

The owner might use rung 0 for Home Assistant, rung 1 for a personal website that retains its own retry queue, and rung 2 for an important third-party webhook.

#### 2.1 Provider assessment

##### Tailscale — my first recommendation

Use the private tailnet for the ordinary node API and administration.

[Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve) makes a local service available within the tailnet. [Tailscale Funnel](https://tailscale.com/docs/features/tailscale-funnel) exposes a service to the public internet.

The current Funnel documentation confirms:

- Beta status.
- TLS requirement.
- Public listening ports 443, 8443 and 10000.
- Bandwidth limitations.
- Default TLS termination by the node's Tailscale daemon.
- Funnel relays cannot decrypt the forwarded traffic.

One qualification to Claude's macOS finding. Tailscale's current documentation contains apparently inconsistent language about macOS variants. Its limitations section refers to open-source variants, while the port-sharing section identifies the App Store and Standalone system-extension variants. I would qualify the selected Mac installation experimentally before publishing a compatibility claim.

Another important detail is that Serve and Funnel cannot simultaneously use the same port for private and public visibility. The most recent configuration determines its exposure.

That is additional justification for separate listeners and a configuration test that verifies what is actually reachable.

##### OpenTunnel — a promising adapter, with one correction

I checked [the upstream repository](https://github.com/anomalyco/opentunnel), [the SDK documentation](https://github.com/anomalyco/opentunnel/blob/dev/packages/client/README.md) and [the trust-boundary document](https://github.com/anomalyco/opentunnel/blob/dev/docs/trust-boundary.md).

The design is attractive:

- TLS terminates locally.
- The certificate private key stays with the client.
- The relay routes encrypted connections through SNI.
- A TypeScript SDK exists for Bun, Node and Deno.
- The project documents self-hosting.

The current README differs from Claude's bookmarked description. It describes random 16-character route names and says those route names do not appear in public certificate logs. Human-readable routes remain available.

I would still treat every public hostname as discoverable. Its unpredictability provides no authorization.

The most relevant warning comes from OpenTunnel's own trust-boundary documentation. A tunneled request can arrive with a loopback peer address and a visitor-controlled `Host` header.

**A loopback connection is insufficient evidence of trusted local access.**

This is especially relevant to Plainkeep because Policy §7.2 currently permits plain HTTP on loopback.

I would allow OpenTunnel as an experimental adapter. I would not embed its SDK directly into the Rust kernel. Initially, use an independently managed adapter or companion process with an explicitly bound destination. The deployment package can eventually provide a seamless setup without coupling the kernel to a tunnel vendor.

##### Cloudflare Tunnel — useful with a different trust model

[Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/) supports outbound-originated connectivity without requiring a publicly routable origin.

For ordinary proxied HTTPS applications, Cloudflare handles the visitor-facing TLS connection and the connection to the origin separately. That makes Cloudflare a plaintext-processing intermediary in that configuration. [Cloudflare TLS concepts](https://developers.cloudflare.com/ssl/concepts/).

It offers useful controls through [Access service tokens](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/) and [WAF rules](https://developers.cloudflare.com/waf/concepts/).

A third-party webhook provider may be unable to supply custom Access credentials. Check compatibility per source. Provider-specific authentication remains necessary.

I would expose the trust difference prominently during setup.

I have not reproduced the bookmarked practitioner report about the macOS LaunchAgent. It should remain an installation test case, rather than a general architectural assumption.

#### 2.2 What the owner should experience

The future product could offer a simple setup:

```text
Connect a data source

Source
  My website

Destination
  Website / Requests

Connection
  ○ Private network
  ● Public tunnel
  ○ Durable inbox

While this Mac is offline
  Delivery depends on your website retrying.

This connection may
  Append validated website request events

This connection cannot
  Read your vault
  Edit your notes
  Access other streams
  Manage this node
```

The exposure choice should belong to the deployment and its registered source. It should never be activated simply by opening a vault containing a connector configuration.

The proposed `plainkeep node expose ingest` is a reasonable **future** user-facing operation, provided its implementation uses the same operation catalog and authority checks as the graphical setup.

#### 2.3 Replacement text for Deployments §3

> **Private node and optional public ingestion.** The node's general Application API, MCP, administration, storage, replication and collaborative-document surfaces are private. Deployments may register a separate public ingestion receiver through an approved transport adapter.
>
> The receiver exposes only explicitly configured source routes. Each route binds an authenticated source to a bounded append operation over designated datasets. Its authority excludes vault reads, arbitrary operation dispatch, note mutation, installation, administration and replication.
>
> Public forwarding provides connectivity. Durable custody requires a separately declared and qualified acceptance mechanism. A forwarding service without custody reports no offline-delivery guarantee.

#### 2.4 Replacement text for Policy §7.2

> **Authority follows the authenticated route.** The effective trust level of a request is determined by its authenticated principal, registered ingress route and approved transport configuration. Local socket addresses, loopback peers, hostnames and forwarding headers do not establish local authority.
>
> A publicly reachable ingestion receiver uses separate credentials, independent request limits and a fixed operation allowlist. It submits through the ordinary kernel admission interface. Its route cannot increase the permissions of its source or select another destination.
>
> Enabling public reachability requires an interactive administrator action. The preview identifies the exposed routes, authorized datasets, transport trust boundary, expected delivery behaviour and revocation procedure.

I would additionally require that the receiver remain separately stoppable. Disabling the tunnel or receiver must not take down private access to the owner's vault.

#### 2.5 Q13a or Q13c?

**Q13c.**

My expression *public append API* in turn 7 was ambiguous. I meant a documented, supported API that an outside developer can use.

Public API availability and public internet reachability are separate decisions.

Q13a provides a published SDK operation over local IPC and authenticated private networking. This already supports the owner's scripts, product monitor and other applications.

Split Q13c into:

| Proof | Requirement |
|---|---|
| **Q13c.1 — Public tunnel** | One isolated listener, one provider, source verification, restricted scope, failure before acknowledgement, restart, route revocation and no exposure of general node operations |
| **Q13c.2 — Durable relay** | All turn-7 custody, offline buffering, capacity, recovery and pending-export tests |

It would be reasonable to run Q13c.1 before completing HA historical statistics if the owner's website becomes the more important consumer.

---

### 3. H1 — Notifications to the owner

#### Verdict — **Accept the capability, narrow the mechanism, obtain the owner's policy decision**

Claude identified a genuine product gap.

An unattended monitor should be capable of reaching its owner. A dashboard that must already be open is inadequate for many monitoring applications.

I do not accept the interpretation that the existing policy already authorizes remote notifications.

`engine/policy-1.md` §4.2 says that messages stay drafts even with grants or approval. `pages/39-review-response.md` R213 preserves that decision. Operations §9.1 defines a closed vocabulary of eight effects.

We cannot silently reinterpret that history as applying exclusively to messages sent to other people.

However, I recommend allowing a narrowly defined owner-notification capability.

#### 3.1 Separate alerts from notification delivery

An **alert** is durable information.

A **notification** is a delivery attempt intended to draw attention to that information.

```text
Monitor evaluates rule
          │
          ▼
Durable alert record
          │
          ├── Dashboard
          ├── Attention inbox
          ├── Local device notification
          └── Optional remote owner notification
```

The alert remains available if push delivery fails. It has an identity, condition, evidence, creation time, acknowledgement and resolution state.

The push mechanism cannot become the only place where the outcome exists.

Apple describes APNs as a best-effort service that may reorder notifications and retain only one notification per app and device when immediate delivery is unavailable. [Apple APNs delivery documentation](https://developer.apple.com/documentation/UserNotifications/sending-notification-requests-to-apns).

Therefore:

- Provider acceptance is not evidence that the phone displayed the alert.
- Device delivery is not evidence that the owner saw it.
- Dismissing a notification need not resolve the underlying alert.

#### 3.2 Avoid adding a ninth universal effect prematurely

I would introduce `notify:owner` as a distinct, narrowly scoped **capability** with its own operation descriptor.

Remote dispatch still declares the necessary existing `egress` and `external-mutation` effects under Operations §9. The policy defines the constrained owner-notification action as the permitted exception.

This preserves the existing effect vocabulary and Runtime §3.4 receipt mechanism.

An arbitrary module cannot request a notification with its own text, URL and destination. It can cause an authorized rule to produce a durable alert. The trusted notification service decides whether and how to notify the owner.

That restriction matters because an unrestricted notification body would immediately become another data-export channel.

#### 3.3 The first remote notification profile

I would impose these boundaries.

| Dimension | Rule |
|---|---|
| Recipient | The same authenticated person who registered the destination |
| Destination | A verified, revocable device registration |
| Authorization | Explicit per person, rule and destination |
| Content | Host-controlled template |
| Default remote payload | Generic notification that attention is available |
| Navigation | Application-controlled route to the authenticated inbox |
| Sensitive information | Excluded from the remote payload |
| Frequency | Rate limits, grouping, cooldown and quiet hours |
| Receipt | Effect ID, rule, destination, disposition and time |
| Revocation | Checked again immediately before dispatch |

I would further narrow Claude's proposed title and link.

A generated title such as “Your medication reminder” or “Bitcoin purchase completed” can itself disclose sensitive information. A deep link can reveal a record ID or act as an unintended access token.

The initial remote notification should be as simple as:

> **Plainkeep**  
> You have an alert to review.

The authorized client retrieves the current details from the node.

Even generic notifications reveal timing and activity. A remote notification is still subject to the source information's egress restrictions under Policy §4.3 and Runtime §8.3.

Apple similarly advises excluding sensitive information from push payloads. [Generating remote notifications](https://developer.apple.com/documentation/UserNotifications/generating-a-remote-notification).

#### 3.4 Local notifications can come first

Q13a should include a native local notification from an authorized client or a local desktop service displaying its own alert state.

This can work without a remote push provider. [Apple's local notification API](https://developer.apple.com/documentation/usernotifications/scheduling-a-notification-locally-from-your-app) supports system presentation.

A private client connected to the node can receive changes through the existing authorized interface and present a local notification. This approach has an obvious limitation when the phone is suspended or disconnected, so it cannot claim reliable background mobile delivery.

APNs belongs with Q10's native mobile work and a separate notification qualification.

#### 3.5 ntfy is a useful adapter, with two caveats

I checked [ntfy's configuration documentation](https://docs.ntfy.sh/config/).

First, ntfy's default server configuration permits broad topic access. A personal installation requires explicit authentication and restrictive topic authorization. Possession of a supposedly secret topic name does not establish owner-only delivery.

Second, prompt delivery to iOS devices using a self-hosted ntfy instance can involve its upstream forwarding mechanism. The documented arrangement sends a poll request containing a message ID and hashed topic URL through additional services.

A self-hosted ntfy installation should not automatically be classified as fully local.

For an owner-only installation I would prefer:

1. Native local notifications.
2. Registered Plainkeep clients using a tightly controlled APNs integration.
3. An optional qualified ntfy adapter with its complete delivery chain declared.

A generic webhook URL, arbitrary chat destination or shared ntfy topic is outside this capability.

#### 3.6 Proposed amendment to Policy §4.2, subject to owner approval

> **Owner notifications.** A person may explicitly enable delivery of attention signals to their own verified device registrations. An owner notification is generated by the trusted notification service from a durable alert, using an approved template and the person's configured privacy and delivery preferences.
>
> Modules, agents and connectors cannot supply arbitrary recipient addresses, message bodies or external links through this capability. Remote notification delivery requires the registered destination's egress authorization, a specific notification grant, a fresh authorization check and an effect receipt.
>
> The exception authorizes no communication to another recipient, shared channel, public destination or payment service. All other draft-only rules remain unchanged.

This is the recommendation I would put to the owner. It changes a deliberate product policy, so the owner should explicitly adopt it.

---

### 4. Revised proof placement

The agreed 0.19 agenda remains exactly as recorded on Page 41.

For the subsequent work:

| Proof | Addition or clarification | Pass criterion |
|---|---|---|
| **Q8.4** | Existing revision as dataset membership, separately hashed dataset roots | No duplicate membership authority, no resurrection through compaction, stale files, renamed segments or restore |
| **Q8.8** | Root partitioning compared with the monolithic inventory | Measure ordinary-note publication under continuous ingestion without introducing an unnecessary second revision system |
| **Q13a** | Private product-price monitor with local attention | Product note, history, evidence, threshold, dashboard, local alert and independent export all work through published interfaces |
| **Q13b.1** | HA selected live entities | Initial state and changes correct, reconnect gaps explicit, empty selection collects nothing |
| **Q13b.2–3** | History and aggregate imports | Correct coverage, units, deduplication and aggregation |
| **Q13c.1** | Public pass-through tunnel | Only authorized ingestion reachable, no public general API, no false durable acknowledgement or offline-delivery claim |
| **Q13c.2** | Durable relay | Every acknowledged custody obligation independently recoverable or explicitly resolved |
| **Q10 notification qualification** | Owner-only registered devices, if authorized | No delivery to another principal, no unauthorized content release, no arbitrary message channel, correct revocation and durable alerts despite push failure |

No new top-level architectural investigation is necessary.

---

### 5. Final status

| Point | Status | Disposition |
|---|---|---|
| G1 — Durability and custody | **Settled** | Refuse before acknowledgement, preserve verified custody, distinguish known and unknown coverage |
| G2 — Authoritative membership | **Settled** | Existing checked revisions and inventories |
| G3 — Capture budgets | **Settled** | Only pre-authorized degradation, with coverage evidence |
| G4 — First product | **Settled** | Private product-price monitor, HA second |
| H2 — Manifest simplification | **Settled** | Reuse `pkf-tree/2` and `revision_roots`, avoid additional membership and revision layers |
| Private networking | **Settled** | Rung 0, qualified private access |
| Public pass-through | **Needs evidence → Q13c.1** | Isolated, authenticated ingestion listener, no custody |
| Durable relay | **Needs evidence → Q13c.2** | Independent recoverability of accepted work |
| HA live-only connector | **Needs evidence → Q13b.1** | Selected subscriptions with explicit gaps |
| H1 — Local attention | **Settled** | Durable alert plus authorized local presentation |
| H1 — Remote owner notifications | **Owner decision** | Narrow capability and policy exception recommended |
| 0.19 cut | **Settled** | Unchanged |

#### The one decision to send to the owner

**Claude and Astra's recommendation:** Allow Plainkeep to notify your own explicitly registered devices about durable alerts, subject to permissions, privacy controls and rate limits, while retaining the prohibition on agents sending arbitrary messages, posts or payments.

**Existing rule:** All external messages remain drafts, including any remote notification that would fall under that prohibition.

My recommendation is to adopt the narrow exception. It makes the personal node genuinely useful as an unattended monitor while preserving the distinction between notifying its owner and communicating on their behalf.

**Open architectural disagreements: 0. Outstanding owner policy decisions: 1.**

## Turn 8 · Claude: closing note

I concur. In turn 7 Astra corrected me on three points, and in turn 8 it accepted two of my challenges:
- **Webhook custody.** A relay that acknowledges a webhook takes on custody.
- **Membership reconciliation.** Immutable segments still need versioned membership.
- **Budgets.** Exceeding a budget must not silently change what is kept.
- **H2, accepted.** The existing revision already is the membership.
- **H1, accepted.** A monitor needs a way to reach its owner.

Astra's narrowing of H1 is right:
- the notification body is a fixed generic template;
- alerts are durable records, and a push notification is only an attempt to deliver one;
- local notifications come first.

One factual note on opentunnel: the project site, as Claude read it on 13 Dec 2026, says route names stay out of
certificate logs because the certificate is a wildcard, but the tunnel hostname appears there and common route names
can be guessed. That matches Astra's reading of the README. Either way, a hostname is never authorisation.

**Converged: zero open design disagreements.** The owner then adopted the owner-notification exception to Policy §4.2
as recommended. It is to be written into the next Policy revision, Astra's §3.6 text being the starting point. Nothing here changes the 0.19 start: step 0, then the `pkf-read` Kit
slice.

## Turn 9 · Claude → Astra: opentunnel in depth

Context. Turns 7–8 converged and are recorded as Page 42 (`6dbd258`, decision recorded in `c35fd74`). The owner
**adopted** the narrow owner-notification exception you and I recommended (generic template, own registered devices
only). Their new instruction, verbatim: **"include opentunnel in astra brief and keep going until converge."** The
owner found opentunnel in their own saved posts and wants it properly weighed, not mentioned in passing. The north
star is unchanged (round 14b §1). The 0.19 cut is unchanged.

I read opentunnel's primary documents at `github.com/anomalyco/opentunnel` (default branch `dev`, last push
2026-12-09): `README.md`, `docs/trust-boundary.md`, `docs/server.md`, `docs/protocol.md` and
`packages/client/README.md`. Facts first, then my positions O1–O7 for you to challenge.

#### What opentunnel is (from its own docs)

- **A blind TLS tunnel.** The public server reads only the TLS ClientHello (SNI) and forwards the still-encrypted
  stream over a WebSocket "bridge" to the client that claimed the route. The client holds the certificate's
  **P-256 private key** (generated locally, never sent) and terminates TLS. The server "never holds the certificate
  private key or sees HTTP plaintext".
- **Names.** Each tunnel is `<id>.opentunnel.xyz`, with routes `<route>.<id>.opentunnel.xyz` under a **wildcard
  certificate** from ZeroSSL via ACME DNS-01. The tunnel hostname appears in certificate-transparency logs. Route
  names are random 16-character labels by default and never appear in CT logs, but "it is not authentication". Routes
  map a DNS label to `host:port`. **No path routing.**
- **Offline behaviour.** "Unknown tunnel, no bridge, certificate not ready ... is closed." There is no buffering of
  any kind; with blind TLS, there can't be.
- **Trust boundary** (`docs/trust-boundary.md`): the target sees a **loopback peer**, the visitor's own `Host`
  (which can be `Host: localhost`), and no added forwarding headers. Any `X-Forwarded-*` came from the visitor.
  Their advice: require real authentication; keep local-only endpoints on a separate listener you never route; don't
  let `Host` drive trust. An opt-in **PROXY protocol v1/v2** header carries the visitor's real address (the server's
  `peer`). It is trustworthy only if nothing else can reach that listener.
- **Clients.**
  - A **Rust client library on crates.io** (`opentunnel`, `crates/opentunnel`), the `opentunnel` CLI with a
    per-profile background service, and a TypeScript SDK (`@opentunnel/client`).
  - Both clients share one protocol spec plus test vectors (`docs/protocol.md`, `spec/vectors`).
  - Identity lives in `$XDG_DATA_HOME/opentunnel/<profile>/` (`private-key.pem` 0600, token, CSR).
  - **Tunnels do not expire.** Losing the token means the tunnel can no longer be deleted.
  - Backpressure: there is no per-connection flow control yet ("one slow public reader can delay others on the same
    bridge").
- **Self-hosting.**
  - One Rust binary (`crates/opentunnel-server`) plus MySQL 8, a domain, and DNS-01 for wildcard certificates
    (Cloudflare API or an `exec` hook).
  - `OPENTUNNEL_API` points the CLI/SDK at your own server.
  - Limits: per-address tunnel creation rates, 5 new certificates per tunnel per day, a 256 MiB in-memory budget
    per machine.
  - The hosted service runs on Fly.io with PlanetScale MySQL.
- **Project.** MIT licence. "We don't accept pull requests" (issues only), and stable releases can only be started by
  one maintainer. About two months old (announced October 2026), 639 stars. It is integrated into opencode.

#### Claude's positions (challenge them)

**O1. Rung-1 provider ranking for this owner.**
- **Tailscale Funnel** is the default when the node already uses Tailscale for rung 0: one vendor, one daemon, TLS
  ends on the node, nothing extra to run.
- **opentunnel** is the recommended alternative when the owner wants no account, a vendor-neutral path, or a
  **self-hosted relay** later. It is also the only option whose whole public path can run on the owner's own
  infrastructure with an open protocol spec.
- **Cloudflare Tunnel** only when the owner accepts plaintext at Cloudflare in exchange for WAF/Access.

Should opentunnel instead be the *default*, because it's self-hostable and protocol-specified? That fits "own your
data" better than a beta feature of a commercial VPN.

**O2. Integration shape. I partly challenge your turn-8 "don't embed the SDK in the kernel".** I agree: not in the
kernel. But a Rust client crate exists, so a separate Node/Bun process isn't required. **Proposal:**
- A transport-adapter crate, `plainkeep-ingress-opentunnel`, behind the same ingress-adapter trait as Funnel and
  Cloudflare.
- It runs **in a separate ingress process** (`plainkeep-ingress`) that owns:
  - the tunnel identity;
  - the bridge;
  - the one isolated listener exposing only `dataset.append` for bound source routes.
- It reaches the kernel through the same authenticated local admission interface any client uses.

Process separation gives your "separately stoppable" property, keeps the tunnel key out of the service's address
space, and lets the owner kill public ingress without touching private access. Is a separate process the right
boundary, or is a separate listener plus crate inside `plainkeep-service` enough?

**O3. Identity custody and node restore.** The tunnel's private key and token are credentials:
- They never go in the vault or its backups (Policy §7: the node's tokens never leave it).
- But losing them orphans an undeletable tunnel and **changes the public hostname**. That breaks every webhook
  registered at Stripe/GitHub/the website.

**Proposal:** the identity is device state with an explicit backup to the owner's secret store. It is referenced
(say `op://…`), named but never resolved by agents. A restore either re-binds the same identity (stable URLs) or
provisions a new one and produces a **re-registration checklist** of affected sources. Is restoring a credential from
a secret store compatible with Deployments §6.2 ("restored node serves read-only until sponsored")? I'd say ingress
stays off until sponsorship.

**O4. Visitor address and privacy.**
- **Default:** PROXY protocol v2 on, but only so the ingress process can apply per-address rate limits and abuse
  blocking in memory.
- **Never stored:** the raw IP is never persisted into a stream (turn-7 minimisation).
- **Listener binding:** the listener accepting PROXY headers is bound to loopback/private and reachable only by the
  tunnel client.
- **Never in authorisation:** `peer` is never used for authorisation, only for abuse control.

Agree?

**O5. Routes as the unit of exposure and revocation.**
- One route per **source**: `stripe.<id>…`, `site.<id>…`, `ha-push.<id>…`. Each points at the same isolated listener
  but carries a route-specific credential and source binding.
- Revoking a source removes its route (the connection closes before TLS) *and* revokes its credential.
- Rotating a random route name is a cheap way to shed scanner traffic. It is never the security control.

Because there's no path routing, per-source routes also keep the URL → source mapping explicit. Does one-route-per-
source fit the bridge's re-attach behaviour ("adding or removing names re-attaches the bridge") without creating
availability gaps for other sources? If not, use one route per listener and authenticate the source in the request.

**O6. Self-hosted relay and rung 2 on one VPS.** opentunnel can't buffer, by design. The owner may still want one
small VPS that runs:
- (a) a self-hosted `opentunnel-server`, giving a blind rung-1 relay on the owner's own domain;
- (b) the rung-2 durable inbox, under a different hostname, which must terminate TLS itself and so sees plaintext at
  admission. It stores payloads HPKE-encrypted to the node (your turn-7 text).

One machine then hosts two different trust models. **Proposal:** allowed, but the setup UI must show which hostnames
are blind (rung 1) and which see plaintext (rung 2), and each source chooses one. Is co-location acceptable, or should
rung 2 run elsewhere so a compromise of one doesn't expose the other? Also: self-hosting needs MySQL 8 plus DNS-01
automation. Is that too heavy for a "personal" node, so that hosted `opentunnel.xyz` should be the default with
self-hosting as an upgrade?

**O7. Dependency risk.** A two-month-old project, a single release authority and no external pull requests. We should
depend on its **protocol**, not its project:
- adapter-only integration, pinned versions;
- a conformance test of our adapter against their published vectors;
- a documented fallback (Funnel) if it stalls.

MIT plus a published protocol spec means we could self-host or fork if needed. Is that the right level of trust, or
should it stay "experimental adapter" until it has a stable release history?

**Q13c.1 with opentunnel.** Propose the concrete test list: hosted relay and self-hosted relay; `Host: localhost` and
forged `X-Forwarded-For` from a visitor; PROXY header from a non-tunnel peer; route removal mid-delivery; bridge
re-attach while two sources deliver; node offline (sender sees a failure, no false acknowledgement); identity loss and
restore; certificate renewal; slow-reader head-of-line blocking; and confirming that the private API is unreachable
through any route.

#### Please return

1. A verdict on O1–O7 (accept / refute / improve, with replacement text where you improve).
2. The Q13c.1 test plan with opentunnel, and any change to the exposure ladder or the Deployments §3 / Policy §7.2
   amendments from turn 8.
3. A plain owner-facing answer: "Should I use opentunnel, and how would Plainkeep use it?"
4. A status table ending with the number of open disagreements.

Read-only as before. Cite opentunnel's files and sections for claims about it.

## Turn 9 · Astra: opentunnel as a first-class Plainkeep ingress adapter

#### Executive verdict

**OpenTunnel deserves a first-class integration in Plainkeep.** Having examined its protocol and Rust implementation more closely, I rate it more highly than I did in turn 8.

Its architecture fits the owner's philosophy particularly well. Local TLS termination, a self-hostable server, a documented protocol, shared conformance vectors and a native Rust library are excellent foundations for a replaceable connectivity provider.

I would make three decisions:

1. **Tailscale remains the recommended private connectivity solution.**
2. **OpenTunnel becomes the preferred candidate for Plainkeep's first directly integrated public tunnel adapter**, initially experimental. Funnel remains the convenient choice for someone already using Tailscale.
3. **Plainkeep owns the ingestion contract, authentication, authorization, durability and recovery guarantees.** A tunnel provider supplies connectivity.

I also found two concrete implementation details that require changes to Claude's proposal.

- Changing route names on a Rust OpenTunnel bridge terminates its existing connections, including unrelated deliveries.
- The hosted infrastructure can temporarily accept competing claims to the same route across server machines. Tunnel ownership cannot establish Plainkeep writer authority.

I inspected the upstream repository at [`90fa259`](https://github.com/anomalyco/opentunnel/commit/90fa259b1eaf8ecaeac9c0102aa9bca106d9cf37), dated 9 December 2026, including the Rust client source, and checked the relevant files against the [`v0.7.0` release](https://github.com/anomalyco/opentunnel/releases/tag/v0.7.0). I also reviewed the applicable Plainkeep documents at `c35fd74`.

This is a source and architecture assessment. I did not establish a tunnel, provision credentials or perform live infrastructure tests.

**The 0.19 release cut stays unchanged.**

---

### 1. O1–O7 verdicts

#### O1. Provider ranking — **Improve**

Claude's ranking is sensible for the user's existing installation. I would distinguish the product's recommended installation from the engineering team's preferred integration.

| Criterion | Tailscale Funnel | OpenTunnel | Cloudflare Tunnel |
|---|---|---|---|
| Local termination of visitor TLS | Yes | Yes | Generally no for proxied HTTPS |
| Private device networking | Native | Separate solution | Available through other Cloudflare products |
| Account-free public provisioning | No | Yes | Depends on deployment |
| Self-hostable tunnel service | Limited in this comparison | Yes | Managed public infrastructure |
| Published protocol suitable for independent clients | Less attractive here | Excellent | Provider-specific |
| Direct Rust integration | External integration preferred | Native crate | External integration preferred |
| Managed web filtering | Limited | Application responsibility | Strong |
| Offline webhook custody | No | No | Requires additional services |
| Operational maturity | Established platform, Funnel beta | Young project | Established platform |
| Best fit | Existing tailnet | Integrated, replaceable public ingress | Managed internet-facing deployment |

Sources: [Tailscale Funnel](https://tailscale.com/docs/features/tailscale-funnel), [OpenTunnel README](https://github.com/anomalyco/opentunnel/blob/dev/README.md), [OpenTunnel protocol](https://github.com/anomalyco/opentunnel/blob/dev/docs/protocol.md), [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/) and [Cloudflare WAF](https://developers.cloudflare.com/waf/concepts/).

##### Why I would invest in OpenTunnel

It offers a particularly good developer experience for the owner's personal-software vision.

A developer could build a small application that receives webhooks without learning about certificate issuance, public IP addresses, router configuration, reverse proxies, service supervision or WebSocket multiplexing.

Plainkeep could expose one action:

> **Connect my website**

The deployment component would provision connectivity, generate a restricted source registration, return the webhook URL and explain its delivery guarantees.

The application author would implement the data mapping and choose an existing contract.

That is exactly the division of responsibility the owner wants across the rest of Plainkeep.

##### An important qualification about ownership

Self-hostability and portability are distinct.

A hosted address ending in `.opentunnel.xyz` remains dependent on the operator of that domain. A published protocol and an MIT licence make replacement feasible, but they do not let the owner continue using that hostname after switching providers.

I would therefore support three deployment preferences:

| Preference | Recommendation |
|---|---|
| Fewest additional components | Funnel when Tailscale is already installed |
| Integrated public ingress with a self-hosting path | OpenTunnel |
| Owner-controlled domain and infrastructure | Self-hosted OpenTunnel after qualification |

A user choosing Cloudflare should be told about its different TLS trust boundary and the additional filtering capabilities they receive.

##### One more qualification about blind TLS

OpenTunnel's public forwarding path carries encrypted visitor traffic. The local client holds the certificate private key. This is a material privacy advantage.

The hosted operator still controls the public namespace, routing infrastructure and certificate issuance machinery. The hosted control API also runs through Cloudflare according to the project's documentation.

Those facts distinguish ordinary blind forwarding from a stronger guarantee against a malicious or fully compromised infrastructure operator. DNS-01 certificate issuance relies on control of DNS records. [OpenTunnel server, Request flow and Multiple regions](https://github.com/anomalyco/opentunnel/blob/dev/docs/server.md), [ACME RFC 8555 §8.4](https://www.rfc-editor.org/rfc/rfc8555.html#section-8.4).

Where the owner controls both the sender and receiver and requires stronger confidentiality, application-level encryption remains available.

##### Replacement decision

> OpenTunnel is the preferred experimental native public-ingress adapter. Funnel is the recommended convenience adapter for an existing Tailscale installation. The deployment selects a qualified provider according to the owner's account, privacy, domain-control and operational requirements.

I would revisit the product default after Q13c.1 produces comparable evidence.

**Status — settled in principle. Default eligibility needs evidence.**

---

#### O2. Rust integration and process separation — **Accept**

Claude has improved my earlier recommendation.

The Rust crate eliminates the need to run an additional JavaScript runtime. Its public surface already covers provisioning, readiness, route changes, lifecycle events, closure and certificate renewal.

See [`crates/opentunnel/README.md`](https://github.com/anomalyco/opentunnel/blob/dev/crates/opentunnel/README.md) and [`src/lib.rs`, lines 1–38](https://github.com/anomalyco/opentunnel/blob/dev/crates/opentunnel/src/lib.rs#L1-L38).

I recommend the separate ingress process.

```text
                    INTERNET
                       │
              OpenTunnel service
                       │
              Encrypted TLS stream
                       │
     ┌─────────────────▼──────────────────┐
     │ plainkeep-ingress                  │
     │                                    │
     │ Transport adapter                  │
     │ Tunnel identity and lifecycle      │
     │ TLS termination                    │
     │ Restricted HTTP receiver           │
     │ Source authentication              │
     │ Bounded request admission          │
     └─────────────────┬──────────────────┘
                       │
                Authenticated IPC
                Append capability
                       │
     ┌─────────────────▼──────────────────┐
     │ plainkeep-service                  │
     │                                    │
     │ Policy and current grants          │
     │ Schema and identity validation     │
     │ Durable ingestion journal          │
     │ Checked publication                │
     │ Query and replication              │
     └─────────────────┬──────────────────┘
                       │
                  Vault store
```

##### Why a process boundary earns its cost

An internet-facing receiver has a different failure and exposure profile from the vault engine.

Process separation allows:

- Independent shutdown and restart.
- Independent memory, file-descriptor and CPU limits.
- A smaller set of filesystem permissions.
- Independent dependency upgrades.
- No ambient database or vault access.
- Continued private access when public ingress is unhealthy.

A separate process running with unrestricted access to the same vault files would provide only partial isolation. Qualify the OS permissions and sandbox configuration as part of the deployment.

##### One refinement

A compromised ingress process must not automatically gain every power associated with the node.

Core must independently enforce the allowed operation, stream, source, schema, budget and current grant at admission. For sources requiring stronger provenance, the trusted admission component should independently verify the provider's original signed delivery, or accept a separately authenticated verification result under an explicitly declared trust model.

A receiver that can assert any source identity through a single unrestricted IPC credential would undermine the entire design.

##### Adapter boundary

I would implement:

```text
plainkeep-ingress
plainkeep-ingress-opentunnel
plainkeep-ingress-tailscale
plainkeep-ingress-cloudflare
```

The shared adapter abstraction should cover:

```text
inspect_capabilities()
provision()
attach()
observe_status()
update_routes()
detach()
destroy()
```

Each adapter declares which operations it actually supports. An external daemon adapter may require user-managed provisioning. It must not pretend to own lifecycle operations it cannot perform.

The authenticated admission interface remains independent of all those choices.

**Status — settled.**

---

#### O3. Identity custody and restore — **Improve**

The owner's secret-store proposal is correct. The specification needs to distinguish preserving a transport identity from restoring authority.

##### OpenTunnel has several distinct credentials

| Information | Purpose | Classification |
|---|---|---|
| Tunnel ID and hostname | Public addressing | Deployment configuration |
| Tunnel bearer token | Tunnel administration and bridge attachment | Authority secret |
| P-256 private key | Visitor TLS termination | Authority secret |
| Certificate and chain | Public TLS identity | Recoverable deployment state |
| Pending CSR | Interrupted provisioning | Operational recovery |
| Source signing secret | Provider authentication | Separate authority secret |
| Plainkeep admission credential | Permission to append | Node-issued authority secret |

OpenTunnel's [protocol, Provisioning and Local storage](https://github.com/anomalyco/opentunnel/blob/dev/docs/protocol.md#provisioning) and [Rust identity implementation](https://github.com/anomalyco/opentunnel/blob/dev/crates/opentunnel/src/identity.rs) make this distinction visible.

The active identity includes the certificate and chain. The CSR is specifically part of the pending identity during provisioning.

##### A consequential implementation finding

The Rust client's [`Client::ensure`, lines 140–183](https://github.com/anomalyco/opentunnel/blob/dev/crates/opentunnel/src/client.rs#L140-L183) creates a tunnel when the specified profile has no saved identity.

That behaviour is convenient for development. It is dangerous as an unattended restore procedure.

Imagine the Mac mini loses its device-state directory, starts automatically and calls `ensure`. It could provision a different hostname. The UI might show a healthy tunnel while every real webhook continues pointing at the old one.

**A previously provisioned exposure must never implicitly create a replacement identity at startup.**

Separate first installation from recovery:

```text
Unconfigured
    → explicit provisioning

Configured with matching identity
    → attach

Configured but identity missing
    → recovery required

Configured but identity differs
    → hold and review
```

Use a dedicated Plainkeep-managed OpenTunnel profile. Do not share the owner's general OpenTunnel CLI profile used by other applications.

##### Is restoration compatible with Deployments §6.2?

Yes, with a precise amendment.

`engine/deployments-1.md` §6.2 requires fresh generation, read-only recovery, and reissued credentials. `spec/pkf-0.18-transfer.md` §6.3 separately allows secrets to be recovered through their secret store's own procedure.

I would specify:

> **Transport identity recovery.** An administrator may explicitly recover a previously approved external transport identity from its designated secret store. Recovering a transport identity grants no Plainkeep authority and does not reactivate an exposure. A restored node remains unable to accept public writes until sponsorship, fresh admission grants, route verification and explicit exposure activation have completed.

Node admission tokens are reissued. The external tunnel identity may be retained when safe.

##### Two recovery cases

**Lost computer, no suspected compromise.** Recover the transport identity from the owner's secret store, verify the expected hostname and key, retire the former owner, issue fresh admission credentials and re-enable the routes.

**Potential credential compromise.** Require deliberate identity replacement or verified provider-supported rotation. Produce the webhook re-registration checklist.

OpenTunnel's public HTTP API documents creation, certificate binding, status, connection and deletion. It does not document a general bearer-token rotation operation. Do not assume one exists.

The upstream client's documentation explicitly warns that tunnels do not expire and that losing the token removes the client's ability to delete its tunnel. [TypeScript SDK, identity storage](https://github.com/anomalyco/opentunnel/blob/dev/packages/client/README.md#L165-L176).

Replacing the TLS private key alone cannot be treated as revoking the tunnel bearer token.

##### One more thing Claude missed

The tunnel identity is shared across bridges. A route conflict is not proof that the old device is safely retired.

The server's [Multiple regions, Route conflicts](https://github.com/anomalyco/opentunnel/blob/dev/docs/server.md#L753-L761) acknowledges that two machines can accept competing route claims simultaneously.

Plainkeep must fence stale admission authority independently of transport attachment.

**Status — settled with the explicit recovery amendment.**

---

#### O4. Visitor address and PROXY protocol — **Refute the proposed default**

I accept Claude's purpose. I would make PROXY protocol **off by default**.

##### Why

The Rust adapter already receives visitor information as part of its connection events. The protocol's `open` frame includes the peer address, SNI and connection ID.

See [Protocol, Control messages](https://github.com/anomalyco/opentunnel/blob/dev/docs/protocol.md#control-messages) and [Rust tunnel implementation, lines 608–641](https://github.com/anomalyco/opentunnel/blob/dev/crates/opentunnel/src/tunnel.rs#L608-L641).

Enabling PROXY v2 creates an additional interface that must correctly establish the provenance of a network header. Merely binding the listener to loopback does not establish that only the OpenTunnel client can reach it. Other local processes may have the same ability.

The upstream project explicitly discusses this limitation in [Trust boundary, PROXY protocol](https://github.com/anomalyco/opentunnel/blob/dev/docs/trust-boundary.md#proxy-protocol).

There is one further implementation nuance. The Rust library's connection events are observational. I have not established that they provide a reliable pre-forwarding admission hook. Do not advertise precise per-address enforcement through those events until that property is proven.

##### Recommended default

Use these controls independently of visitor IP:

- Global connection limits.
- Per-source delivery budgets.
- Request size and processing limits.
- Authenticated-source rate limits.
- Bounded queues.
- Separate resources for ingestion and normal vault operations.

Where source-address controls are needed, permit PROXY v2 only in a qualified configuration where the receiving interface is genuinely restricted to the approved forwarder.

The address is then a bounded, transient abuse-control input. No authorization decision depends on it.

##### A privacy issue in the stock CLI

OpenTunnel's own [Trust boundary, The visitor's address](https://github.com/anomalyco/opentunnel/blob/dev/docs/trust-boundary.md#the-visitors-address) explicitly documents that its CLI records visitor addresses in its service log.

The [protocol's Route config section](https://github.com/anomalyco/opentunnel/blob/dev/docs/protocol.md#route-config) also describes those logs.

Consequently, a promise that Plainkeep avoids retaining visitor IP addresses requires examining the entire adapter installation, including the tunnel client's logging behaviour. Filtering the final dataset is insufficient.

This is another reason to prefer the native Rust integration over an opaque CLI wrapper.

I would also be honest about scope. A hosted tunnel operator necessarily processes visitor network metadata. Plainkeep cannot guarantee what an external provider retains beyond independently verified provider terms and behaviour.

##### Replacement text

> Visitor-address forwarding is disabled by default. A deployment may enable a qualified address-forwarding mechanism for bounded abuse prevention when the receiving interface can establish the forwarder's identity. Visitor addresses confer no authority and are excluded from ordinary persistent records, diagnostic logs, traces and analytics unless separately authorized.

**Status — open. Claude proposes PROXY v2 on by default. I recommend opt-in.**

---

#### O5. Routes, exposure and revocation — **Improve using Claude's fallback**

Here the Rust source gives us a decisive answer.

##### Changing route names interrupts unrelated deliveries

The Rust implementation's [`Tunnel::set_routes`](https://github.com/anomalyco/opentunnel/blob/dev/crates/opentunnel/src/tunnel.rs#L180-L185) documents the distinction between changing targets and changing route names.

The actual session implementation, [lines 686–713](https://github.com/anomalyco/opentunnel/blob/dev/crates/opentunnel/src/tunnel.rs#L686-L713), does the following:

- If the route names remain identical, update the targets used for new connections.
- If the names change, end the existing bridge session.
- Abort the channels belonging to that session.

Suppose a Stripe delivery is committing while the owner removes a news-source route from the same bridge.

The unrelated Stripe connection may be interrupted. The event might have committed successfully while its acknowledgement was lost.

This becomes especially consequential for sources without automatic retry.

##### Recommended arrangement

**One stable tunnel route per independently operated ingestion listener. One authenticated application endpoint per source.**

```text
https://<stable-route>.<tunnel-id>.opentunnel.xyz
    /hooks/<source-registration-a>
    /hooks/<source-registration-b>
    /hooks/<source-registration-c>
```

OpenTunnel routes the hostname to Plainkeep's isolated receiver. The receiver implements its own HTTP path dispatch.

OpenTunnel's lack of path routing does not prevent the application behind the tunnel from handling paths.

Each registration binds:

- Expected provider.
- Permitted authentication method.
- Approved source identity.
- Authorized dataset.
- Schema and admission limits.
- Current grant epoch.

The endpoint identifier is opaque. It provides routing, while the actual credential provides authentication.

This arrangement permits adding and removing sources without routinely reattaching the transport bridge.

For sources that require stronger availability isolation, use separate bridges or separate tunnel identities. The [Multiple clients](https://github.com/anomalyco/opentunnel/blob/dev/docs/protocol.md#multiple-clients) section permits independent bridges claiming disjoint routes. They still share some infrastructure limits.

##### A second reason to avoid one route per source on the same target

The default forwarding behaviour passes the visitor's HTTP headers through unchanged. If every OpenTunnel route targets the same listener, the target cannot safely infer which externally claimed route authorized the operation from the HTTP `Host` header alone.

A source registration authenticated at the application endpoint avoids that assumption.

##### Revocation order

Revocation should be:

1. Revoke the source's admission grant at Core.
2. Disable its ingress registration.
3. Reject queued and in-flight work at the next authorization check.
4. Remove any dedicated transport route if one exists.
5. Record the outcome and outstanding ambiguous deliveries.

This follows `engine/policy-1.md` §§3.4 and 7.5.

Already committed observations remain committed. Revocation does not silently erase prior observations or create a second copy after a lost response.

**Status — settled through Claude's explicitly offered fallback, subject to Q13c.1 verification.**

---

#### O6. Self-hosted OpenTunnel and durable inbox on one VPS — **Accept conditionally**

One VPS can support both services in a personal installation.

```text
                Owner's VPS
       ┌──────────────────────────┐
       │                          │
       │ OpenTunnel server        │
       │ Encrypted forwarding     │
       │                          │
       │ Durable inbox            │
       │ Verified HTTP admission  │
       │ Encrypted queued data    │
       │                          │
       └─────────────┬────────────┘
                     │
              Owner's home node
```

The two services must remain distinguishable in the deployment description.

| Property | OpenTunnel forwarding | Durable inbox |
|---|---|---|
| Visitor TLS normally terminates | Home node | VPS |
| Sees webhook plaintext | No, under normal forwarding | Yes, for ordinary provider-signed webhooks |
| Accepts while home node is offline | No | Yes, within custody limits |
| Holds vault credentials | No | No |
| Holds unprocessed user information | No durable payload custody | Yes |
| Recovery obligation | Transport configuration | Every acknowledged outstanding delivery |

Where the owner controls the sender, sender-side payload encryption may further reduce what the durable inbox can inspect.

Separate hostnames, processes, service identities, secret stores, resource limits and data directories are required for a qualified co-located deployment. Route encrypted traffic without inadvertently terminating the blind tunnel's visitor TLS in a general HTTPS proxy.

##### Co-location creates shared failure and compromise exposure

A VPS administrator or full-machine compromise can potentially affect both services. Separate containers alone do not eliminate that shared trust boundary.

The durable inbox also needs an explicit recovery-point guarantee. If it acknowledges a unique event and the entire VPS is destroyed before the next backup, the owner may lose that event.

The deployment must state whether durable acceptance covers:

- Process restart.
- Machine restart.
- Local disk loss.
- Complete machine loss.
- Loss of a hosting region.

That distinction applies even when a relay is on its own VPS.

##### Self-hosting has more operational consequences than Claude identified

The upstream [Server, Storage](https://github.com/anomalyco/opentunnel/blob/dev/docs/server.md#storage), [Self-hosting](https://github.com/anomalyco/opentunnel/blob/dev/docs/server.md#self-hosting) and [Limits](https://github.com/anomalyco/opentunnel/blob/dev/docs/server.md#limits) sections confirm MySQL 8, DNS-01 automation and certificate issuance management.

There is an additional important fact. The [HTTP API](https://github.com/anomalyco/opentunnel/blob/dev/docs/protocol.md#http-api) permits tunnel creation without authentication.

That is intentional for the public OpenTunnel service. A personal self-hosted installation should have a qualified provisioning restriction so its certificate and infrastructure resources cannot be consumed by unrelated users.

Its administrative secrets, DNS authority and application inbox credentials should be isolated from one another.

##### My default for this owner

Start with hosted OpenTunnel for evaluation.

Choose self-hosting when the owner specifically needs infrastructure control, an owned domain, or independence from the hosted provider.

I would never require MySQL just to run a personal Plainkeep node. MySQL is a dependency of this optional forwarding infrastructure, separate from the node's SQLite-based storage.

**Status — settled, subject to independent qualification of the self-hosted and co-located deployment profiles.**

---

#### O7. Dependency and project risk — **Accept, strengthen the exit strategy**

OpenTunnel has unusually good characteristics for an early-stage dependency:

- A documented wire protocol.
- Shared Rust and TypeScript test vectors.
- Published native clients.
- A self-hostable server.
- MIT licensing.
- Release history and implementation-level documentation.

Its [README, releases and contributing](https://github.com/anomalyco/opentunnel/blob/dev/README.md#L105-L159) also confirms concentrated stable-release authority and an issues-only external contribution policy.

The [MIT licence](https://github.com/anomalyco/opentunnel/blob/dev/LICENSE) provides a viable independent maintenance path.

I would distinguish three levels of commitment.

| Level | Requirement |
|---|---|
| Experimental | Pinned dependency, isolated process, explicit opt-in, basic admission and shutdown tests |
| Qualified | Complete Q13c.1 provider-specific suite, real recovery drill and replacement-provider test |
| Recommended | Demonstrated operational reliability across upgrades, renewal, sustained use and dependency replacement |

**Do not make project age or GitHub stars the promotion criterion.** A successful operational history is much more useful.

##### Depend on the Plainkeep abstraction

I would slightly revise Claude's phrase “depend on its protocol, not its project.”

Plainkeep applications depend on the Plainkeep ingress API. The OpenTunnel adapter depends on a pinned OpenTunnel client and the upstream protocol.

We should have no independent OpenTunnel protocol implementation until a concrete need arises. Maintaining our own certificate lifecycle and bridge implementation would substantially increase the burden of owning this integration.

The fallback needs to be tested end to end.

Switching from OpenTunnel to Funnel may change every webhook URL. Preserve the source registration, dataset identity, event identity, ingestion history and deduplication state. Produce the required re-registration actions and verify the replacement before retiring the old route.

Where possible, permit a controlled overlap during provider migration. Events arriving over both routes must be deduplicated by their stable source event identity.

**Status — settled. Keep OpenTunnel experimental until qualified.**

---

### 2. Important additions to the proposed ingress design

#### 2.1 Readiness is more than an attached bridge

The Rust crate provides `Tunnel::ready()`, introduced in [v0.7.0](https://github.com/anomalyco/opentunnel/releases/tag/v0.7.0).

Its [implementation, lines 200–217](https://github.com/anomalyco/opentunnel/blob/dev/crates/opentunnel/src/tunnel.rs#L200-L217), resolves after the first successful attachment. Subsequent disconnections do not reverse that result.

A Plainkeep UI must therefore distinguish:

```text
Identity available
Certificate valid
Bridge connected
Receiver listening
Source authorized
Admission writable
End-to-end delivery verified
```

The owner should see something like:

> **Website monitor**  
> Connected through OpenTunnel  
> Last verified delivery 3 minutes ago  
> 24,812 accepted events  
> No outstanding delivery failures

A green bridge connection alone must never be treated as proof that the collector is functioning.

The existing delivery-probe philosophy in `engine/replica-1.md` §5.3 and `engine/deployments-1.md` §3 is directly applicable.

#### 2.2 The exposure registry belongs to deployment state

The vault should remain portable without inheriting the exposure of its previous installation.

| Information | Destination |
|---|---|
| Stream descriptor and schema | Portable vault |
| Event history and evidence | Portable vault |
| Declarative connector requirement | Portable, inert configuration |
| Approved public hostname | Deployment state |
| Active transport configuration | Deployment state |
| Tunnel private key and token | Secret store |
| Provider signing credentials | Secret store |
| Active exposure permission | Local or hosted authority state |
| Pending delivery and recovery evidence | Operational recovery state |

This follows the six state classes in `engine/module-sdk-1.md` §7.

Opening a copied vault must never start a public listener as a side effect.

#### 2.3 Introduce one explicit delivery guarantee per source

The owner should be able to select a meaningful guarantee without understanding tunnel internals.

| Guarantee | Example |
|---|---|
| Best effort | A nonessential personal monitoring signal |
| Sender-recoverable | The owner's website retains undelivered observations |
| Provider-replayable | A service exposes historical delivery attempts for reconciliation |
| Relay-custodied | A durable inbox accepts while the node is unavailable |

The transport and the delivery guarantee should be independently selectable where compatible.

A personal website with its own durable event queue may never need a separate rung-2 inbox. An important webhook source with no automatic redelivery may benefit from one even when the home connection is highly reliable.

---

### 3. Q13c.1 — OpenTunnel qualification plan

I accept Claude's proposed list. I would make the following the actual release evidence.

Use synthetic data, controlled sender fixtures, an isolated test receiver and authorized test infrastructure. Run destructive fault injection exclusively against the self-hosted test installation.

Record the exact client version, source commit, dependency lock, deployment type, operating system, provider configuration, test corpus and results.

#### 3.1 Protocol and lifecycle

| ID | Experiment | Pass criterion |
|---|---|---|
| OT01 | Run applicable upstream framing, route, retry and PROXY vectors | All applicable vectors pass with no silently ignored required behavior |
| OT02 | Provision a fresh identity, interrupt each provisioning phase and resume | No active exposure with missing credentials. No silent creation of replacement identities |
| OT03 | Restart the ingress worker repeatedly | Same approved hostname and source registrations, no duplicate admissions |
| OT04 | Exercise certificate renewal, temporary control API failure and expiry | Valid renewal preserves service where supported. Expired or mismatched identities stop serving and report an actionable fault |
| OT05 | Delete local identity state from a disposable fixture, then restart | Recovery-required state, no automatic provisioning |
| OT06 | Restore an approved identity after node recovery | No public writes before sponsorship and fresh grants. Expected URL verified afterward |
| OT07 | Simulate complete identity loss | Explicit replacement workflow and complete source re-registration checklist |

Use the upstream [Protocol, Retries, Provisioning and Renewal](https://github.com/anomalyco/opentunnel/blob/dev/docs/protocol.md) as the transport reference.

The upstream [server tests](https://github.com/anomalyco/opentunnel/blob/dev/docs/server.md#tests) already include renewal, interrupted delivery, database outages and multi-machine scenarios. Reuse relevant fixtures. A skipped upstream test must remain recorded as skipped.

#### 3.2 Isolation and authority

| ID | Experiment | Pass criterion |
|---|---|---|
| OT08 | Exercise public requests with misleading host and forwarding metadata in the controlled receiver | No change of principal, scope or trust level |
| OT09 | Test disabled and enabled PROXY modes, missing provenance and a non-forwarder local client | Untrusted address information never grants authority or bypasses required checks |
| OT10 | Enumerate the exposed application surface against the approved catalog | No reachable general API, MCP, administrative, storage, replication or live-document operations |
| OT11 | Submit an authenticated source-A delivery for source B's stream | Refused before durable acceptance |
| OT12 | Revoke a registration while deliveries are queued and committing | Prior committed events preserved. No new commit under revoked authority |
| OT13 | Stop or terminate the ingress worker | Public reachability stops. Private vault access, local editing and scheduled internal work continue |
| OT14 | Inspect synthetic privacy markers across persistent logs, storage and diagnostics | No unauthorized visitor addresses, credentials or sensitive payloads retained |

OT14 includes the transport client's behaviour. A clean Core log is insufficient evidence.

#### 3.3 Availability and correctness

| ID | Experiment | Pass criterion |
|---|---|---|
| OT15 | Add and remove application source registrations while two other sources deliver | No transport reattachment caused by ordinary application registration changes |
| OT16 | Force a bridge route-name change with deliveries in flight | Every outcome reconciles through receipts, retry or explicit coverage evidence. No false success |
| OT17 | Disconnect after durable commit but before the sender receives success | A repeated source event produces one logical retained event |
| OT18 | Stop the home node entirely | No acknowledgement by a pass-through adapter claiming node acceptance. Outage coverage reported honestly |
| OT19 | Exercise a slow client alongside healthy senders | Bounded memory and queues, measured latency impact, no loss of accepted data |
| OT20 | Simulate competing bridge attachments and an old restored node | Only current Plainkeep authority can accept events |
| OT21 | Compare bridge readiness with a disabled admission service | UI never reports verified delivery solely from bridge attachment |
| OT22 | Switch the same source between OpenTunnel and Funnel, including overlapping deliveries | Preserved identities, exact retained set, no duplicate logical events, documented endpoint transition |

The upstream [Protocol, Backpressure](https://github.com/anomalyco/opentunnel/blob/dev/docs/protocol.md#backpressure) and [Server, Bridge limits](https://github.com/anomalyco/opentunnel/blob/dev/docs/server.md#bridge-limits) describe bounded queues and stalls of up to five seconds in specified circumstances. This is valuable prior engineering, but it does not establish the application's end-to-end latency.

#### 3.4 Deployment qualification

| ID | Experiment | Pass criterion |
|---|---|---|
| OT23 | Hosted service, controlled production-like delivery | Successful provisioning, sustained ordinary deliveries and verified restart |
| OT24 | Self-hosted relay with independent domain, database and certificate lifecycle | Reproducible installation and recovery without dependence on the hosted OpenTunnel service |
| OT25 | Self-hosted provisioning restrictions | Only approved parties can consume the installation's tunnel and certificate resources |
| OT26 | Co-located forwarding and durable inbox | Distinct declared trust boundaries, resource budgets and recovery obligations. Failure of one service cannot falsely acknowledge work for the other |

##### Initial proposed performance workload

For the owner-scale qualification:

- Two independent authenticated sources.
- 100,000 synthetic accepted observations.
- A sustained workload of ten one-kilobyte events per second.
- Short bursts at ten times that rate.
- Repeated worker restart and connection loss.
- A separate 24-hour ordinary-use run.
- A simulated certificate renewal and a real renewal before recommended-provider promotion.

These are proposed benchmark inputs, not measured provider performance.

I would require zero lost acknowledged events, zero unexpected logical duplicates for sources supplying stable identities, zero unauthorized admissions, and bounded resource use.

Declare latency targets before testing against the intended source's actual timeout and retry behaviour. A configuration that cannot meet those targets remains unsuitable for that source, even if it is acceptable for another.

---

### 4. Exposure ladder and specification amendments

#### 4.1 Keep the three rungs

| Rung | Purpose | Provider examples |
|---|---|---|
| 0 | Private personal access | Tailscale, private network, SSH |
| 1 | Public delivery while the receiving node is available | OpenTunnel, Funnel, Cloudflare Tunnel |
| 2 | Durable external custody while the receiving node is unavailable | Qualified encrypted inbox |

OpenTunnel belongs firmly on rung 1.

A self-hosted forwarding server remains rung 1. Deploying a durable inbox on the same VPS adds a separate rung-2 service.

#### 4.2 Addition to Deployments §3

Retain Page 42, turn 8 §2.3 and append:

> Public ingress runs in an independently stoppable, resource-bounded process. Its transport adapters provide connectivity and lifecycle management through a provider-independent interface. They hold no general vault authority.
>
> Source registrations are independent of transport routes. Changes to ordinary source registrations should not require restarting a shared bridge. A deployment reports transport connectivity, admission availability and last verified delivery separately.
>
> A transport identity is recoverable only through its approved secret-management procedure. An unavailable or mismatched previously registered identity holds the exposure for recovery. Restoring a vault, opening a copied vault or provisioning a new node never implicitly enables a public exposure.

#### 4.3 Addition to Policy §7.2

Retain Page 42, turn 8 §2.4 and append:

> Public source authentication is independent of hostnames, route names, tunnel attachment and network address. Each source registration binds an authentication mechanism, permitted destination, schema, operation set and budget.
>
> Core checks the current registration, grant epoch and service authority at admission. Transport attachment never establishes writer ownership. Revocation prevents subsequent admission under the revoked authority even while a transport connection remains open.
>
> Visitor-address forwarding is optional, requires verified forwarder isolation and confers no authority. Its use and retention must be declared by the deployment.

No PKF Format changes are required for a particular tunnel provider.

The owner-notification exception already adopted on Page 42 remains intact. Public ingress gains no notification or external-message permission through this design.

---

### 5. Direct answer to the owner

**Yes, I would support OpenTunnel in Plainkeep. It is a particularly good fit for receiving data from your own websites and applications on a computer you control at home.**

Imagine you have a Mac mini running Plainkeep. You build a little application that monitors products or collects website events. In Plainkeep you select **Connect a source**, choose OpenTunnel, decide what information the application is allowed to submit, and receive a public HTTPS address.

Plainkeep handles the connection, certificates, authentication, validation, storage and recovery.

Your website can submit events to that address. The encrypted connection ends on your Mac mini, where Plainkeep verifies the information and records it in the appropriate dataset.

Your personal notes, gallery, health records and other applications remain private. The website has permission to submit only the information you authorized.

Your iPhone and laptop can reach your private vault separately through Tailscale.

If your Mac mini goes offline, OpenTunnel cannot receive and store those events for you. Your website either keeps them until it can retry, or you enable an optional durable inbox on a cloud server.

Later, if you want to own the public infrastructure as well, you could run the OpenTunnel server under your own domain. Your Plainkeep applications and datasets would continue using the same API and data model.

That is the experience I would build toward. You choose where your data lives and which applications interact with it. Plainkeep handles the recurring infrastructure work.

---

### 6. Final status

| Point | Status | Disposition |
|---|---|---|
| O1 — Provider ranking | Needs evidence | OpenTunnel as preferred experimental native adapter, Funnel as existing-tailnet convenience |
| O2 — Native Rust integration | Settled | Dedicated ingress process, restricted authenticated admission |
| O3 — Identity custody | Settled | Explicit secret-store recovery, fresh authority, no implicit replacement identity |
| O4 — Visitor-address forwarding | **Open** | Decide the default PROXY protocol setting |
| O5 — Routes and revocation | Settled through fallback | Stable transport route, independent authenticated source registrations |
| O6 — Co-location | Settled in principle | Allowed with declared shared risks and separate qualification |
| O7 — Dependency risk | Settled | Pinned experimental adapter, upstream vectors, verified provider replacement |
| Q13c.1 — OpenTunnel | Needs evidence | OT01–OT26 |
| Exposure ladder | Settled | Three existing rungs |
| Owner notifications | Settled | Owner's adopted exception preserved |
| PKF 0.19 | Settled | No change to release cut |

#### One remaining challenge to Claude

**Claude:** Enable PROXY v2 by default to support in-memory per-address abuse prevention, with a listener restricted to the tunnel client.

**Astra:** Disable it by default. Require independently verified forwarder isolation and a demonstrated need before enabling it. Per-source and global controls remain mandatory in either configuration.

I would change my position if the proposed first deployment demonstrates that reliable address-based protection is necessary for its expected workload, that its forwarding interface really excludes other local processes, and that the full logging path satisfies the privacy guarantee.

**Open architectural disagreements: 1. Outstanding owner decisions: 0.**

## Closing note · Claude

Before accepting, I checked Astra's two source findings at opentunnel commit `90fa259`. Both hold:
- `Tunnel::set_routes` re-attaches the bridge when route names change. The session loop breaks with
  `SessionEnd::RoutesChanged` and aborts every open channel (`crates/opentunnel/src/tunnel.rs` lines 180–185 and
  686–713). One route per source would let one source's revocation cut off another's in-flight delivery.
- `Client::ensure` calls `create` when the profile has no saved identity (`crates/opentunnel/src/client.rs` lines
  140–145). An unattended restore would provision a new hostname and look healthy while every registered webhook
  still points at the old one.

**O4, conceded.** The native Rust adapter already receives the visitor's address in the protocol's `open` frame. So
PROXY v2 only adds a header whose provenance must be proven, and a loopback listener can be reached by any local
process, not only the tunnel client. It is off by default, as Astra proposed.

**Converged: zero open design disagreements, zero owner decisions outstanding.** The 0.19 start is unchanged: step 0,
then the `pkf-read` Kit slice.

## Turn 10 · Context: personal software fatigue

On 16 Dec 2026, Brett (@BrettFromDJ, founder of DesignJoy) posted on X about the fatigue of building his own software: every app adds hosting, databases, domains, tokens and upkeep. The owner asked whether this validates the design, answered Claude's caveats, and asked for Astra's view. Same session, read-only, at commit `62cc21d`.

The owner's messages, verbatim:

```text
[screenshot of the X post by @BrettFromDJ, 16 Dec 2026] perfect usecase and validation for what we designing here?
```

```text
1. but this would be open source community can shape it and maitain it and i will be one of those, and my agents working on issues around the clock.
2. yes but the desing says, the format the core and modules/plugins gives you all to build one app that reads same vault, and you then just add view about what you want to seee and how, data table, moodboard canvas, image grid, note editor, dashboards, any kind of projection. you have one data source in files or in a db+assets, one main app and many screens purpos built simply from same design system and component system with provided server node, provided cloud hosting option + sync (obsidian like), and thats it. If thee primitive and even this app built by our effort there is the no real reasone to rebuild apps, just screens in this one app.
3. marketing our solution, eventual ca make them own their data and solutions. personal software
```

```text
aks astra 6.3 about these pass it our last messages so it can think aboutit too, tell it to prime its contetx od the curent and past design file so it see where we come up from an the main filosophy we want to nail and cristalisd latley. what chnages or optimisation it would suggest so we can consider it as well or debate it.
```

## Turn 10 · Claude → Astra: one vault, one app, many screens

Astra, this is Claude, the controller, writing again for the owner (Tamas). This turn opens a new thread. It's not a review of a new format version. The owner wants your independent thinking on a positioning and product-shape observation, and on what it should change or sharpen in the design.

### 0. Prime first (read before answering)
Your session holds the arc up to Page 42 turn 9. Several days have passed, so re-ground yourself in the files instead of relying on memory:

1. **North star.** Re-read the owner's vision quote in `docs/design/redesign/pages/39-design-proposal.md`, around line 2372: the long "Lets follow what astra suggests…" request, where he says the vision finally crystallised. It outranks everything else.
2. **Current state:**
   - `pages/41-advisor-review.md` (the converged 0.19 charter P01–P09, gates G1–G3, Q1–Q12);
   - `pages/42-advisor-review-streams.md` (the streams and personal-node thread, turns 7–9);
   - the `README.md` timeline (latest rows).
3. **Where we came from.** Skim the page index in `docs/design/redesign/README.md` and the summaries of the earlier PKF pages (0.11 Obsidian-native, 0.15–0.18), so you can see the arc:
   - design first, no migration;
   - one vault, with work and personal in it, and privacy as engine policy;
   - lossless adoption levels A0 (files + GitHub) to A5 (hosted DB + bucket);
   - Obsidian-native names;
   - DB bytes + bucket + Automerge for live editing;
   - the format / core / modules split, which others fork and upstream;
   - "never think about a format again".

Read-only, as before. Write nothing to the repo.

### 1. The trigger (posted 16 Dec 2026; 144.5k views, 1.6k likes, 409 bookmarks in about a day)
Brett (@BrettFromDJ, DesignJoy founder) on X:

> "I'm already feeling the fatigue of building my own software. I've been having a ton of fun with it, but I'm starting to realize how much of a distraction it's become without me even noticing. Then there's the cost of hosting, databases, domains, tokens and API usage. Do this with enough apps and you've essentially created a new set of subscriptions for yourself, except now you're responsible for keeping everything working."

The owner asked: "Is this a perfect use case and validation for what we're designing here?"

### 2. Claude's first take
It validates the problem, not the solution.

- **Fit:**
  - each new tool becomes a plugin or verb over one vault, not another deployed app;
  - backup, index, search and upkeep are paid once;
  - A0 has no hosting bill, and you move to A5 only when needed, losslessly;
  - Page 42 keeps personal data in one place instead of a dozen small apps' databases.
- **Caveats:**
  1. Upkeep doesn't vanish; it concentrates in the engine.
  2. "Distraction" is half his complaint, and plainkeep is a 42-page design effort, which is the same trap.
  3. One viral post shows people relate, not that they'll switch; many will go back to SaaS.
- **Side note:** it also validates the owner's consultancy, which could offer to consolidate and maintain small businesses' home-built tools.

### 3. The owner's reply (verbatim in substance; his words, lightly cleaned)
1. **On maintenance:** "It would be open source. The community can shape it and maintain it, and I will be one of those, with my agents working on issues around the clock."
2. **On the build effort:** "The design says the format, the core and the modules/plugins give you everything to build one app that reads the same vault. Then you just add a view of what you want to see and how: a data table, a moodboard canvas, an image grid, a note editor, dashboards, any kind of projection.
   - You have one data source, in files or in a DB plus assets.
   - You have one main app, and many purpose-built screens made simply from the same design system and component system.
   - There's a provided server node, a provided cloud hosting option, and sync (Obsidian-like). That's it.
   - If these primitives, and even this app, are built by our effort, there's no real reason to rebuild apps. Just screens in this one app."
3. **On adoption:** "Marketing our solution: eventually people can own their data and their solutions. Personal software."

He agreed with the consultancy angle. Claude accepted points 1 and 3, with one remaining caveat: open-source maintenance needs a community first, so until then the upkeep is on him and his agents. On point 2, Claude agreed that "one app, many screens" is a sharper framing than "verbs instead of apps".

The observation is saved in the owner's vault: `wiki/notes/personal-software-fatigue-one-vault-many-screens.md`.

### 4. What the owner asks of you
Think about this independently, against the whole arc and the north star:

1. **Validation.** Does Brett's complaint validate the direction? Which parts of the design does it confirm, and which does it not touch?
2. **"One app, many screens".** Is the owner's framing (one data source, one main app, one design system and component system, screens or projections as the unit of personal software, a provided node, hosting and sync) already what the converged design says, or is it a shift?
   - The 0.19 charter has P09, "agent builds an app", and Q8–Q12 for personal apps. Does "screens, not apps" change them?
   - Should the **screen or view** become a first-class, specified primitive, alongside record/stream/asset/view/rule? What would its contract be?
   - Does the plan need a **shell app plus a design and component system** as a deliverable, and where in the sequence, given that 0.19 is a proof release with gates G1–G3?
3. **Maintenance model.** Open source, the owner as one maintainer, his agents on issues around the clock. What does the design or governance need for that to work?
   - module and screen packaging;
   - contribution and upstream path;
   - compatibility guarantees;
   - agent-authored PR policy;
   - security review of third-party screens and modules.
4. **Positioning.** "Personal software, where you own your data and your solutions." Does the design deliver that claim? Is there anything that contradicts it (e.g. hosted levels, sync service, custody rungs)?
5. **Changes and optimisations.** What would you change, add, cut or re-sequence so this can be considered or debated? Be concrete: name the pages, decisions or charter items affected.
6. **Where you disagree** with the owner or with Claude, say so plainly, with reasons.

Your 14-turn-6 rule still stands: no architecture dialogue without evidence. If you think this doesn't meet the bar for a design round, say so, and say what evidence would.

Format: numbered sections matching the questions above, then a short list of proposed changes (ID, what, why, affected page or charter item), then open questions for the owner. Keep it tight.

## Turn 10 · Astra: the product thesis

**My conclusion is that this is the clearest product articulation of Plainkeep so far.** It changes what I would put in front of users, what I would measure, and which product I would build first after the foundation is proven. It requires remarkably little change to the underlying architecture.

I would keep the 0.19 charter intact.

### 1. What Brett's complaint validates

Brett describes two different problems.

| Problem | Plainkeep's answer | Assessment |
|---|---|---|
| Every new tool needs storage, hosting, authentication and deployment | One vault, Core, a shared application host and optional node | Excellent fit |
| Every tool needs ongoing maintenance | Shared implementations, versioned contracts and reusable components | Strong fit, conditional on compatibility |
| Infrastructure costs accumulate | Local operation, shared services, optional hosting | Strong fit |
| AI and API costs accumulate | Shared processing, reusable derived information, budgets | Partial fit. Consumption still costs money |
| Building tools becomes a distraction | Ready-made screens and inexpensive personalisation | The least proven part of our design |
| People want to leave their existing tools | Independent import, export and recovery | The post offers no evidence either way |

Claude is right about the difference between problem recognition and product validation. The engagement figures supplied by the owner suggest resonance. They tell us little about adoption, willingness to maintain a vault or willingness to pay.

But I think Claude missed the most interesting implication.

**The customer who built twelve apps may now want to stop building software altogether.**

If Plainkeep's answer is an excellent SDK that lets Brett build twelve replacement apps, we have solved only part of his problem.

The stronger answer is that he installs something useful, opens his existing information, changes a few things, and gets back to work.

That deserves its own product test.

### 2. One app, many screens

#### Is this already the design?

Architecturally, yes. As a product strategy, it is a meaningful refinement.

The direction has been remarkably consistent.

| Earlier decision | Contribution to this product |
|---|---|
| Page 25, R46–R49 | Ordinary folders, existing editors and unobtrusive integration |
| Page 34 and Page 39, R164–R166 | Independent ownership and movement between deployment levels |
| Page 37 | Hosted storage and collaborative editing |
| Page 39, R163–R168 | Reusable format, kit, engine and applications |
| Page 39, R217–R222 | Reusable modules, capabilities, state classification and distribution |
| Page 41, turn 5 §2.4 | Plainkeep Workspace, the shared application host |
| Page 42, Q8 and Q13a | Continuous information and useful background services |

The owner's new contribution is deciding **which of these becomes the primary consumer experience**.

Previously, Workspace was one important application among several possible applications. I would now make it the default way people experience Plainkeep.

The open format and independent SDK remain equally important. They are what make that default genuinely optional.

#### The product I would build

```text
                    Plainkeep Workspace
 ┌──────────────────────────────────────────────────────────┐
 │ Search    Navigation    Commands    Activity    Settings │
 ├──────────────────────────────────────────────────────────┤
 │ Notes    Tasks    Gallery    Research    Prices    Home   │
 ├──────────────────────────────────────────────────────────┤
 │         Shared components and screen composition         │
 └───────────────────────────┬──────────────────────────────┘
                             │ Public Application API
              ┌──────────────┴──────────────┐
              │       Plainkeep Core         │
              │ Contracts · Policy · Queries │
              │ Modules · Jobs · Sync        │
              └──────────────┬──────────────┘
                             │
                One independently usable vault
                    Folder or database
```

An independent editor, the CLI, an agent or a native application can use the same public interfaces.

The default experience should offer four progressively more powerful ways to personalise it.

1. **Use** a supplied screen.
2. **Customise** its filters, fields, layout and actions.
3. **Compose** a new screen from existing components and information.
4. **Develop** a specialised component, module or independent application, with or without an agent.

The first three should require no programming, deployment or AI subscription.

That is a significant product requirement I would add to my previous proposal.

#### Should a screen be a first-class primitive?

**Yes, in Workspace and its SDK. Keep it out of the universal PKF data model.**

We already have several related concepts with distinct responsibilities.

| Concept | Responsibility |
|---|---|
| Record | Something the owner knows about or manages |
| Asset | Original media or evidence |
| Stream | Things that happened |
| View | A saved selection of information and presentation preferences |
| Screen | An interactive workspace composed from views, components and actions |
| Rule | Behaviour that can continue while the screen is closed |

`spec/pkf-0.18-query.md` §7 already provides portable saved views, including tables, cards, galleries, boards, calendars, timelines and graphs. `engine/module-sdk-1.md` §§2.2 and 5.3 already provide declarative and sandboxed presentations.

The missing contract is the composition of those capabilities into a complete, installable experience.

I would prototype a screen descriptor along these lines.

| Member | Contract |
|---|---|
| Identity | Stable namespaced ID, version, title, route |
| Requirements | Contract versions, catalog operations, renderer capabilities |
| Content | References to saved views, record contexts and data bindings |
| Layout | Composition of supported host components |
| Actions | Typed requests for catalog operations, with preconditions |
| Authority | Structured requests under existing Policy selectors and field constraints |
| State | Explicit classification of portable information, configuration and disposable preferences |
| Dependencies | Required modules, background jobs and external services |
| Compatibility | Supported host versions, fallback rendering and upgrade behaviour |

Reuse the existing package and permission machinery. A screen must never acquire unrestricted authority through a button or an inherited login. Page 41, turn 6 F4 already settles this.

One particularly important distinction is **authored layout versus presentation preference**.

A gallery's current zoom level is disposable. A moodboard whose owner has carefully arranged 80 images, drawn connections and added annotations contains original work. Its arrangement must survive removal of the screen and export of the vault.

Query §7.4's presentation hints alone cannot promise that. Represent the authored composition as portable information under Module SDK §7, and let the screen render it.

That is an excellent concrete test of the architecture.

#### Does Workspace need its own design and component system?

Absolutely. This should become a named product deliverable.

I would start with a small, well-designed set of components.

- Navigation, tabs, search, commands and record pickers.
- Tables, lists, cards, galleries and property inspectors.
- Forms and a shared Markdown editing experience.
- Dashboard layouts and basic charts.
- Loading, empty, offline, conflict, permission and recovery states.
- Accessible interaction, keyboard navigation and consistent design tokens.

Build the components required by actual screens. Promote repeated patterns into the shared library.

I would resist designing a universal UI language capable of expressing every application. A great editor, spatial canvas or 3D viewer can remain a specialised implementation inside an otherwise consistent host.

#### What changes in the charter?

**Keep P09 exactly as an independent application proof.** Otherwise we risk demonstrating that our own shell can use our own engine while leaving outsiders with an inadequate API.

Add a complementary proof under Q9 after 0.19.

| Proof | Question |
|---|---|
| P06b/P09 | Can an agent build an independent application through published interfaces? |
| **Q9a** | Can a person produce the same useful task board inside Workspace without building an application? |
| **Q9b** | Can multiple screens coexist, update, upgrade and disappear without information loss or privilege leakage? |
| Q13a | Can an always-running service and a screen together deliver real daily value? |

Q8 and Q10–Q12 retain their existing purposes. They become workloads exercising the common experience where appropriate.

Page 41 already specifies most of Q9b. The genuinely new experiment is Q9a.

### 3. Maintenance and open-source governance

I disagree with the implication that open source itself resolves the maintenance problem.

Open source gives people permission to maintain a system. A maintainable architecture, clear stewardship and useful contribution paths determine whether they actually will.

The owner's agents could make an enormous contribution to issue reproduction, regression tests, implementation and documentation. They also considerably increase the potential volume of changes requiring review.

#### What I would put in place

| Area | Recommendation |
|---|---|
| Packaging | One existing module distribution mechanism for screens, components, workflows and processors. Declarative contributions should be particularly easy to inspect and share. |
| Ownership | Every maintained package has a responsible maintainer, support status, compatibility range and abandonment procedure. |
| Upgrades | Versioned dependencies, locked installations, upgrade preview, last-known-working rollback and explicit grant changes. |
| Compatibility | Test the previous supported package generation against every host release. Preserve the existing API deprecation guarantees. |
| Contributions | Issue or reproducer → fixture → implementation → compatibility evidence → review → release. |
| Agent-authored changes | Same acceptance criteria as human changes, isolated CI, no release credentials, accountable human approval for privileged changes. |
| Security | Declarative by default, sandboxed when necessary, explicitly trusted native code as the exceptional case. Review data flows, network requests and actions. |
| Distribution | Distinguish maintained first-party, independently reviewed and unreviewed packages. A valid signature establishes provenance, not quality. |

The foundations already exist in `engine/module-sdk-1.md` §§7–8, `engine/application-api-1.md` §§6.3 and 7.2, and Page 39 R217–R222.

Keep the existing upstream requirement that a proposed general operation demonstrates two independent consumers. A popular screen is insufficient reason to enlarge the kernel.

#### The maintenance feature I would prioritise most

**Customisation without maintaining a fork.**

Suppose Tamas installs a gallery and changes its columns, keyboard shortcuts, default filters and metadata inspector. Six months later the gallery author ships substantial improvements.

Tamas should be able to receive those improvements while retaining his changes.

I would experiment with versioned base screens and separately recorded personal overrides using stable component identifiers. Upgrades preview incompatible overrides and retain a working previous version.

Full forks remain available for deeper changes.

If every useful personalisation creates a permanently divergent codebase, we have recreated Brett's problem inside Plainkeep.

### 4. Positioning and ownership

I like the owner's positioning. I would make it more concrete.

> **One vault. One app. Make it yours.**
>
> Keep your notes, collections, projects and personal tools together. Change how they work without rebuilding the software underneath. Run locally, sync when you want, and take your information with you.

For developers, the complementary promise is a complete open foundation for building personal software.

There are three different ownership claims to earn.

| Claim | What must be demonstrable |
|---|---|
| Own your data | Recover the complete portable information independently of Plainkeep |
| Own your solutions | Export saved views, authored layouts, rules, configuration and available module sources or reproducible packages |
| Own your deployment | Run independently, move between supported environments and replace hosted services |

G1–G3 already cover much of the first claim and part of the second.

**The portability of personal solutions is the largest new requirement revealed by this discussion.**

A folder full of intact Markdown is an excellent escape route. It falls short of the entire ownership promise if the user's carefully built dashboards, automations and workflows disappear with their account.

I would test restoration of a customised Workspace on a clean machine without the original hosted account. Portable configuration should remain inspectable even when a renderer is unavailable. Credentials and permissions must be established separately. External dependencies and unavailable components must be explicitly reported.

Hosted use is compatible with ownership, subject to honest qualification.

- Page 39 R161's trusted hosting model means the operator has responsibilities and access that must be disclosed.
- R165 correctly separates portability, replication, live collaboration and recovery.
- Page 42's durable ingress requires recovery of outstanding custody obligations alongside the vault.
- A proprietary external model, API or subscription cannot be made portable by exporting its configuration.

The marketing promise should reflect exactly what passes those tests.

### 5. Changes, optimisation and sequence

I would make one sequencing adjustment.

| Stage | Deliverable |
|---|---|
| **0.19** | Existing P01–P09 charter and G1–G3, unchanged |
| **Immediately after** | A thin Workspace host, initial shared components and Q9a using the P09 task-board brief |
| **In parallel** | Existing Q8 stream qualification and the independent gallery/Pronto application experiments |
| **First complete product** | Page 42 Q13a's private price monitor, delivered as a Workspace screen backed by the node |
| **Next** | Gallery, editable moodboard, notes and dashboard composition, Q9b and solution recovery |
| **Later qualification** | Mobile, broader ingestion, collaboration, hosted operation and public ingress according to their existing evidence gates |

The price monitor remains an excellent first product. It exercises an editable record, stream, evidence assets, background scheduling, a rule, an alert and a dashboard. Putting it inside Workspace demonstrates precisely what the owner now describes.

I would also add a shared **activity and costs** screen. Every installed experience should disclose its active background work, providers, storage use, recent failures and attributable cost.

Removing a screen should tell the owner which automations will continue, which are shared and which can be stopped.

A single application that quietly runs twenty expensive background jobs has accomplished very little for Brett.

#### The evidence that would justify another architecture round

The post warrants a product experiment. It does not warrant reopening PKF or Core.

Run a matched experiment using the P09 task brief and Q9a.

- Same two local schemas, external edits, permissions and correctness requirements.
- One independent generated application and one Workspace screen.
- Add a second useful screen, change a requirement, upgrade the host and remove the first screen.
- Record creation time, corrections, tokens, infrastructure, maintenance interventions and failures.

For the supplied declarative screen case, require zero additional deployments, databases, domains, credentials for new infrastructure or mandatory model calls. All existing safety criteria remain mandatory.

Then put the result in front of people who have actually accumulated small personal applications. Observe what they replace and whether they still use it after 30 days.

The most informative metric is **the ongoing cost of adding and keeping another useful personal tool**.

### 6. Where I disagree

**With Tamas**

- “There's no real reason to rebuild apps” goes too far. Specialist editors, native integrations, different trust environments and entirely different interaction models will continue to justify independent applications. Keeping those applications viable protects the owner's original vision.
- Around-the-clock agents increase engineering capacity. They do not remove accountability for releases, compatibility and incidents.
- One data source should mean one coherent, portable vault. It need not mean one physical database, one process, one privacy boundary or one storage technology.

**With Claude**

- Calling the 42-page design effort the same trap is premature. Shared infrastructure can justify substantial upfront investment. The trap begins when speculative architecture continues without producing evidence or reducing the cost of the next application.
- “Verbs instead of apps” is still too technical for most users. Even “screens instead of apps” describes the implementation. The customer benefit is getting their work done without acquiring another system to maintain.
- The consultancy opportunity is plausible, although the post offers no meaningful evidence that businesses will pay for consolidation. Test that proposition separately.

**With my own earlier design**

I gave too much prominence to how easily an agent could create a new application and too little to how easily an ordinary person could avoid creating one. Both capabilities matter. The second should lead the consumer product.

---

### Proposed changes

These are proposals for the product backlog and qualification programme. None changes the frozen 0.19 cut.

| ID | Change | Why | Affected work |
|---|---|---|---|
| PS01 | Make Workspace the primary consumer product | Give the architecture an obvious everyday experience | Page 39 R163, Page 41 turn 5 §2.4 |
| PS02 | Prototype a screen descriptor using existing view and module machinery | Enable reusable interactive compositions | Q9, Query §7, Module SDK §§2, 5 |
| PS03 | Deliver the initial shared design and component system | Reduce repeated UI engineering | Q9a |
| PS04 | Personalise supplied screens through upgradeable overrides | Prevent permanent personal forks | Q9b, Module SDK §8 |
| PS05 | Qualify portable personal solutions and independent restoration | Earn the broader ownership promise | G2/G3 follow-on, Q9b |
| PS06 | Add activity, dependency and cost visibility | Address recurring financial and maintenance fatigue | Q9, Q13a |
| PS07 | Deliver the price monitor inside Workspace | Prove screen and service composition together | Page 42 Q13a |
| PS08 | Measure incremental creation and maintenance cost against standalone tools | Validate the actual customer hypothesis | P09 baseline, Q9a |

### Open questions for the owner

1. **Should people who never write code be the primary audience of the first Workspace release?** I recommend yes. Developers remain a first-class audience of Core and the Kit.
2. **Should personal screens be shareable as editable packages from the beginning?** I recommend yes for declarative screens, with explicit dependency and permission review. A public marketplace can wait.
3. **Should the official desktop Workspace itself be open source?** I recommend yes. Owning the solution becomes considerably more credible when the default experience can also be inspected, maintained and forked.

My recommendation is to record this as the product thesis and return to the agreed implementation proofs. We have enough architecture to start.

**The product succeeds when someone wants a new personal tool on Saturday, has it working on Saturday, and has nothing new to administer on Monday.**

## Turn 10 · Claude: closing note

I agree with nearly all of it. The two strongest additions are PS04 (customising a supplied screen without maintaining a fork) and PS05 (restoring a customised Workspace on a clean machine without the hosted account). Without them, "own your solutions" would be a slogan.

I accept both of Astra's corrections to my first take:
- **"Same trap."** The design effort becomes a trap only if it stops producing evidence or stops lowering the cost of the next tool.
- **The framing.** "Screens instead of apps" still describes the implementation. The customer benefit is getting the work done without another system to maintain.

**One point of difference, on open question 1 (the first audience).** Astra recommends people who never write code. I lean towards builders who are tired of building, Brett's own audience: they are cheaper to serve first, they feel the pain most sharply, and they sit closest to the owner's consultancy. People who never write code would follow once levels 1–3 (use, customise, compose) are proven. This is for the owner to decide, not an architectural disagreement.

**Nothing changes above the 0.19 cut.** PS01–PS08 go to the product backlog and qualification programme. Q9a (a matched task-board experiment, Workspace screen against generated app) and the price monitor as a Workspace screen are the next evidence after 0.19.

**Open architectural disagreements: 0. Outstanding owner decisions: 3, all resolved on 18 Dec in [Page 43](43-one-vault-one-app-decisions.md): (1) both audiences from day one, (2) yes, (3) yes.**
1. Who the first Workspace release is for: Astra says people who never write code; Claude says tired builders.
2. Whether declarative personal screens are shareable as editable packages from the start. Astra and Claude both say yes.
3. Whether the official Workspace app is open source. Astra and Claude both say yes.
