"""The boat-to-plate pipeline. Every step reads and writes the RelateDB graph.

Each step returns its result plus the main Cypher it ran, so the demo can show
exactly how the graph answers each question.
"""

import math
import random
import string
from datetime import datetime, timedelta, timezone

from . import vision
from .graph import connect, lock, q, q1

FRESHNESS_GATE = 90  # below 90 is not advisable to sell: the catch is rejected and nobody is offered it
PORTION_KG = 0.5


def _id(prefix):
    return prefix + "-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _commit():
    connect().commit()


# ---------------------------------------------------------------- lookups

def species_list():
    return q("MATCH (s:Species) RETURN s.key AS key, s.english AS english, s.tamil AS tamil, "
             "s.wastage AS wastage, s.base_price AS base_price ORDER BY s.english")


def boats():
    return q("""MATCH (f:Fisherman)-[:OWNS]->(b:Boat)-[:BASED_AT]->(k:Kuppam)
                RETURN b.id AS id, b.name AS name, f.name AS fisherman, k.name AS kuppam ORDER BY b.id""")


def catch_info(catch_id):
    return q1("""MATCH (b:Boat)-[:LANDED]->(c:Catch {id: $id}), (b)-[:BASED_AT]->(k:Kuppam), (f:Fisherman)-[:OWNS]->(b)
                 OPTIONAL MATCH (c)-[:OF_SPECIES]->(s:Species)
                 RETURN c AS c, b.name AS boat, f.name AS fisherman, k.name AS kuppam,
                        s.key AS species_key, s.english AS species, s.tamil AS tamil""", {"id": catch_id})


# ---------------------------------------------------------------- 0. trip
# A trip is logged before the boat leaves. Its GPS track (from the fisherman's phone or a
# boat GPS tag) certifies the boat really went fishing, so old fish can't be passed off as
# today's catch. Only a catch from a certified trip can be landed and sold.

TRIP_RULES = {"min_km": 3, "min_hours": 2, "max_hours": 18}
TRIP_SCENARIOS = {
    "ok": "Went fishing and brought fish",
    "nocatch": "Went fishing, came back with no catch",
    "nogps": "Fish offered, but no GPS trip on record",
    "long": "Left yesterday, back after more than 18 hours",
}

TRIP_CYPHER = """MATCH (b:Boat {id: $boat})-[:BASED_AT]->(k:Kuppam)
CREATE (b)-[:MADE]->(t:Trip {id: $id, departed_at: $dep, returned_at: $ret, gps: $gps,
        lats: $lats, lngs: $lngs, max_km: $km, hours: $hours, certified: $ok,
        outcome: $outcome})-[:DEPARTED_FROM]->(k)"""


def trip(boat_id, scenario="ok", gps="phone"):
    """Log a boat's trip with a GPS track (simulated here) and certify it."""
    k = q1("MATCH (b:Boat {id: $boat})-[:BASED_AT]->(k:Kuppam) RETURN k.name AS name, k.lat AS lat, k.lng AS lng",
           {"boat": boat_id})
    if scenario == "nogps":
        return {"none": True, "kuppam": k["name"], "certified": False}
    hours = 26.0 if scenario == "long" else 5.5
    ret = datetime.now(timezone.utc).replace(microsecond=0)
    dep = ret - timedelta(hours=hours)
    km = 8.0 if scenario == "nocatch" else round(9 + random.random() * 4, 1)
    n, lats, lngs = 14, [], []
    for i in range(n + 1):
        f, wob = math.sin(math.pi * i / n), math.sin(i * 1.7) * 0.6
        lats.append(round(k["lat"] + (f * km * 0.35 + wob) / 111, 5))
        lngs.append(round(k["lng"] + f * km / 108, 5))
    ok = km >= TRIP_RULES["min_km"] and TRIP_RULES["min_hours"] <= hours <= TRIP_RULES["max_hours"]
    tid = _id("TRIP")
    fmt = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
    with lock():
        q(TRIP_CYPHER, {"boat": boat_id, "id": tid, "dep": fmt(dep), "ret": fmt(ret), "gps": gps, "lats": lats,
                        "lngs": lngs, "km": km, "hours": hours, "ok": ok,
                        "outcome": "no_catch" if scenario == "nocatch" else "returned"})
        _commit()
    return {"trip_id": tid, "kuppam": k["name"], "gps": gps, "km": km, "hours": hours, "certified": ok,
            "scenario": scenario, "departed_at": fmt(dep), "returned_at": fmt(ret), "lats": lats, "lngs": lngs,
            "lat0": k["lat"], "lng0": k["lng"], "rules": TRIP_RULES, "cypher": TRIP_CYPHER}


