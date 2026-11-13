#!/bin/bash
# Write the scheming/DCAT settings from ckan.env into ckan.ini.
#
# Most settings in ckan.env are applied at runtime by the envvars plugin, but
# ckanext-scheming reads its schema settings before envvars runs, so these must be
# in ckan.ini itself. Without this, a fresh instance has no data-product type.
echo "Applying scheming/DCAT config to $CKAN_INI"
ckan config-tool "$CKAN_INI" \
  "scheming.dataset_schemas=${CKAN___SCHEMING__DATASET_SCHEMAS}" \
  "scheming.presets=${CKAN___SCHEMING__PRESETS}" \
  "ckanext.dcat.rdf.profiles=${CKANEXT__DCAT__RDF__PROFILES}"
