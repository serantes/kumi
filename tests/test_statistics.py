"""Tests for filtering execution statistics."""

import json
import tempfile
import unittest
from pathlib import Path

from kumi.main import LauncherBackend


class StatisticsFilterTests(unittest.TestCase):
    """Verify the section filter of the execution statistics."""

    def setUp(self):
        """Record one command in each of two sections."""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.backend = LauncherBackend(Path(directory.name) / "config.json")
        sections = [
            {
                "title": title,
                "items": [{"type": "action", "command": command}],
            }
            for title, command in (("First", "true"), ("Second", "false"))
        ]
        self.backend.save_configuration_json(
            json.dumps({"sections": sections})
        )
        for command in ("true", "false"):
            self.backend.record_history({"command": command}, "")

    def commands(self, section_filter):
        """Return the commands listed for ``section_filter``."""
        stats = self.backend.get_execution_stats(section_filter)
        return sorted(item["command"] for item in stats)

    def test_all_includes_every_command(self):
        """Accept both "All" and the empty value sent by the interface."""
        for section_filter in ("All", ""):
            with self.subTest(section_filter=section_filter):
                self.assertEqual(
                    self.commands(section_filter), ["false", "true"]
                )

    def test_section_includes_only_its_commands(self):
        """Keep filtering by top-level section."""
        self.assertEqual(self.commands("First"), ["true"])


if __name__ == "__main__":
    unittest.main()
