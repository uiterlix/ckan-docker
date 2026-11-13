#!/bin/bash
# Create what ckanext-dprod needs (e.g. the data product managers group).
# Safe to run on every start: it only creates what is missing.
if [[ $CKAN__PLUGINS == *"dprod"* ]]; then
    echo "Running ckan dprod init"
    ckan -c "$CKAN_INI" dprod init
fi