# ---------------------------------------------------------------- 1. land

LAND_CYPHER = """MATCH (b:Boat {id: $boat})-[:BASED_AT]->(k:Kuppam), (b)-[:MADE]->(t:Trip {id: $trip, certified: true})
CREATE (b)-[:LANDED]->(c:Catch {id: $id, raw_kg: $kg, declared: $sp,
                                landed_at: $at, status: 'landed'})-[:AT]->(k)
CREATE (c)-[:FROM_TRIP]->(t)
SET t.outcome = 'catch'"""


def land(boat_id, declared_species, raw_kg, trip_id):
    t = q1("MATCH (:Boat {id: $boat})-[:MADE]->(t:Trip {id: $trip}) RETURN t.certified AS ok, t.outcome AS outcome",
           {"boat": boat_id, "trip": trip_id or ""})
    if not t or not t["ok"] or t["outcome"] == "no_catch":
        raise ValueError("No certified trip for this boat: the catch can't be landed or sold.")
    with lock():
        cid = _id("CATCH")
        q(LAND_CYPHER, {"boat": boat_id, "id": cid, "kg": float(raw_kg), "sp": declared_species, "at": _now(),
                        "trip": trip_id})
        _commit()
        info = catch_info(cid)
    return {
        "catch_id": cid,
        "boat": info["boat"],
        "fisherman": info["fisherman"],
        "kuppam": info["kuppam"],
        "raw_kg": float(raw_kg),
        "declared": declared_species,
        "cypher": LAND_CYPHER,
    }


# ---------------------------------------------------------------- 2. scan

SCAN_CYPHER = """MATCH (c:Catch {id: $catch}), (s:Species {key: $sp})
CREATE (c)-[:HAS_SCAN]->(scan:Scan {id: $id, freshness: $fr, label: $label,
        confidence: $conf, mode: $mode, at: $at})-[:IDENTIFIED_AS]->(s)
MERGE (c)-[:OF_SPECIES]->(s)
SET c.status = CASE WHEN $fr >= $gate THEN 'scanned' ELSE 'rejected' END"""


def scan(catch_id, image_b64=None, media_type="image/jpeg"):
    info = catch_info(catch_id)
    if not info:
        raise ValueError("Unknown catch")
    declared = info["c"]["declared"]
    sp = species_list()
    if image_b64 and vision.ai_available():
        result = vision.ai_scan(image_b64, media_type, sp)
        if result["species_key"] == "unknown":
            result["species_key"] = declared
            result["reasons"].append("Species not recognised; fisherman's declaration kept for confirmation")
    else:
        result = vision.demo_scan(declared)
    with lock():
        sid = _id("SCAN")
        q(SCAN_CYPHER, {
            "catch": catch_id, "sp": result["species_key"], "id": sid, "fr": result["freshness"],
            "label": result["label"], "conf": result["confidence"], "mode": result["mode"],
            "at": _now(), "gate": FRESHNESS_GATE,
        })
        q("MATCH (s:Scan {id: $id}) SET s.reasons = $r", {"id": sid, "r": result["reasons"]})
        _commit()
    names = {s["key"]: s for s in sp}
    s = names[result["species_key"]]
    return {
        **result,
        "scan_id": sid,
        "species": s["english"],
        "tamil": s["tamil"],
        "accepted": result["freshness"] >= FRESHNESS_GATE,
        "gate": FRESHNESS_GATE,
        "cypher": SCAN_CYPHER,
    }


