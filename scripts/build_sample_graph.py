"""Rebuild data/whatthefish.rl: the kuppam network plus one finished grouper story."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from whatthefish import agent, graph  # noqa: E402

path = graph.DEFAULT_DB
for f in (path,):
    if os.path.exists(f):
        os.remove(f)
graph.connect(path)
graph.reset()
story = agent.run_story("B1", "grouper", 10)
graph.connect(path).close()
print(f"Wrote {path}")
print(f"Catch {story['land']['catch_id']}: {story['yield']['fillet_kg']} kg fillet, "
      f"{story['allocate']['mode']} at ₹{story['allocate']['price']}/kg, {len(story['pack']['packs'])} packs")
