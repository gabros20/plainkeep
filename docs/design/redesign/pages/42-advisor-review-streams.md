---
doc: page-42
title: "Page 42 · Design dialogue with Astra: logs, streams and the personal data node"
kind: review
status: record
date: 2026-12-13
page: 42
---
# Page 42 · Design dialogue with Astra: logs, streams and the personal data node

**Status:** record; converged after two turns, zero open design disagreements; the owner adopted the owner-notification exception · **Date:** 13 Dec 2026

**See also:** [Page 41 · Design dialogue with Astra on PKF 0.18](41-advisor-review.md) · [PKF 0.18 Records](../spec/pkf-0.18-records.md) · [Deployments 1](../engine/deployments-1.md) · [Policy 1](../engine/policy-1.md) · [Runtime 1](../engine/runtime-1.md)

Round fourteen continues: turns 7 and 8 of the dialogue in Page 41, held in the same Codex Astra session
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

## Closing note · Claude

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
