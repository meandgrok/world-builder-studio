"""Play replays finished talks as a single-choice menu."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from world_studio.commands import dispatch
from world_studio.db import connect
from world_studio.dialog import FIN_TOKEN, PlaybackCursor
from world_studio.format import plain
from world_studio.seed import seed_world_story
from world_studio.world import World


def _world() -> World:
    tmp = tempfile.NamedTemporaryFile(suffix=".world.db", delete=False)
    tmp.close()
    conn = connect(Path(tmp.name))
    seed_world_story(conn)
    return World(conn)


def _partner_id(world: World) -> str:
    row = world.conn.execute(
        "SELECT speaker_b_id FROM dialogs ORDER BY rowid LIMIT 1"
    ).fetchone()
    assert row is not None
    return row["speaker_b_id"]


def _write_scene(world: World, title: str, lines: list[tuple[str, str]]) -> None:
    start = dispatch(world, f"talk cartographer | {title}")
    assert start.ok, start.message
    for who, text in lines:
        line = f"/them {text}" if who == "them" else text
        turn = dispatch(world, line)
        assert turn.ok, turn.message
    fin = dispatch(world, FIN_TOKEN)
    assert fin.ok, fin.message
    assert world.active_dialog is None


class DialogPlaybackTests(unittest.TestCase):
    def setUp(self) -> None:
        self.world = _world()
        go = dispatch(self.world, "go along the story road")
        self.assertTrue(go.ok, msg=go.message)

    def _author_two(self) -> None:
        _write_scene(
            self.world,
            "Ridge Quiet",
            [
                ("them", "The ridge is quiet tonight."),
                ("you", "Hello on the ridge."),
                ("them", "Come in from the cold."),
            ],
        )
        _write_scene(
            self.world,
            "Later Words",
            [
                ("them", "You came back."),
                ("you", "I kept the map."),
            ],
        )

    def test_studio_compile_labels_player_edges(self) -> None:
        self._author_two()
        partner = _partner_id(self.world)
        scenes = self.world.list_dialogs_for_partner(partner)
        self.assertEqual(len(scenes), 2)
        self.assertEqual(scenes[0]["title"], "Ridge Quiet")
        nodes, edges = self.world.load_dialog_graph(scenes[0]["id"])
        self.assertEqual([n["speaker"] for n in nodes], ["partner", "player", "partner"])
        self.assertTrue(all(n["grant_ven_id"] is None for n in nodes))
        into = {e["to_node_id"]: e["label"] for e in edges}
        player = next(n for n in nodes if n["speaker"] == "player")
        partner_last = nodes[-1]
        self.assertEqual(into[player["id"]], "Hello on the ridge.")
        self.assertIsNone(into[partner_last["id"]])
        heard = self.world.conn.execute("SELECT COUNT(*) AS c FROM dialog_heard").fetchone()
        self.assertEqual(int(heard["c"]), 0)

    def test_play_choice_does_not_record_or_pay(self) -> None:
        self._author_two()
        self.world.mode = "play"
        dialogs_before = self.world.conn.execute(
            "SELECT COUNT(*) AS c FROM dialogs"
        ).fetchone()["c"]
        instances_before = self.world.conn.execute(
            "SELECT COUNT(*) AS c FROM instances"
        ).fetchone()["c"]

        start = dispatch(self.world, "talk cartographer")
        text = plain(start.message)
        self.assertIn("The ridge is quiet tonight.", text)
        self.assertIn("1. Hello on the ridge.", text)
        self.assertNotIn("Come in from the cold.", text)
        self.assertIsInstance(self.world.active_dialog, PlaybackCursor)

        blank = dispatch(self.world, "")
        self.assertEqual(blank.message, "")
        self.assertIsInstance(self.world.active_dialog, PlaybackCursor)

        skipped = dispatch(self.world, "next")
        self.assertIn("Choose 1.", plain(skipped.message))
        self.assertNotIn("Come in from the cold.", plain(skipped.message))

        spoken = dispatch(self.world, "1")
        said = plain(spoken.message)
        self.assertIn("Hello on the ridge.", said)
        self.assertIn("Come in from the cold.", said)
        self.assertIn("End of Ridge Quiet.", said)
        self.assertIn("Later Words", said)
        self.assertIsNone(self.world.active_dialog)

        dialogs_after = self.world.conn.execute(
            "SELECT COUNT(*) AS c FROM dialogs"
        ).fetchone()["c"]
        instances_after = self.world.conn.execute(
            "SELECT COUNT(*) AS c FROM instances"
        ).fetchone()["c"]
        self.assertEqual(dialogs_after, dialogs_before)
        self.assertEqual(instances_after, instances_before)
        grants = self.world.conn.execute(
            "SELECT COUNT(*) AS c FROM dialog_nodes WHERE grant_ven_id IS NOT NULL"
        ).fetchone()["c"]
        self.assertEqual(int(grants), 0)

        second = dispatch(self.world, "talk cartographer")
        second_txt = plain(second.message)
        self.assertIn("You came back.", second_txt)
        self.assertIn("1. I kept the map.", second_txt)
        self.assertNotIn("ridge", second_txt.lower())

    def test_direct_open_before_the_first_is_finished(self) -> None:
        self._author_two()
        partner = _partner_id(self.world)
        scenes = self.world.list_dialogs_for_partner(partner)
        slug = self.world.dialog_slug_of(scenes[1])
        self.world.mode = "play"

        opened = dispatch(self.world, f"talk cartographer | {slug}")
        self.assertIn("You came back.", plain(opened.message))
        self.assertNotIn("ridge is quiet", plain(opened.message).lower())

        by_number = dispatch(self.world, "/fin")
        self.assertIn("unfinished", plain(by_number.message).lower())
        numbered = dispatch(self.world, "talk cartographer | 2")
        self.assertIn("You came back.", plain(numbered.message))
        done = dispatch(self.world, "1")
        self.assertIn("End of Later Words.", plain(done.message))
        self.assertIn("Ridge Quiet", plain(done.message))

        first = dispatch(self.world, "talk cartographer")
        self.assertIn("The ridge is quiet tonight.", plain(first.message))

    def test_lazy_compile_old_transcript(self) -> None:
        _write_scene(
            self.world,
            "Ridge Quiet",
            [
                ("them", "The ridge is quiet tonight."),
                ("you", "Hello on the ridge."),
            ],
        )
        partner = _partner_id(self.world)
        scene = self.world.list_dialogs_for_partner(partner)[0]
        self.world.conn.execute(
            "DELETE FROM dialog_edges WHERE dialog_id = ?", (scene["id"],)
        )
        self.world.conn.execute(
            "DELETE FROM dialog_nodes WHERE dialog_id = ?", (scene["id"],)
        )
        self.world.conn.commit()
        self.world.mode = "play"
        start = dispatch(self.world, "talk cartographer")
        self.assertIn("1. Hello on the ridge.", plain(start.message))
        nodes, _edges = self.world.load_dialog_graph(scene["id"])
        self.assertEqual(len(nodes), 2)
        self.assertTrue(all(n["grant_ven_id"] is None for n in nodes))
