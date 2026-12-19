"""Checkout capacity and rule-based spawn."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from world_studio.db import connect
from world_studio.laws import (
    CheckoutError,
    configure_seat,
    free_slots,
    occupy,
    release,
    set_required_pack,
    spawn_by_rule,
)
from world_studio.seed import seed_world_bootstrap
from world_studio.world import World


def _world() -> World:
    tmp = tempfile.NamedTemporaryFile(suffix=".world.db", delete=False)
    tmp.close()
    conn = connect(Path(tmp.name))
    seed_world_bootstrap(conn)
    return World(conn)


class LawTests(unittest.TestCase):
    def setUp(self) -> None:
        self.world = _world()
        loc = self.world.player_location()
        assert loc is not None
        self.room = loc.id

    def test_exclusive_seat_and_cap(self) -> None:
        configure_seat(self.world, self.room, slots=1, exclusive=True, can_dwell=True)
        occupy(self.world, self.room, who="mira")
        self.assertEqual(free_slots(self.world, self.room), 0)
        with self.assertRaises(CheckoutError):
            occupy(self.world, self.room, who="other")
        release(self.world, self.room, who="mira")
        self.assertEqual(free_slots(self.world, self.room), 1)

    def test_pinned_spawn_respects_capacity(self) -> None:
        thing = self.world.create_ven("Stool", "thing")
        configure_seat(self.world, self.room, slots=1, can_dwell=True)
        first = spawn_by_rule(self.world, thing, pin=self.room, name="Stool A")
        self.assertIsNotNone(self.world.get_instance(first))
        with self.assertRaises(CheckoutError):
            spawn_by_rule(self.world, thing, pin=self.room, name="Stool B")

    def test_dwell_rule_and_required_pack(self) -> None:
        stool = self.world.create_ven("Chair", "thing")
        missing = self.world.create_ven("Pack Marker", "symbol")
        set_required_pack(self.world, [stool, "ven_does_not_exist"])
        configure_seat(self.world, self.room, slots=2, can_dwell=True)
        with self.assertRaises(CheckoutError):
            spawn_by_rule(self.world, stool, dwell=True)
        set_required_pack(self.world, [stool, missing])
        made = spawn_by_rule(self.world, stool, dwell=True, name="Near dwell")
        held = self.world.container_of(made)
        assert held is not None
        self.assertEqual(held[0], self.room)
        self.assertEqual(free_slots(self.world, self.room), 1)
