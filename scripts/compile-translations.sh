#!/bin/bash
# Compile ckanext-dprod's .po translation files into .mo files.
# Run after editing a .po file; commit both the .po and the .mo.
# Uses the running dev container (it has polib); the container can't write
# to the ./src mount, so the .mo is built in /tmp and copied back.
set -euo pipefail
cd "$(dirname "$0")/.."

COMPOSE="docker compose -f docker-compose.dev.yml"
I18N=src/ckanext-dprod/ckanext/dprod/i18n

for po in "$I18N"/*/LC_MESSAGES/*.po; do
    lang_dir=$(dirname "$po")
    name=$(basename "$po" .po)
    in_container="/srv/app/src_extensions/${po#src/}"
    tmp="/tmp/${name}-$$.mo"
    $COMPOSE exec -T ckan-dev python3 -c "
import polib, sys
po = polib.pofile(sys.argv[1])
untranslated = [e.msgid for e in po.untranslated_entries()]
if untranslated:
    print('Untranslated:', *untranslated, sep='\n  ')
po.save_as_mofile(sys.argv[2])
print('%s: %d entries, %d%% translated' % (sys.argv[1].split('/i18n/')[1], len(po), po.percent_translated()))
" "$in_container" "$tmp"
    $COMPOSE cp "ckan-dev:$tmp" "$lang_dir/$name.mo"
    $COMPOSE exec -T -u root ckan-dev rm -f "$tmp"
done
echo "Done. Restart CKAN to load: $COMPOSE restart ckan-dev"
