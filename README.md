# WhatTheFish: Boat-to-Plate Fish Trace on RelateDB

Scan the QR on a boneless fish pack and see its whole journey: the GPS-certified boat trip, the fisherman, the freshness score and who cleaned it. The whole supply chain is one graph in RelateDB.

- **Live demo:** https://whatthefish-24u.pages.dev (views: `#fisherman`, `#customer`, `#operator`, `#story`)
- **Demo video:** see the Devpost page

## How it uses Relate

**Mode: single file.**

| | |
|---|---|
| Persistent store | [`data/whatthefish.rl`](data/whatthefish.rl), committed to this repo |
| Opened with | `relate.connect("data/whatthefish.rl")` (Python package `relate-db`) |
| Queries | every step is Cypher: certify trip, land catch, match customers, compute yield, allocate, pack, trace, recall |
| Browser version | the same graph in RelateDB compiled to WebAssembly, in [`web/`](web/) |

**Why single file:** a day's catch for a fishing village is one small graph. One embedded file needs no server, so a judge can clone and open it, and it can be copied to a fisherman's phone or a kiosk at the kuppam.

## Run it in 3 steps

Needs Python 3.10 or newer.

```bash
git clone https://github.com/vidhya03/WhatTheFish.git && cd WhatTheFish
pip install -r requirements.txt
python -m whatthefish
```

Open http://localhost:8000 and tap **Play the whole story**. Tap any QR code to open that pack's journey.

## See the graph without running the app

The stored file already holds one finished grouper story: a certified trip, a catch, an auction and 5 packs (40 nodes).

```bash
python -c "import relate; db = relate.connect('data/whatthefish.rl'); print(list(db.execute('MATCH (p:Pack)-[:FOR]->(c:Customer) RETURN p.id AS pack, c.name AS customer')))"
```

Expected: 5 packs, for Arjun, Priya, Karthik, Rahul and Lakshmi.

With the RelateDB CLI:

```bash
relate -d data/whatthefish.rl "MATCH (p:Pack)-[:CUT_FROM]->(c:Catch)-[:FROM_TRIP]->(t:Trip) RETURN p.id, c.id, t.certified"
```

Rebuild the file from scratch: `python scripts/build_sample_graph.py`. Run the tests: `python -m unittest -v`.

## The browser app (no install)

Open the live demo, or run `python3 -m http.server 8000 -d web` and open http://localhost:8000.

1. **Fisherman:** start a GPS-tracked trip, come back to shore, post the catch with a photo. No certified trip means no sale, and freshness below 90 is rejected.
2. **Customer:** set favourite fish and a price range. Matching catch is ordered automatically, with notifications by App, then WhatsApp, SMS and a phone call, 10 minutes apart.
3. **Operator:** close orders. Fixed price when there's enough fish; an auction only when orders exceed the fillet.
4. **Customer:** open the pack's QR to see the full journey.

## Graph model

```
(Fisherman)-[:OWNS]->(Boat)-[:BASED_AT]->(Kuppam)
(Boat)-[:MADE]->(Trip {departed_at, returned_at, gps, lats, lngs, max_km, hours, certified, status, outcome})-[:DEPARTED_FROM]->(Kuppam)
(Boat)-[:LANDED]->(Catch)-[:AT]->(Kuppam)
(Catch)-[:FROM_TRIP]->(Trip)
(Catch)-[:HAS_SCAN]->(Scan)-[:IDENTIFIED_AS]->(Species)
(Catch)-[:OF_SPECIES]->(Species)
(Customer)-[:WANTS {min_price, max_price, any_price, qty_kg}]->(Species)
(Customer)-[:BOUGHT {times, rating}]->(Species)
(Catch)-[:OFFERED_TO {channel, reason, at}]->(Customer)
(Catch)-[:NOTIFY {channel, step, due_at, status}]->(Customer)
(Customer)-[:BID {qty_kg, max_price, any_price, auto, pack_price, at}]->(Catch)
(Customer)-[:WON {price_per_kg, qty_kg, rank, mode}]->(Catch)
(Customer)-[:WAITLISTED {max_price}]->(Catch)
(Pack)-[:CUT_FROM]->(Catch)
(Pack)-[:CLEANED_BY]->(Cleaner)-[:LOCATED_AT]->(Kuppam)
(Pack)-[:FOR]->(Customer)
(Pack)-[:SHIPPED_VIA]->(Courier)
```

- Trip `status` is `at_sea` or `back`; `outcome` is `returned`, `catch`, `no_catch` or `closed`.
- `BID` links are written by the browser app. The Python agent works out bids from `WANTS` and `OFFERED_TO` instead.

The project layout is in [README_OLD.md](README_OLD.md).

## Author

Vidhyadharan Deivamani, Chennai. Licensed under Apache 2.0.
