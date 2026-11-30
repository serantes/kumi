#!/usr/bin/env bash
# Extract translatable messages into $podir/kumi.pot.
#
# KDE's scripty runs this script with $XGETTEXT and $podir defined. To run it
# locally, use tools/update-translations.sh.
cd "$(dirname "$0")" || exit 1
$XGETTEXT -L Python $(find src -name '*.py' | sort) -o "$podir/kumi.pot"
$XGETTEXT -j -L JavaScript $(find src -name '*.qml' | sort) -o "$podir/kumi.pot"