# ---------------------------------------------------------------- 3. match

MATCH_CYPHER = """MATCH (c:Catch {id: $catch})-[:OF_SPECIES]->(s:Species)
MATCH (cu:Customer)
OPTIONAL MATCH (cu)-[w:WANTS]->(s)
OPTIONAL MATCH (cu)-[b:BOUGHT]->(s)
WITH c, s, cu, w, b
WHERE w IS NOT NULL OR cu.open_to_try = true
RETURN cu.id AS id, cu.name AS name, cu.area AS area, cu.channel AS channel,
       w IS NOT NULL AS wants, w.any_price AS any_price, w.max_price AS max_price,
       coalesce(w.qty_kg, cu.try_qty) AS qty_kg, b.times AS bought_times, b.rating AS rating,
       cu.since AS since"""


def match(catch_id):
    info = catch_info(catch_id)
    if info["c"]["status"] == "rejected":
        return {"offers": [], "rejected": True, "cypher": MATCH_CYPHER}
    rows = q(MATCH_CYPHER, {"catch": catch_id})
    offers = []
    with lock():
        for r in rows:
            if r["wants"]:
                reason = "Asked for " + info["species"]
                if r["any_price"]:
                    reason += ", price doesn't matter"
                else:
                    reason += f", up to ₹{r['max_price']:,}/kg"
            else:
                reason = "Open to trying new boneless fish"
            if r["bought_times"]:
                reason += f"; bought it {r['bought_times']}x before, rated {r['rating']}/5"
            q("""MATCH (c:Catch {id: $catch}), (cu:Customer {id: $cu})
                 MERGE (c)-[o:OFFERED_TO]->(cu) SET o.channel = $ch, o.reason = $reason, o.at = $at""",
              {"catch": catch_id, "cu": r["id"], "ch": r["channel"], "reason": reason, "at": _now()})
            offers.append({**r, "reason": reason})
        q("MATCH (c:Catch {id: $id}) SET c.status = 'offered'", {"id": catch_id})
        _commit()
    offers.sort(key=lambda o: (not o["wants"], -(o["bought_times"] or 0), o["name"]))
    return {"offers": offers, "rejected": False, "cypher": MATCH_CYPHER}


# ---------------------------------------------------------------- 4. yield

YIELD_CYPHER = """MATCH (c:Catch {id: $catch})-[:OF_SPECIES]->(s:Species)
SET c.fillet_kg = round(c.raw_kg * (1 - s.wastage), 2),
    c.portions = toInteger(floor(c.raw_kg * (1 - s.wastage) / $portion))
RETURN c.raw_kg AS raw_kg, s.wastage AS wastage, c.fillet_kg AS fillet_kg, c.portions AS portions"""


def compute_yield(catch_id):
    with lock():
        row = q1(YIELD_CYPHER, {"catch": catch_id, "portion": PORTION_KG})
        demand = q1("""MATCH (c:Catch {id: $catch})-[:OFFERED_TO]->(cu:Customer)
                       OPTIONAL MATCH (cu)-[w:WANTS]->(:Species)<-[:OF_SPECIES]-(c)
                       RETURN sum(coalesce(w.qty_kg, cu.try_qty)) AS kg, count(cu) AS n""", {"catch": catch_id})
        _commit()
    return {**row, "portion_kg": PORTION_KG, "demand_kg": demand["kg"] or 0, "interested": demand["n"],
            "cypher": YIELD_CYPHER}


# ---------------------------------------------------------------- 5. allocate (fixed price or auction)

