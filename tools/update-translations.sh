#!/usr/bin/env bash
# Update po/kumi.pot, merge it into every po/<lang>/kumi.po and compile the
# catalogs into build/share/locale, where Kumi finds them when it runs from
# the source tree.
#
# Start a new language with:
#   msginit -i po/kumi.pot -l <lang> -o po/<lang>/kumi.po
set -euo pipefail
cd "$(dirname "$0")/.."

export XGETTEXT="xgettext --from-code=UTF-8 --add-comments=i18n: \
  --package-name=kumi --msgid-bugs-address=kumi \
  -ki18n:1 -ki18nc:1c,2 -ki18np:1,2 -ki18ncp:1c,2,3 \
  -kxi18n:1 -kxi18nc:1c,2 -kxi18np:1,2 -kxi18ncp:1c,2,3"
export podir=po
bash Messages.sh

for po in po/*/kumi.po; do
    [ -e "$po" ] || continue
    lang=$(basename "$(dirname "$po")")
    msgmerge --quiet --update --backup=none "$po" po/kumi.pot
    mkdir -p "build/share/locale/$lang/LC_MESSAGES"
    msgfmt --check -o "build/share/locale/$lang/LC_MESSAGES/kumi.mo" "$po"
done
