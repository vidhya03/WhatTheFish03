# WhatTheFish: Boat-to-Plate Fish Trace on RelateDB

Same-day boneless fish, traced from Chennai's fishing boats to your plate. A RelateDB graph connects the boat, the catch, its freshness check, the customers waiting for it, the cleaning unit and every QR-coded pack, so anyone can scan a pack and see its full journey.

Built for the **Relate by Neo4j Hackathon** ("Context, Connected").

## The problem

In Chennai, fish is sold from tents on the shore. Buyers don't know how old it is or which boat it came from, prices jump when crowds come, and they still have to clean it themselves. Fishermen, meanwhile, don't know who wants their catch until they're on the beach.

## What it does

One catch, followed end to end:

0. **Trip.** Before a boat leaves, its departure is logged. The GPS track from the fisherman's phone or a boat GPS tag certifies the boat really went fishing: at least 3 km out, 2 to 18 hours at sea. A boat that comes back empty is tagged "no catch". A catch with no certified trip (or one more than 18 hours at sea) is never sold, so old fish can't be passed off as today's.
1. **Land.** A boat from Kottivakkam lands 10 kg of grouper. A `Catch` node is linked to the boat, the fisherman, the kuppam and its certified `Trip`.
2. **Scan.** A photo is checked by a vision model: species chosen from a fixed local list (English and Tamil names) and a freshness score with visible reasons. 95–100 is fresh and 90–94 is good; below 90 the catch is rejected and nobody is offered it.
3. **Match.** The graph finds who asked for this fish, who bought it before and how they rated it, and who is open to trying something new, then notifies each person on their own channel (app, WhatsApp, SMS, phone call).
4. **Yield.** Grouper loses about 60% as head and bones, so 10 kg whole becomes 4 kg of boneless fillet: 8 portions of 0.5 kg.
5. **Allocate.** If there's enough fish, everyone pays the fixed price. If not, a short auction: "price doesn't matter" customers first, then the highest limit wins, and all winners pay one clearing price (highest losing bid + ₹10). Others are waitlisted for the next catch.
6. **Pack and trace.** Each pack is cleaned in Neelankarai, gets a QR code and goes out via Porter. Scanning the QR opens the journey page.
7. **Recall.** If a catch turns out bad, one hop from the `Catch` node finds every pack and every customer to refund.

## Why a graph

Every question the business asks is a walk through relationships: *who wants this species, what did they buy before, which packs came from this catch, which boat caught the fish in my pack*. In RelateDB those are short Cypher patterns over one portable file, with no server to run. The demo shows the Cypher behind every step.

```
(Fisherman)-[:OWNS]->(Boat)-[:BASED_AT]->(Kuppam)
(Boat)-[:MADE]->(Trip {departed_at, gps, lats, lngs, max_km, hours, certified, outcome})-[:DEPARTED_FROM]->(Kuppam)
(Boat)-[:LANDED]->(Catch)-[:AT]->(Kuppam)
(Catch)-[:FROM_TRIP]->(Trip)
(Catch)-[:HAS_SCAN]->(Scan)-[:IDENTIFIED_AS]->(Species)
(Catch)-[:OF_SPECIES]->(Species)
(Customer)-[:WANTS {min_price, max_price, any_price, qty_kg}]->(Species)
(Customer)-[:BOUGHT {times, rating}]->(Species)
(Catch)-[:OFFERED_TO {channel, reason}]->(Customer)
(Catch)-[:NOTIFY {channel, step, due_at, status}]->(Customer)
(Customer)-[:BID {qty_kg, max_price, any_price, auto}]->(Catch)
(Customer)-[:WON {price_per_kg, qty_kg, rank}]->(Catch)
(Customer)-[:WAITLISTED]->(Catch)
(Pack)-[:CUT_FROM]->(Catch)
(Pack)-[:CLEANED_BY]->(Cleaner)-[:LOCATED_AT]->(Kuppam)
(Pack)-[:FOR]->(Customer)
(Pack)-[:SHIPPED_VIA]->(Courier)
```

## Run it

Needs Python 3.10 or newer.