BIDS_CYPHER = """MATCH (c:Catch {id: $catch})-[:OF_SPECIES]->(s:Species)
MATCH (c)-[:OFFERED_TO]->(cu:Customer)
OPTIONAL MATCH (cu)-[w:WANTS]->(s)
RETURN cu.id AS id, cu.name AS name, coalesce(w.qty_kg, cu.try_qty) AS qty_kg,
       coalesce(w.any_price, false) AS any_price,
       CASE WHEN w IS NULL THEN s.base_price ELSE w.max_price END AS max_price,
       cu.since AS since, s.base_price AS base_price, c.fillet_kg AS supply"""


def allocate(catch_id):
    bids = q(BIDS_CYPHER, {"catch": catch_id})
    if not bids:
        return {"mode": "none", "winners": [], "losers": [], "cypher": BIDS_CYPHER}
    supply = bids[0]["supply"]
    base = bids[0]["base_price"]
    demand = sum(b["qty_kg"] for b in bids)
    # "price doesn't matter" first, then highest max price, then whoever set their preference earliest
    order = sorted(bids, key=lambda b: (not b["any_price"], -(b["max_price"] or 0), b["since"]))
    winners, losers, left = [], [], supply
    for b in order:
        if b["qty_kg"] <= left + 1e-9:
            winners.append(b)
            left = round(left - b["qty_kg"], 2)
        else:
            losers.append(b)
    if demand <= supply:
        mode, price, rule = "fixed", base, f"Demand {demand} kg ≤ supply {supply} kg, so everyone pays the fixed ₹{base:,}/kg."
    else:
        mode = "auction"
        top_losing = max((l["max_price"] for l in losers if not l["any_price"]), default=base)
        price = max(base, top_losing + 10)
        rule = (f"Demand {demand} kg > supply {supply} kg, so it went to auction. "
                f"Winners pay one clearing price: the highest losing bid + ₹10 = ₹{price:,}/kg "
                f"(never below ₹{base:,}, never above a winner's own limit).")
    with lock():
        for rank, w in enumerate(winners, 1):
            pay = price if w["any_price"] else min(price, w["max_price"])
            w["price"] = pay
            w["rank"] = rank
            w["total"] = round(pay * w["qty_kg"])
            q("""MATCH (c:Catch {id: $catch}), (cu:Customer {id: $cu})
                 CREATE (cu)-[:WON {price_per_kg: $p, qty_kg: $qty, rank: $rank, mode: $mode}]->(c)""",
              {"catch": catch_id, "cu": w["id"], "p": pay, "qty": w["qty_kg"], "rank": rank, "mode": mode})
        for l in losers:
            q("""MATCH (c:Catch {id: $catch}), (cu:Customer {id: $cu})
                 CREATE (cu)-[:WAITLISTED {max_price: $p}]->(c)""",
              {"catch": catch_id, "cu": l["id"], "p": l["max_price"]})
        q("MATCH (c:Catch {id: $id}) SET c.status = 'allocated', c.price_mode = $m, c.clearing_price = $p, c.leftover_kg = $left",
          {"id": catch_id, "m": mode, "p": price, "left": left})
        _commit()
    return {"mode": mode, "price": price, "rule": rule, "supply": supply, "demand": demand, "leftover_kg": left,
            "winners": winners, "losers": losers, "cypher": BIDS_CYPHER}


# ---------------------------------------------------------------- 6. clean, pack, QR

PACK_CYPHER = """MATCH (cu:Customer)-[w:WON]->(c:Catch {id: $catch}), (cl:Cleaner), (po:Courier {name: 'Porter'})
CREATE (p:Pack {id: $pack, qty_kg: w.qty_kg, price_per_kg: w.price_per_kg, packed_at: $at})
CREATE (p)-[:CUT_FROM]->(c), (p)-[:CLEANED_BY]->(cl), (p)-[:FOR]->(cu), (p)-[:SHIPPED_VIA]->(po)"""


