# Aanpassingen op deze CKAN-installatie

Deze repo is gebaseerd op [ckan/ckan-docker](https://github.com/ckan/ckan-docker).
Alles wat deze installatie eigen maakt staat hieronder. **Vuistregel:** alles staat in
git, als code of als omgevingsvariabele. Nooit `ckan.ini` met de hand aanpassen: dat
bestand staat in een Docker-volume en is weg op een nieuwe installatie.

## Waar staat wat

| Wat | Waar |
|---|---|
| Eigen extensie (dataproducten, opmaak, zoeken, Nederlandse teksten) | `src/ckanext-dprod/` |
| Kleuren, lettertype, alle opmaak | `src/ckanext-dprod/ckanext/dprod/public/dprod/theme.css` (variabelen bovenaan) |
| Paginalayout: header, footer, homepage | `src/ckanext-dprod/ckanext/dprod/templates/` |
| Zoeken met categoriekeuze (`/zoeken`) | `templates/dprod/` + `search_view` in `plugin.py` |
| Formulier dataproduct | `schemas/data_product.yaml` |
| Formulier dataset (DCAT-AP-NL 3.0, 4 stappen) | `schemas/dataset.yaml` |
| DCAT-AP-NL-aanvullingen op de RDF-export | `dcat_profile.py` (profiel `dcat_ap_nl`) |
| Licentielijst (Geonovum DCAT-AP-NL) | `licenses/dcat-ap-nl.json` (vervangt CKAN's eigen lijst) |
| Nederlandse teksten | `ckanext/dprod/i18n/nl/LC_MESSAGES/ckanext-dprod.po` (+ gecompileerde `.mo`) |
| Rechten dataproductmanagers | `plugin.py` (`is_data_product_manager`) |
| CKAN-configuratie (plugins, schema's, taal, zoeken) | `ckan.env` (in git) |
| Wachtwoorden, tokens, site-URL, poorten | `.env` (**niet** in git; voorbeeld: `.env.example`) |
| Versies van ckanext-dcat en ckanext-scheming | `ckan/Dockerfile` en `ckan/Dockerfile.dev` (vaste commits) |
| Opstartscripts | `ckan/docker-entrypoint.d/` |
| Translations compileren | `scripts/compile-translations.sh` |

Lokale klonen van andere extensies (om in te lezen) horen in `local/` (genegeerd door
git), **niet** in `src/`: alles in `src/` wordt in de container geïnstalleerd.

### Opstartscripts (`ckan/docker-entrypoint.d/`)

- `10_scheming.sh` schrijft de scheming/DCAT-instellingen uit `ckan.env` naar
  `ckan.ini`. Nodig omdat ckanext-scheming die instellingen leest vóórdat de
  envvars-plugin ze toepast; zonder dit script bestaat het type `data-product` niet.
- `20_dprod_init.sh` draait `ckan dprod init`: maakt de groep
  `data-product-managers` aan als die nog niet bestaat. Veilig bij elke start.

## Opnieuw opbouwen op een schone machine (ontwikkelomgeving)

1. Repo clonen.
2. `cp .env.example .env` en vul wachtwoorden, `CKAN_SITE_URL` en poorten in.
   **Let op:** `CKAN_SYSADMIN_PASSWORD` moet minstens 8 tekens zijn, anders wordt de
   beheerder niet aangemaakt en start CKAN niet (de datapusher-token kan dan niet
   worden gemaakt).
3. Bouwen, extensies uit `src/` installeren, starten:

   ```
   bin/compose build
   bin/install_src
   bin/compose up -d
   ```

4. Log in als beheerder, maak de domeinen (organisaties) aan en voeg
   dataproductmanagers toe aan de groep `data-product-managers`.

Inhoud (datasets, dataproducten, gebruikers) is data, geen configuratie: die zit
niet in deze repo. Maak daarvan aparte back-ups (`pg_dump` of `ckanapi dump`).

**Testen zonder je eigen omgeving te raken:** start een tweede stack met een eigen
projectnaam en poort, en ruim die daarna op:

```
export COMPOSE_PROJECT_NAME=ckantest CKAN_PORT_HOST=5001
bin/compose build && bin/install_src && bin/compose up -d
# ... controleren op http://localhost:5001 ...
bin/compose down -v
```

## Productie

`docker-compose.yml` bouwt `ckan/Dockerfile`. Dat installeert de vaste versies van
dcat en scheming, en kopieert `src/ckanext-dprod` het image in (via de build-context
`extensions` in `docker-compose.yml`). CKAN draait dan onder uWSGI (2 processen, geen
debugmodus) en is merkbaar sneller dan de ontwikkelversie.

CKAN luistert op poort `CKAN_PORT_HOST` (5000) voor een externe reverse proxy die
HTTPS afhandelt (ckan.uiterlix.nl). De meegeleverde nginx op 8443 heeft een
self-signed certificaat en is daarvoor niet nodig.

Dev en productie gebruiken dezelfde volumes (database, Solr, bestanden), dus wisselen
kan zonder dataverlies. Draai nooit beide tegelijk en gebruik nooit `down -v`.

```
# van dev naar productie
bin/compose down
docker compose -f docker-compose.yml build ckan
docker compose -f docker-compose.yml up -d

# na een wijziging in src/ckanext-dprod (templates, CSS, Python, vertalingen)
docker compose -f docker-compose.yml build ckan && docker compose -f docker-compose.yml up -d ckan

# terug naar dev (wijzigingen direct zichtbaar na een herstart)
docker compose -f docker-compose.yml down
bin/compose up -d
```

Het basisimage draait als gebruiker `ckan`; de `Dockerfile` installeert daarom als
`root` en schakelt daarna terug.

## Veelvoorkomende wijzigingen

- **Huisstijl:** pas de variabelen bovenaan `theme.css` aan. Logo en naam via
  `CKAN__SITE_LOGO`, `CKAN__SITE_TITLE` en `CKAN__SITE_DESCRIPTION` in `ckan.env`.
- **Tekst wijzigen of toevoegen:** in templates altijd `{{ _('English text') }}`
  gebruiken, de Nederlandse vertaling in het `.po`-bestand zetten, dan
  `scripts/compile-translations.sh` draaien (werkt met dev, productie of niets draaiend) en CKAN herstarten of, in productie, opnieuw bouwen. `.po` en `.mo` allebei
  committen.
- **Veld toevoegen aan een formulier:** in `schemas/dataset.yaml` of
  `schemas/data_product.yaml`, met labels als `{nl: ..., en: ...}`.
- **Instelling in `ckan.env` of `.env` gewijzigd:** `bin/compose up -d` (maakt de
  container opnieuw aan); een herstart alleen leest deze bestanden niet opnieuw in.
- **Template, CSS of Python gewijzigd:** in dev is `bin/compose restart ckan-dev` genoeg; in productie het image opnieuw bouwen (zie Productie).
- **dcat of scheming upgraden:** commit aanpassen in beide Dockerfiles, opnieuw bouwen,
  en de formulieren voor dataset en dataproduct opnieuw testen. `schemas/dataset.yaml`
  is gebaseerd op dcat's `dcat_ap_full.yaml`: vergelijk de veldnamen met de nieuwe versie.

## DCAT-AP-NL

Datasets volgen [DCAT-AP-NL 3.0](https://docs.geostandaarden.nl/dcat/dcat-ap-nl30/)
(Geonovum, vastgesteld 26 mei 2025). RDF-export: `/dataset/<naam>.ttl` (of `.rdf`, `.jsonld`),
de hele catalogus via `/catalog.ttl`.

- **Alle verplichte velden staan op stap 1** van het formulier ("Basisgegevens").
  scheming slaat na stap 1 een concept op en dwingt verplichte velden ook bij concepten af;
  verplichte velden op latere stappen zouden stap 1 blokkeren.
- **Verplicht, maar automatisch bij export als het leeg is:** `dct:identifier` (CKAN-id),
  `dct:publisher` (het domein), `dct:creator` (de uitgever), licentie per distributie
  (die van de dataset, via `CKANEXT__DCAT__RESOURCE__INHERIT__LICENSE`).
- **Waardelijsten** zijn keuzelijsten met de officiële URI's (EU Vocabularies, Geonovum-licenties).
  Taal, frequentie en bestandsformaten bevatten een selectie; uitbreiden in `dataset.yaml`
  (formaten: de code uit de EU File Type-lijst, het profiel maakt er een URI van).
- **RDF-profielen:** `euro_dcat_ap_3 dcat_ap_nl`. Voeg `euro_dcat_ap_scheming` níet toe:
  zit al in `euro_dcat_ap_3`, en dubbel opnemen geeft dubbele contactpunten e.d.
- Het contactpunt wordt gecontroleerd door de validator `dprod_contact_required`
  (scheming's `required` werkt niet op herhaalvelden).