```bash
git clone https://github.com/vidhya03/WhatTheFish.git
cd WhatTheFish
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m whatthefish
```

**Or in GitHub Codespaces:** Code → Codespaces → Create codespace on main. It installs everything and starts the app by itself; open port 8000 when prompted.

Open http://localhost:8000 and tap **Play the whole story**, or step through it with **Land the catch**. Tap any QR code to open that pack's journey page.

The repo ships `data/whatthefish.rl`, the sample graph with one finished grouper story already in it. **Reset the graph** at the bottom of the page reloads the clean sample network. To rebuild the file from scratch: `python scripts/build_sample_graph.py`.

### Or run it entirely in the browser: fisherman, customer and operator views

`web/` holds the same demo with RelateDB compiled to WebAssembly, so the graph runs inside the page with no Python and no server-side database. Serve the folder and open it:

```bash
python3 -m http.server 8000 -d web
```

Then open http://localhost:8000. The browser version is the app seen from three sides:

- **Fisherman**: logs in (his boat and kuppam come with his account), taps *Going fishing* to start a GPS-tracked trip, then *Back at shore*, and either tags *No catch* or posts the catch with a photo and weight. Selling fish without a certified trip is blocked.
- **Customer**: logs in with her saved preferences (fish, quantity, up-to price, "price doesn't matter", open to new fish, and how to be told: App, WhatsApp, SMS, Phone call). Tick several and notifications go out in that order, 10 minutes apart, until she opens it. Matching catch shows up as *Fresh catch for you* and is ordered automatically from her range; she can order other fish with a tap, edit her preferences, and open her pack's QR journey.
- **Operator**: sees boats and catches, closes orders, and the fish is cleaned and packed. It's a fixed price when there's enough fish, and an auction only when orders exceed the fillet available. Recall and the graph are one tap away.
- **Whole story**: the scripted end-to-end run used for the demo video.

The graph lives in the page and resets on reload.

### Real photo scans (optional)

Without a key, the scan runs in **demo mode**: it uses the species the fisherman declared and shows a clearly labelled sample score, so everything works offline. To check real photos, set an Anthropic API key and any vision-capable model id before starting:

```bash
export ANTHROPIC_API_KEY=...
export WTF_VISION_MODEL=...
python -m whatthefish
```

Then pick a photo in step 1 before landing the catch.

### Query the graph yourself

With the RelateDB CLI installed (`curl -sSfL https://relatedb.ai/install.sh | bash`):

```bash
relate -d data/whatthefish.rl "MATCH (p:Pack)-[:FOR]->(c:Customer) RETURN p.id, c.name"
```

Or let an AI agent explore it over MCP, read-only:

```bash
relate serve --mcp stdio --database data/whatthefish.rl --read-only
```

### Tests

```bash
python -m unittest -v
```

## Project layout

```
whatthefish/
  graph.py       RelateDB connection and the sample kuppam network
  agent.py       the pipeline: land, scan, match, yield, allocate, pack, trace, recall
  vision.py      photo check (vision model, or demo mode)
  server.py      small standard-library web server and JSON API
  seed_data.py   kuppams, boats, species, customers and their preferences
  static/        the demo page, the pack journey page, brand styles, graph drawing
data/whatthefish.rl   the sample graph
scripts/build_sample_graph.py
tests/test_story.py
```

## Sample data

The kuppams are real fishing villages on Chennai's East Coast Road: Urur Kuppam, Thiruvanmiyur, Kottivakkam, Palavakkam, Neelankarai and Injambakkam. People, prices and purchase history are made up for the demo. Grouper's 60% wastage comes from real harbour experience; the other species' yields are starting figures to tune with real data.

## What's next

- A pilot with 10 real customers who already buy fish from us.
- Live GPS from fishermen's phones and boat tags in place of the simulated tracks, and a live map of the boat heading back to shore, the cleaning step and the Porter ride.
- Training a local species model from fishermen's one-tap corrections.

## Author

Vidhyadharan Deivamani, Chennai.

## License

Apache 2.0. See [LICENSE](LICENSE).