def pack(catch_id):
    winners = q("MATCH (cu:Customer)-[w:WON]->(c:Catch {id: $catch}) RETURN cu.id AS id, cu.name AS name, "
                "w.qty_kg AS qty_kg ORDER BY w.rank", {"catch": catch_id})
    packs = []
    with lock():
        for w in winners:
            pid = _id("PACK")
            q("""MATCH (cu:Customer {id: $cu})-[w:WON]->(c:Catch {id: $catch}), (cl:Cleaner), (po:Courier {name: 'Porter'})
                 CREATE (p:Pack {id: $pack, qty_kg: w.qty_kg, price_per_kg: w.price_per_kg, packed_at: $at})
                 CREATE (p)-[:CUT_FROM]->(c), (p)-[:CLEANED_BY]->(cl), (p)-[:FOR]->(cu), (p)-[:SHIPPED_VIA]->(po)""",
              {"cu": w["id"], "catch": catch_id, "pack": pid, "at": _now()})
            packs.append({"pack_id": pid, "customer": w["name"], "qty_kg": w["qty_kg"]})
        q("MATCH (c:Catch {id: $id}) SET c.status = 'packed'", {"id": catch_id})
        _commit()
    return {"packs": packs, "cypher": PACK_CYPHER}


# ---------------------------------------------------------------- trace and recall

TRACE_CYPHER = """MATCH (p:Pack {id: $pack})-[:CUT_FROM]->(c:Catch)<-[:LANDED]-(b:Boat)<-[:OWNS]-(f:Fisherman),
      (c)-[:FROM_TRIP]->(t:Trip),
      (c)-[:AT]->(k:Kuppam), (c)-[:OF_SPECIES]->(s:Species), (c)-[:HAS_SCAN]->(scan:Scan),
      (p)-[:CLEANED_BY]->(cl:Cleaner)-[:LOCATED_AT]->(ck:Kuppam), (p)-[:FOR]->(cu:Customer),
      (p)-[:SHIPPED_VIA]->(po:Courier)
RETURN p, c, t, b.name AS boat, f.name AS fisherman, k.name AS kuppam, s.english AS species, s.tamil AS tamil,
       scan, cl.name AS cleaner, ck.name AS cleaner_at, cu.name AS customer, cu.area AS area, po.name AS courier"""


def trace(pack_id):
    r = q1(TRACE_CYPHER, {"pack": pack_id})
    if not r:
        return None
    p, c, s, t = r["p"].properties, r["c"].properties, r["scan"].properties, r["t"].properties
    gps = "the boat's GPS tag" if t["gps"] == "tag" else "the fisherman's phone GPS"
    return {
        "pack_id": pack_id,
        "species": r["species"], "tamil": r["tamil"],
        "qty_kg": p["qty_kg"], "price_per_kg": p["price_per_kg"],
        "steps": [
            {"key": "trip", "title": f"Left {r['kuppam']} to fish",
             "detail": f"Trip certified by {gps}: {t['max_km']} km out, {t['hours']} h at sea", "at": t["departed_at"]},
            {"key": "boat", "title": f"Caught by {r['fisherman']}", "detail": f"Boat {r['boat']}, {r['kuppam']}", "at": c["landed_at"]},
            {"key": "landed", "title": f"Landed at {r['kuppam']}", "detail": f"{c['raw_kg']} kg whole {r['species']}", "at": c["landed_at"]},
            {"key": "scan", "title": f"Freshness {s['freshness']}/100 ({s['label']})",
             "detail": ("AI photo check: " if s["mode"] == "ai" else "Sample check (demo mode): ") + "; ".join(s.get("reasons") or []),
             "at": s["at"]},
            {"key": "cleaned", "title": "Cleaned and filleted", "detail": f"{r['cleaner']}, boneless, {c['fillet_kg']} kg fillet from this catch", "at": p["packed_at"]},
            {"key": "packed", "title": f"Packed for {r['customer']}", "detail": f"{p['qty_kg']} kg at ₹{p['price_per_kg']:,}/kg", "at": p["packed_at"]},
            {"key": "delivery", "title": f"Out for delivery via {r['courier']}", "detail": f"To {r['area']}", "at": None},
        ],
        "cypher": TRACE_CYPHER,
    }


