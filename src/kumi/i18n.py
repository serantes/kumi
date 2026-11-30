"""Translate user-visible text following KDE conventions.

QML uses KI18n (``org.kde.ki18n``) and Python reads the same gettext
catalogs, so both share the ``kumi`` domain, the KDE semantic contexts and
the ``%1`` placeholders. Catalogs are looked up like KI18n does, in
``<data dir>/locale/<language>/LC_MESSAGES/kumi.mo`` for each XDG data
directory. The language comes from the environment (``LANGUAGE``,
``LC_ALL``, ``LC_MESSAGES``, ``LANG``).
"""

import gettext
import os
import re
from pathlib import Path
from typing import List, Optional, Sequence

DOMAIN = "kumi"

# Catalogs compiled by tools/update-translations.sh in a source checkout.
_SOURCE_ROOT = Path(__file__).resolve().parents[2]
SOURCE_DATA_DIR = _SOURCE_ROOT / "build" / "share"

_DEFAULT_DATA_DIRS = "/usr/local/share:/usr/share"
_PLACEHOLDER = re.compile(r"%(\d+)")
_translations: Optional[gettext.NullTranslations] = None


def _data_dirs() -> List[Path]:
    """Return the XDG data directories in lookup order."""
    data_home = os.environ.get("XDG_DATA_HOME") or str(
        Path.home() / ".local" / "share"
    )
    data_dirs = os.environ.get("XDG_DATA_DIRS") or _DEFAULT_DATA_DIRS
    return [Path(data_home)] + [
        Path(path) for path in data_dirs.split(":") if path
    ]


def use_source_catalogs() -> None:
    """Let KI18n and gettext find catalogs compiled in a source checkout.

    Prepend the checkout's data directory to ``XDG_DATA_DIRS``. Call it
    before creating the application, and only when the directory exists, so
    installed copies keep the environment unchanged.
    """
    if not (SOURCE_DATA_DIR / "locale").is_dir():
        return
    current = os.environ.get("XDG_DATA_DIRS") or _DEFAULT_DATA_DIRS
    paths = current.split(":")
    if str(SOURCE_DATA_DIR) not in paths:
        os.environ["XDG_DATA_DIRS"] = ":".join([str(SOURCE_DATA_DIR), *paths])


def load_catalog(
    locale_dirs: Optional[Sequence[Path]] = None,
) -> gettext.NullTranslations:
    """Load and return the catalog for the current language.

    Search ``locale_dirs``, or the ``locale`` directory of each XDG data
    directory, and fall back to the untranslated English text.
    """
    global _translations
    if locale_dirs is None:
        locale_dirs = [path / "locale" for path in _data_dirs()]
    for locale_dir in locale_dirs:
        if gettext.find(DOMAIN, str(locale_dir)):
            _translations = gettext.translation(DOMAIN, str(locale_dir))
            break
    else:
        _translations = gettext.NullTranslations()
    return _translations


def _catalog() -> gettext.NullTranslations:
    """Return the loaded catalog, loading it on first use."""
    return _translations if _translations is not None else load_catalog()


def _substitute(text: str, args: Sequence[object]) -> str:
    """Replace ``%1``, ``%2``... in ``text`` with ``args``."""

    def replace(match: re.Match) -> str:
        """Return the argument for one placeholder, or keep it."""
        index = int(match[1])
        if 0 < index <= len(args):
            return str(args[index - 1])
        return match[0]

    return _PLACEHOLDER.sub(replace, text)


def i18n(text: str, *args: object) -> str:
    """Translate ``text`` and fill its placeholders."""
    return _substitute(_catalog().gettext(text), args)


def i18nc(context: str, text: str, *args: object) -> str:
    """Translate ``text`` in ``context`` and fill its placeholders."""
    return _substitute(_catalog().pgettext(context, text), args)


def i18np(singular: str, plural: str, count: int, *args: object) -> str:
    """Translate a plural message; ``%1`` is ``count``."""
    return _substitute(
        _catalog().ngettext(singular, plural, count), (count, *args)
    )


def i18ncp(
    context: str, singular: str, plural: str, count: int, *args: object
) -> str:
    """Translate a plural message in ``context``; ``%1`` is ``count``."""
    return _substitute(
        _catalog().npgettext(context, singular, plural, count),
        (count, *args),
    )


def setup_qml_context(engine) -> None:
    """Make the ``KI18n`` QML singleton translate in Kumi's domain.

    This is the Python equivalent of KDE's
    ``KLocalization::setupLocalizedContext()``. Call it before loading any
    QML that uses ``KI18n``.

    Raise ``RuntimeError`` if the KI18n QML module is not installed.
    """
    from PySide6.QtCore import QLibrary, QUrl
    from PySide6.QtQml import QQmlComponent

    # Load the library in the GUI thread before the QML type loader does:
    # it creates a QObject that filters application events, which must live
    # in this thread.
    QLibrary("KF6I18nQml", 6).load()

    component = QQmlComponent(engine)
    component.setData(
        b"import org.kde.ki18n\n"
        b'KI18nContext { translationDomain: "' + DOMAIN.encode() + b'" }',
        QUrl(),
    )
    context = component.create()
    if context is None:
        raise RuntimeError(
            "KI18n QML module not available: " + component.errorString()
        )
    context.setParent(engine)
    engine.rootContext().setContextObject(context)
