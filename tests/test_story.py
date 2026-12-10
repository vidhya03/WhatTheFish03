"""End-to-end check of the boat-to-plate story on a fresh in-memory graph."""

import os
import unittest

os.environ["WTF_DB"] = ":memory:"

from whatthefish import agent, graph  # noqa: E402


class StoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        graph.connect(":memory:")

    def setUp(self):
        graph.reset()

    def test_grouper_story(self):
        s = agent.run_story("B1", "grouper", 10)
        self.assertEqual(s["land"]["kuppam"], "Kottivakkam")
        self.assertTrue(s["scan"]["accepted"])
        self.assertEqual(len(s["match"]["offers"]), 8)
        self.assertEqual(s["yield"]["fillet_kg"], 4.0)
        self.assertEqual(s["yield"]["portions"], 8)
        a = s["allocate"]
        self.assertEqual(a["mode"], "auction")
        self.assertEqual(a["price"], 1110)
        self.assertEqual([w["name"] for w in a["winners"]], ["Arjun", "Priya", "Karthik", "Rahul", "Lakshmi"])
        self.assertAlmostEqual(sum(w["qty_kg"] for w in a["winners"]), 4.0)
        self.assertEqual(len(s["pack"]["packs"]), 5)

        t = agent.trace(s["pack"]["packs"][0]["pack_id"])
        self.assertEqual(t["steps"][1]["title"], "Caught by Murugan")
        self.assertEqual(len(agent.recall(s["land"]["catch_id"])["packs"]), 5)

    def test_only_certified_trips_can_sell(self):
        self.assertTrue(agent.run_story("B1", "grouper", 10)["trip"]["certified"])
        for scenario in ("nogps", "long", "nocatch"):
            out = agent.run_story("B1", "grouper", 10, scenario=scenario)
            self.assertNotIn("land", out, scenario)
        with self.assertRaises(ValueError):
            agent.land("B1", "grouper", 10, None)

    def test_journey_starts_with_the_trip(self):
        s = agent.run_story("B1", "grouper", 10, gps="tag")
        t = agent.trace(s["pack"]["packs"][0]["pack_id"])
        self.assertEqual(t["steps"][0]["title"], "Left Kottivakkam to fish")
        self.assertIn("GPS tag", t["steps"][0]["detail"])

    def test_fixed_price_when_enough_fish(self):
        s = agent.run_story("B2", "seer", 10)  # 6.5 kg fillet, only Rahul wants seer
        self.assertEqual(s["allocate"]["mode"], "fixed")
        self.assertEqual(s["allocate"]["price"], 1400)

    def test_graph_view_stays_on_one_catch(self):
        first = agent.run_story("B1", "grouper", 10)
        agent.run_story("B3", "grouper", 10)
        g = agent.graph_view(first["land"]["catch_id"])
        self.assertEqual(sum(1 for n in g["nodes"] if n["type"] == "Catch"), 1)
        self.assertEqual(sum(1 for n in g["nodes"] if n["type"] == "Pack"), 5)


if __name__ == "__main__":
    unittest.main()
