#!/bin/bash
# Compile ckanext-dprod's .po translation files into .mo files.
# Run after editing a .po file; commit both the .po and the .mo.
# Uses a throwaway container of the CKAN base image (it has polib), so it works
# whether the dev or the production stack is running (or neither).
set -euo pipefail
cd "$(dirname "$0")/.."

IMAGE=ckan/ckan-base:2.11
I18N=src/ckanext-dprod/ckanext/dprod/i18n

for po in "$I18N"/*/LC_MESSAGES/*.po; do
    mo="${po%.po}.mo"
    docker run --rm -i --entrypoint python3 "$IMAGE" -c "
import polib, sys
po = polib.pofile(sys.stdin.read())
untranslated = [e.msgid for e in po.untranslated_entries()]
if untranslated:
    print('Untranslated:', *untranslated, sep='\n  ', file=sys.stderr)
po.save_as_mofile('/tmp/out.mo')
print('%s: %d entries, %d%% translated' % (sys.argv[1], len(po), po.percent_translated()), file=sys.stderr)
sys.stdout.buffer.write(open('/tmp/out.mo', 'rb').read())
" "${po#$I18N/}" < "$po" > "$mo.tmp"
    mv "$mo.tmp" "$mo"
done
echo "Done. Load the new texts:"
echo "  dev:        bin/compose restart ckan-dev"
echo "  production: docker compose -f docker-compose.yml build ckan && docker compose -f docker-compose.yml up -d ckan"