RECALL_CYPHER = """MATCH (c:Catch {id: $catch})<-[:CUT_FROM]-(p:Pack)-[:FOR]->(cu:Customer)
RETURN p.id AS pack_id, cu.name AS customer, cu.channel AS channel, p.qty_kg AS qty_kg"""


def recall(catch_id):
    """If a catch turns out bad, one hop finds every pack and customer to refund."""
    return {"packs": q(RECALL_CYPHER, {"catch": catch_id}), "cypher": RECALL_CYPHER}


def latest_catch():
    r = q1("MATCH (c:Catch) RETURN c.id AS id ORDER BY c.landed_at DESC LIMIT 1")
    return r["id"] if r else None


# ---------------------------------------------------------------- graph view

def graph_view(catch_id=None):
    """Nodes and edges for drawing: the static network plus one catch's story."""
    nodes, edges = {}, []

    def add(n, label_key):
        props = n.properties
        lab = n.labels[0]
        nid = n.element_id
        if nid not in nodes:
            nodes[nid] = {"id": nid, "type": lab, "label": str(props.get(label_key) or props.get("name") or props.get("id"))}
        return nid

    label_keys = {"Species": "english", "Catch": "id", "Pack": "id", "Scan": "label"}
    if catch_id:
        rows = q("""MATCH (c:Catch {id: $id})
                    MATCH (c)-[r]-(m)
                    RETURN c AS a, r AS r, m AS b, startNode(r) = c AS out""", {"id": catch_id})
        rows += q("""MATCH (c:Catch {id: $id})-[]-(m)-[r]-(x)
                     WHERE NOT x:Catch
                       AND NOT (x:Pack AND NOT (x)-[:CUT_FROM]->(c))
                       AND NOT (x:Scan AND NOT (c)-[:HAS_SCAN]->(x))
                       AND type(r) IN ['OWNS','BASED_AT','FOR','CLEANED_BY','SHIPPED_VIA','IDENTIFIED_AS','LOCATED_AT','MADE']
                     RETURN m AS a, r AS r, x AS b, startNode(r) = m AS out""", {"id": catch_id})
    else:
        rows = q("MATCH (a)-[r]->(b) RETURN a, r, b, true AS out")
    seen = set()
    for row in rows:
        a = add(row["a"], label_keys.get(row["a"].labels[0], "name"))
        b = add(row["b"], label_keys.get(row["b"].labels[0], "name"))
        src, dst = (a, b) if row["out"] else (b, a)
        key = (src, dst, row["r"].type)
        if key in seen:
            continue
        seen.add(key)
        edges.append({"source": src, "target": dst, "type": row["r"].type})
    for n in nodes.values():
        if n["type"] == "Scan":
            n["label"] = "Freshness: " + n["label"]
    for row in rows:
        for side in ("a", "b"):
            node = row[side]
            if node.labels[0] == "Trip":
                tp = node.properties
                nodes[node.element_id]["label"] = f"Trip {tp['hours']} h · {tp['max_km']} km"
    return {"nodes": list(nodes.values()), "edges": edges}


# ---------------------------------------------------------------- whole story in one call

def run_story(boat_id="B1", species="grouper", raw_kg=10.0, image_b64=None, media_type="image/jpeg",
              scenario="ok", gps="phone"):
    out = {"trip": trip(boat_id, scenario, gps)}
    if not out["trip"]["certified"] or scenario == "nocatch":
        return out
    out["land"] = land(boat_id, species, raw_kg, out["trip"]["trip_id"])
    cid = out["land"]["catch_id"]
    out["scan"] = scan(cid, image_b64, media_type)
    out["match"] = match(cid)
    if out["match"]["rejected"]:
        return out
    out["yield"] = compute_yield(cid)
    out["allocate"] = allocate(cid)
    out["pack"] = pack(cid)
    return out
