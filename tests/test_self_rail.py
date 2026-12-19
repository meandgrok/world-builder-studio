"""Office face keeps the always-on SELF rail."""

from __future__ import annotations

import inspect
import unittest

from world_studio import cli, self_ui
from world_studio.book import format_page_body


class SelfRailTests(unittest.TestCase):
    def test_cli_exports_self_width(self) -> None:
        self.assertTrue(hasattr(cli, "TUI_SELF_PANE_WIDTH"))

    def test_folio_body_has_no_line_numbers(self) -> None:
        body = format_page_body(
            page_index=0,
            page_count=1,
            title="Leaf",
            body="Alpha\nBeta",
            numbered=False,
        )
        self.assertNotIn("1  Alpha", body)
        self.assertIn("Alpha", body)
        src = inspect.getsource(self_ui.format_self_folio_body)
        self.assertIn("numbered=False", src)
        self.assertIn("self_save_leaf", dir(self_ui))
