"""RelateDB connection and seeding for the WhatTheFish graph."""

import os
import threading

import relate

from . import seed_data as S

DEFAULT_DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "whatthefish.rl")

_lock = threading.RLock()
_db = None
_db_path = None


def connect(path=None):
    """Open (or create) the graph store. One writer per process, so one shared connection."""
    global _db, _db_path
    path = path or os.environ.get("WTF_DB", DEFAULT_DB)
    with _lock:
        if _db is not None and _db_path == path:
            return _db
        if _db is not None:
            _db.close()
        if path != ":memory:":
            os.makedirs(os.path.dirname(path), exist_ok=True)
        _db = relate.connect(path)
        _db_path = path
        return _db


def q(cypher, params=None):
    """Run Cypher and return a list of dict rows."""
    with _lock:
        db = connect(_db_path)
        return list(db.execute(cypher, params or {}))


def q1(cypher, params=None):
    rows = q(cypher, params)
    return rows[0] if rows else None


def lock():
    return _lock


def reset():
    """Wipe the graph and load the sample kuppam network."""
    with _lock:
        q("MATCH (n) DETACH DELETE n")
        for name, lat, lng in S.KUPPAMS:
            q("CREATE (:Kuppam {name: $name, lat: $lat, lng: $lng})", {"name": name, "lat": lat, "lng": lng})
        for key, en, ta, waste, price in S.SPECIES:
            q(
                "CREATE (:Species {key: $key, english: $en, tamil: $ta, wastage: $w, base_price: $p})",
                {"key": key, "en": en, "ta": ta, "w": waste, "p": price},
            )
        for fid, fname, bid, bname, kuppam in S.FISHERMEN:
            q(
                """MATCH (k:Kuppam {name: $kuppam})
                   CREATE (f:Fisherman {id: $fid, name: $fname})-[:OWNS]->(b:Boat {id: $bid, name: $bname})-[:BASED_AT]->(k)""",
                {"fid": fid, "fname": fname, "bid": bid, "bname": bname, "kuppam": kuppam},
            )
        cid, cname, ckuppam = S.CLEANER
        q(
            "MATCH (k:Kuppam {name: $k}) CREATE (:Cleaner {id: $id, name: $name})-[:LOCATED_AT]->(k)",
            {"id": cid, "name": cname, "k": ckuppam},
        )
        q("CREATE (:Courier {name: 'Porter'})")
        for cid, name, area, channel, open_try, try_qty, since in S.CUSTOMERS:
            q(
                """CREATE (:Customer {id: $id, name: $name, area: $area, channel: $channel,
                                      open_to_try: $open, try_qty: $tq, since: $since})""",
                {"id": cid, "name": name, "area": area, "channel": channel, "open": open_try, "tq": try_qty, "since": since},
            )
        for cid, sp, lo, hi, anyp, qty in S.WANTS:
            q(
                """MATCH (c:Customer {id: $cid}), (s:Species {key: $sp})
                   CREATE (c)-[:WANTS {min_price: $lo, max_price: $hi, any_price: $anyp, qty_kg: $qty}]->(s)""",
                {"cid": cid, "sp": sp, "lo": lo, "hi": hi, "anyp": anyp, "qty": qty},
            )
        for cid, sp, times, rating in S.BOUGHT:
            q(
                """MATCH (c:Customer {id: $cid}), (s:Species {key: $sp})
                   CREATE (c)-[:BOUGHT {times: $t, rating: $r}]->(s)""",
                {"cid": cid, "sp": sp, "t": times, "r": rating},
            )
        connect(_db_path).commit()


def is_seeded():
    row = q1("MATCH (k:Kuppam) RETURN count(k) AS n")
    return bool(row and row["n"])
