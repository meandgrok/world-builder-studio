"""Empty suite seed: unfurnished office shell on the wire."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from world_studio.commands import dispatch
from world_studio.db import connect, get_meta
from world_studio.format import plain
from world_studio.seed import seed_world, seed_world_empty
from world_studio.world import World


def _empty_world() -> World:
    tmp = tempfile.NamedTemporaryFile(suffix=".world.db", delete=False)
    tmp.close()
    conn = connect(Path(tmp.name))
    seed_world_empty(conn)
    return World(conn)


class EmptySeedTests(unittest.TestCase):
    """WBS·E: blank means blank — one unwritten first place, you, nothing else."""

    def setUp(self) -> None:
        self.world = _empty_world()

    def test_seed_world_flavor_empty(self) -> None:
        tmp = tempfile.NamedTemporaryFile(suffix=".world.db", delete=False)
        tmp.close()
        conn = connect(Path(tmp.name))
        seed_world(conn, flavor="empty")
        w = World(conn)
        loc = w.player_location()
        assert loc is not None
        self.assertEqual(loc.name, "First Place")
        self.assertEqual(get_meta(conn, "seed_version"), "empty-2")

    def test_blank_has_no_office_boilerplate(self) -> None:
        loc = self.world.player_location()
        assert loc is not None
        self.assertEqual(len(self.world.exits(loc.id)), 0)
        self.assertEqual([c for c in self.world.contents(loc.id) if c.id != self.world.player_id()], [])
        look = plain(dispatch(self.world, "look").message)
        for word in ("Empty Suite", "Whiteboard", "Digital Office", "badge", "Wire", "Workday"):
            self.assertNotIn(word, look)
        self.assertEqual(self.world.lore_for("instance", loc.id), [])
        self.assertNotEqual(get_meta(self.world.conn, "world_name"), "Empty Suite")

    def test_start_place_is_the_first_place(self) -> None:
        start = self.world.resolve_start_place()
        loc = self.world.player_location()
        assert start is not None and loc is not None
        self.assertEqual(start.id, loc.id)


if __name__ == "__main__":
    unittest.main()
