"""Install the data files and compile the translation catalogs.

The project metadata lives in pyproject.toml. This file lists the desktop
entry, icons and gettext catalogs; data files go here because their list
depends on the available translations. ``po/<lang>/kumi.po`` is compiled
with ``msgfmt`` into ``share/locale/<lang>/LC_MESSAGES/kumi.mo``, the
location KI18n searches.
"""

import subprocess
from pathlib import Path

from setuptools import Command, setup
from setuptools.command.build import build

ROOT = Path(__file__).resolve().parent
PO_DIR = ROOT / "po"
MO_DIR = Path("build") / "share" / "locale"


class BuildTranslations(Command):
    """Compile ``po/<lang>/kumi.po`` files with msgfmt."""

    description = "compile translation catalogs"
    user_options: list = []

    def initialize_options(self) -> None:
        """Set no options."""

    def finalize_options(self) -> None:
        """Set no options."""

    def run(self) -> None:
        """Compile every catalog into the build directory."""
        for po in sorted(PO_DIR.glob("*/kumi.po")):
            target = ROOT / MO_DIR / po.parent.name / "LC_MESSAGES"
            target.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                ["msgfmt", "--check", "-o", str(target / "kumi.mo"), str(po)],
                check=True,
            )


build.sub_commands.insert(0, ("build_translations", None))

setup(
    cmdclass={"build_translations": BuildTranslations},
    data_files=[
        ("share/applications", ["data/applications/kumi.desktop"]),
        ("share/icons/hicolor/scalable/apps", ["src/kumi/icons/kumi.svg"]),
        (
            "share/icons/hicolor/symbolic/apps",
            ["src/kumi/icons/kumi-symbolic.svg"],
        ),
        *(
            (
                f"share/locale/{po.parent.name}/LC_MESSAGES",
                [str(MO_DIR / po.parent.name / "LC_MESSAGES" / "kumi.mo")],
            )
            for po in sorted(PO_DIR.glob("*/kumi.po"))
        ),
    ],
)
