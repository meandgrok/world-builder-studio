"""Opening screen: which file the ROM launcher hands to world_studio."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


def _launcher():
    path = Path(__file__).resolve().parents[1] / "prod" / "run-in-deck-host.py"
    spec = importlib.util.spec_from_file_location("run_in_deck_host", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class OpeningScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = _launcher()

    def test_save_stem_strips_world_suffix(self) -> None:
        self.assertEqual(self.mod.save_stem(Path("seed.world.db")), "seed")
        self.assertEqual(self.mod.save_stem(Path("My Game.world.db")), "My_Game")

    def test_lists_match_create_files_to_saves(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            worlds = root / "worlds"
            saves = root / "saves"
            worlds.mkdir()
            author = worlds / "seed.world.db"
            author.write_bytes(b"")
            other = worlds / "tavern.world.db"
            other.write_bytes(b"")
            play = saves / "seed"
            play.mkdir(parents=True)
            (play / "current.play.db").write_bytes(b"")
            orphan = saves / "gone"
            orphan.mkdir()
            (orphan / "current.play.db").write_bytes(b"")

            files = self.mod.list_create_files(worlds)
            self.assertEqual([p.name for p in files], ["seed.world.db", "tavern.world.db"])
            paired = self.mod.list_saved_games(saves, worlds)
            self.assertEqual(len(paired), 2)
            by_folder = {play_db.parent.name: author for play_db, author in paired}
            self.assertEqual(by_folder["seed"], author)
            self.assertIsNone(by_folder["gone"])

    def test_new_path_and_launch_args(self) -> None:
        worlds = Path("C:/worlds")
        self.assertEqual(
            self.mod.new_world_path(worlds, "Ridge Night"),
            worlds / "Ridge_Night.world.db",
        )
        self.assertIsNone(self.mod.new_world_path(worlds, "   "))
        world = worlds / "seed.world.db"
        self.assertEqual(
            self.mod.launch_argv("studio", world),
            ["-m", "world_studio", "--textual", "--world", str(world)],
        )
        self.assertIn("--play", self.mod.launch_argv("play", world))
        self.assertNotIn("--continue", self.mod.launch_argv("play", world))
        cont = self.mod.launch_argv("continue", world)
        self.assertIn("--continue", cont)
        self.assertIn("--play", cont)
        new = self.mod.launch_argv("new", worlds / "blank.world.db", "empty")
        self.assertEqual(new[-2:], ["--seed", "empty"])
