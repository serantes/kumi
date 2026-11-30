"""Tests for the KDE-style translation helpers."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kumi import i18n

PO_DIR = Path(__file__).resolve().parents[1] / "po"


class PlaceholderTests(unittest.TestCase):
    """Verify untranslated text and KDE placeholders."""

    def setUp(self):
        """Use the untranslated English text."""
        with patch.dict(os.environ, {"LANGUAGE": "C"}):
            i18n.load_catalog()

    def tearDown(self):
        """Reload the catalog for the real environment on next use."""
        i18n._translations = None

    def test_fills_numbered_placeholders(self):
        """Replace %1 and %2 in any order and keep unknown ones."""
        self.assertEqual(i18n.i18n("%2 then %1 and %3", "a", "b"),
                         "b then a and %3")

    def test_plural_uses_count_as_first_argument(self):
        """Choose the plural form and pass the count as %1."""
        self.assertEqual(
            i18n.i18ncp("@label", "%1 execution", "%1 executions", 1),
            "1 execution",
        )
        self.assertEqual(
            i18n.i18ncp("@label", "%1 execution", "%1 executions", 4),
            "4 executions",
        )


@unittest.skipIf(shutil.which("msgfmt") is None, "msgfmt is not installed")
class SpanishCatalogTests(unittest.TestCase):
    """Verify the Spanish catalog through gettext."""

    def setUp(self):
        """Compile the Spanish catalog into a temporary locale directory."""
        self.temp_dir = tempfile.TemporaryDirectory()
        locale_dir = Path(self.temp_dir.name)
        target = locale_dir / "es" / "LC_MESSAGES"
        target.mkdir(parents=True)
        subprocess.run(
            ["msgfmt", "--check", "-o", str(target / "kumi.mo"),
             str(PO_DIR / "es" / "kumi.po")],
            check=True,
        )
        with patch.dict(os.environ, {"LANGUAGE": "es"}):
            i18n.load_catalog([locale_dir])

    def tearDown(self):
        """Forget the temporary catalog."""
        i18n._translations = None
        self.temp_dir.cleanup()

    def test_translates_with_context_and_arguments(self):
        """Translate a contextual message and fill its placeholder."""
        self.assertEqual(
            i18n.i18nc("@info:status %1 is an item name",
                       "Could not launch: %1", "Backup"),
            "No se pudo lanzar: Backup",
        )

    def test_translates_plurals(self):
        """Use the Spanish plural forms."""
        self.assertEqual(
            i18n.i18ncp("@label", "%1 execution", "%1 executions", 1),
            "1 ejecución",
        )
        self.assertEqual(
            i18n.i18ncp("@label", "%1 execution", "%1 executions", 3),
            "3 ejecuciones",
        )


@unittest.skipIf(shutil.which("msgfmt") is None, "msgfmt is not installed")
class GalicianCatalogTests(unittest.TestCase):
    """Verify the Galician catalog through gettext."""

    def setUp(self):
        """Compile the Galician catalog into a temporary locale directory."""
        self.temp_dir = tempfile.TemporaryDirectory()
        locale_dir = Path(self.temp_dir.name)
        target = locale_dir / "gl" / "LC_MESSAGES"
        target.mkdir(parents=True)
        subprocess.run(
            ["msgfmt", "--check", "-o", str(target / "kumi.mo"),
             str(PO_DIR / "gl" / "kumi.po")],
            check=True,
        )
        with patch.dict(os.environ, {"LANGUAGE": "gl"}):
            i18n.load_catalog([locale_dir])

    def tearDown(self):
        """Forget the temporary catalog."""
        i18n._translations = None
        self.temp_dir.cleanup()

    def test_translates_with_context_and_arguments(self):
        """Translate a contextual message and fill its placeholder."""
        self.assertEqual(
            i18n.i18nc("@info:status %1 is an item name",
                       "Could not launch: %1", "Backup"),
            "Non se puido lanzar: Backup",
        )

    def test_translates_plurals(self):
        """Use the Galician plural forms."""
        self.assertEqual(
            i18n.i18ncp("@label", "%1 execution", "%1 executions", 1),
            "1 execución",
        )
        self.assertEqual(
            i18n.i18ncp("@label", "%1 execution", "%1 executions", 3),
            "3 execucións",
        )


class SourceCatalogTests(unittest.TestCase):
    """Verify how a source checkout exposes its compiled catalogs."""

    def test_prepends_source_data_dir_once(self):
        """Add the checkout's data directory before the system ones."""
        with tempfile.TemporaryDirectory() as name:
            data_dir = Path(name)
            (data_dir / "locale").mkdir()
            with patch.object(i18n, "SOURCE_DATA_DIR", data_dir), \
                    patch.dict(os.environ, {"XDG_DATA_DIRS": "/usr/share"}):
                i18n.use_source_catalogs()
                i18n.use_source_catalogs()
                self.assertEqual(os.environ["XDG_DATA_DIRS"],
                                 f"{data_dir}:/usr/share")

    def test_leaves_environment_without_compiled_catalogs(self):
        """Keep XDG_DATA_DIRS unchanged when nothing was compiled."""
        with tempfile.TemporaryDirectory() as name:
            with patch.object(i18n, "SOURCE_DATA_DIR", Path(name)), \
                    patch.dict(os.environ, {"XDG_DATA_DIRS": "/usr/share"}):
                i18n.use_source_catalogs()
                self.assertEqual(os.environ["XDG_DATA_DIRS"], "/usr/share")


if __name__ == "__main__":
    unittest.main()
