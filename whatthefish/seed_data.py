"""Sample data for the WhatTheFish demo graph.

Places are real fishing kuppams on Chennai's ECR coast. People, prices and
purchase history are made-up sample data for the demo. Grouper's 60% wastage
comes from real harbour experience; the other yields are rough starting
figures to tune with real data.
"""

KUPPAMS = [
    # name, lat, lng (approximate)
    ("Urur Kuppam", 13.0003, 80.2712),
    ("Thiruvanmiyur", 12.9830, 80.2640),
    ("Kottivakkam", 12.9667, 80.2600),
    ("Palavakkam", 12.9580, 80.2580),
    ("Neelankarai", 12.9490, 80.2560),
    ("Injambakkam", 12.9180, 80.2520),
]

# key, English, Tamil, wastage (fraction lost as head/bones/skin), base fillet price (INR per kg)
SPECIES = [
    ("grouper", "Grouper", "Kalava", 0.60, 1000),
    ("seer", "Seer fish", "Vanjaram", 0.35, 1400),
    ("snapper", "Red snapper", "Sankara", 0.50, 800),
    ("trevally", "Trevally", "Paarai", 0.50, 700),
    ("barracuda", "Barracuda", "Sheela", 0.45, 750),
    ("pomfret", "Pomfret", "Vavval", 0.45, 1200),
]

# fisherman id, name, boat id, boat name, kuppam
FISHERMEN = [
    ("F1", "Murugan", "B1", "Kadal Rani", "Kottivakkam"),
    ("F2", "Selvam", "B2", "Velankanni", "Urur Kuppam"),
    ("F3", "Raja", "B3", "Thangam", "Palavakkam"),
    ("F4", "Kumar", "B4", "Annai", "Injambakkam"),
]

CLEANER = ("CL1", "Neelankarai cleaning unit", "Neelankarai")

# id, name, area, preferred channel, open to trying new fish, qty when trying (kg), preference set on
CUSTOMERS = [
    ("C01", "Priya", "Adyar", "WhatsApp", False, 0.0, "2026-11-20"),
    ("C02", "Arjun", "Besant Nagar", "App", False, 0.0, "2026-11-21"),
    ("C03", "Lakshmi", "Thiruvanmiyur", "Phone call", False, 0.0, "2026-11-22"),
    ("C04", "Karthik", "Velachery", "SMS", False, 0.0, "2026-11-22"),
    ("C05", "Meena", "Palavakkam", "WhatsApp", True, 0.5, "2026-11-23"),
    ("C06", "Rahul", "OMR", "App", False, 0.0, "2026-11-24"),
    ("C07", "Divya", "Neelankarai", "WhatsApp", True, 0.5, "2026-11-25"),
    ("C08", "Suresh", "Injambakkam", "Phone call", False, 0.0, "2026-11-25"),
    ("C09", "Anitha", "Kottivakkam", "SMS", False, 0.0, "2026-11-26"),
    ("C10", "Vikram", "Adyar", "App", False, 0.0, "2026-11-27"),
]

# customer, species, min price, max price, "price doesn't matter", qty (kg)
WANTS = [
    ("C01", "grouper", 1000, 1500, False, 1.0),
    ("C02", "grouper", 0, 0, True, 0.5),
    ("C03", "grouper", 900, 1200, False, 1.0),
    ("C04", "grouper", 1100, 1400, False, 0.5),
    ("C05", "snapper", 700, 900, False, 0.5),
    ("C06", "seer", 0, 0, True, 1.0),
    ("C06", "grouper", 1000, 1300, False, 1.0),
    ("C08", "grouper", 950, 1100, False, 0.5),
    ("C09", "trevally", 600, 800, False, 1.0),
    ("C10", "snapper", 0, 0, True, 1.0),
]

# past purchases: customer, species, times bought, average rating (1-5)
BOUGHT = [
    ("C01", "grouper", 3, 5),
    ("C03", "snapper", 2, 4),
    ("C06", "seer", 4, 5),
    ("C07", "grouper", 1, 5),
    ("C09", "trevally", 5, 4),
]
