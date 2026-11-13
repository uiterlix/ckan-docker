"""Demo content: four fictitious domains with DCAT-AP-NL datasets and data products.

Every dataset has distributions; at least one per dataset is provided by a data
service (dcat:accessService). All URLs and addresses use example.org (reserved for
examples). Everything is tagged "demo".

Run inside the CKAN container (safe to repeat; existing items are updated):
    docker compose -f docker-compose.dev.yml exec -T ckan-dev python3 - < scripts/demo_data.py
Remove everything again:
    docker compose -f docker-compose.dev.yml exec -T -e DEMO_REMOVE=1 ckan-dev python3 - < scripts/demo_data.py
"""
import os

from ckan.cli import load_config
from ckan.config.middleware import make_app

make_app(load_config(os.environ.get("CKAN_INI", "/srv/app/ckan.ini")))

import ckan.plugins.toolkit as tk  # noqa: E402

EU = "http://publications.europa.eu/resource/authority/"
THEME, ACCESS, FREQ, LANG = EU + "data-theme/", EU + "access-right/", EU + "frequency/", EU + "language/"
AVAIL, STATUS = EU + "planned-availability/", EU + "distribution-status/"
NL = LANG + "NLD"
BASE = "https://data.example.org"

DOMAINS = [
    ("inkoop", "Inkoop", "Inkoop van goederen en diensten: leveranciers, contracten en bestellingen."),
    ("support", "Support", "Klantenservice en technische ondersteuning: meldingen, oplostijden en tevredenheid."),
    ("verkoop", "Verkoop", "Verkoop en accountmanagement: omzet, klanten en pijplijn."),
    ("finance", "Finance", "Financiële administratie: grootboek, begroting en rapportages."),
]


def api(name, domain, title, label):
    """A REST data service distribution (dcat:accessService)."""
    return {
        "title": title,
        "endpoint_url": ["%s/%s/api/v1/%s" % (BASE, domain, name)],
        "endpoint_description": "%s/%s/api/v1/openapi.json" % (BASE, domain),
        "description": "REST-API (JSON) met filters en paginering voor %s." % label,
    }


def dataset(domain, name, title, notes, theme, access, licence, freq, tags, start, resources, contact=None, **extra):
    return dict({
        "name": name,
        "title": title,
        "notes": notes,
        "owner_org": domain,
        "private": False,
        "theme": [THEME + t for t in theme],
        "access_rights": ACCESS + access,
        "license_id": licence,
        "contact": [contact or {"name": "Team %s" % domain.capitalize(), "email": "%s-data@example.org" % domain}],
        "language": [NL],
        "frequency": FREQ + freq,
        "temporal_coverage": [{"start": start}],
        "url": "%s/%s/%s" % (BASE, domain, name),
        "tags": [{"name": t} for t in ["demo"] + tags],
        "resources": resources,
    }, **extra)


def dist(name, desc, fmt, mime, url, availability="STABLE", status="COMPLETED", service=None, **extra):
    r = {
        "name": name, "description": desc, "format": fmt, "mimetype": mime, "url": url,
        "availability": AVAIL + availability, "status": STATUS + status, "language": [NL],
    }
    if service:
        r["access_services"] = [service]
    r.update(extra)
    return r


DATASETS = [
    # --- Inkoop -----------------------------------------------------------------
    dataset("inkoop", "leveranciersregister", "Leveranciersregister",
            "Alle actieve leveranciers met KvK-nummer, categorie, contractstatus en beoordeling.",
            ["ECON"], "RESTRICTED", "niet_open", "WEEKLY", ["leveranciers", "contracten"], "2021-01-01",
            [dist("Leveranciers (CSV)", "Wekelijkse export van het leveranciersregister.", "CSV", "text/csv",
                  BASE + "/inkoop/leveranciers.csv", download_url=BASE + "/inkoop/leveranciers.csv"),
             dist("Leveranciers-API", "Actuele leveranciersgegevens via de inkoop-API.", "JSON", "application/json",
                  BASE + "/inkoop/api/v1/leveranciers",
                  service=api("leveranciers", "inkoop", "Inkoop-API", "leveranciers"))]),
    dataset("inkoop", "inkooporders", "Inkooporders",
            "Inkooporders per regel: artikelgroep, leverancier, bedrag en leverdatum.",
            ["ECON"], "NON_PUBLIC", "niet_open", "DAILY", ["bestellingen", "uitgaven"], "2022-01-01",
            [dist("Inkooporders (Parquet)", "Dagelijkse snapshot van alle orderregels.", "PARQUET",
                  "application/vnd.apache.parquet", BASE + "/inkoop/inkooporders.parquet", size=48_200_000),
             dist("Orders-API", "Orders opvragen per periode of leverancier.", "JSON", "application/json",
                  BASE + "/inkoop/api/v1/orders",
                  service=api("orders", "inkoop", "Inkoop-API", "inkooporders"))]),
    # --- Support -------------------------------------------------------------------
    dataset("support", "supportmeldingen", "Supportmeldingen",
            "Geanonimiseerde meldingen bij de servicedesk: categorie, prioriteit, kanaal en doorlooptijd.",
            ["GOVE", "TECH"], "PUBLIC", "naamsvermelding40", "DAILY", ["servicedesk", "tickets"], "2023-01-01",
            [dist("Meldingen (CSV)", "Dagelijkse export, zonder persoonsgegevens.", "CSV", "text/csv",
                  BASE + "/support/meldingen.csv", download_url=BASE + "/support/meldingen.csv"),
             dist("Meldingen-API", "Meldingen en statistieken via de support-API.", "JSON", "application/json",
                  BASE + "/support/api/v1/meldingen",
                  service=api("meldingen", "support", "Support-API", "supportmeldingen"))]),
    dataset("support", "klanttevredenheid", "Klanttevredenheid (CSAT)",
            "Maandelijkse klanttevredenheidsscores per kanaal en productlijn.",
            ["SOCI"], "PUBLIC", "cc0", "MONTHLY", ["tevredenheid", "kwaliteit"], "2022-06-01",
            [dist("CSAT per maand (XLSX)", "Rapportage per maand.", "XLSX",
                  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                  BASE + "/support/csat.xlsx", download_url=BASE + "/support/csat.xlsx"),
             dist("CSAT-dashboard-API", "Scores voor dashboards.", "JSON", "application/json",
                  BASE + "/support/api/v1/csat", availability="AVAILABLE",
                  service=api("csat", "support", "Support-API", "klanttevredenheid"))]),
    # --- Verkoop -----------------------------------------------------------------------
    dataset("verkoop", "omzet-per-regio", "Omzet per regio",
            "Omzet per maand per provincie en productgroep.",
            ["ECON", "REGI"], "PUBLIC", "naamsvermelding40", "MONTHLY", ["omzet", "regio"], "2020-01-01",
            [dist("Omzet per regio (CSV)", "Maandcijfers per provincie.", "CSV", "text/csv",
                  BASE + "/verkoop/omzet-regio.csv", download_url=BASE + "/verkoop/omzet-regio.csv"),
             dist("Omzet per regio (GeoJSON)", "Maandcijfers met provinciegrenzen.", "GEOJSON",
                  "application/geo+json", BASE + "/verkoop/omzet-regio.geojson"),
             dist("Verkoop-API", "Omzetcijfers opvragen per regio en periode.", "JSON", "application/json",
                  BASE + "/verkoop/api/v1/omzet",
                  service=api("omzet", "verkoop", "Verkoop-API", "omzet per regio"))]),
    dataset("verkoop", "klantsegmenten", "Klantsegmenten",
            "Indeling van klanten in segmenten op basis van branche, grootte en koopgedrag.",
            ["ECON"], "RESTRICTED", "niet_open", "QUARTERLY", ["klanten", "segmentatie"], "2023-01-01",
            [dist("Segmenten (Parquet)", "Kwartaalindeling per klant (gepseudonimiseerd).", "PARQUET",
                  "application/vnd.apache.parquet", BASE + "/verkoop/segmenten.parquet", status="DEVELOP",
                  availability="EXPERIMENTAL"),
             dist("Segmenten-API", "Segment van een klant opvragen.", "JSON", "application/json",
                  BASE + "/verkoop/api/v1/segmenten", status="DEVELOP", availability="EXPERIMENTAL",
                  service=api("segmenten", "verkoop", "Verkoop-API", "klantsegmenten"))]),
    # --- Finance -------------------------------------------------------------------------
    dataset("finance", "grootboekmutaties", "Grootboekmutaties",
            "Alle boekingen in het grootboek per dag, rekening en kostenplaats.",
            ["ECON"], "NON_PUBLIC", "niet_open", "DAILY", ["grootboek", "boekhouding"], "2019-01-01",
            [dist("Mutaties (CSV)", "Dagelijkse export van het grootboek.", "CSV", "text/csv",
                  BASE + "/finance/grootboek.csv"),
             dist("Grootboek-API", "Mutaties per periode, rekening of kostenplaats.", "JSON", "application/json",
                  BASE + "/finance/api/v1/grootboek",
                  service=api("grootboek", "finance", "Finance-API", "grootboekmutaties"))]),
    dataset("finance", "begroting-en-realisatie", "Begroting en realisatie",
            "Begroting en realisatie per kwartaal per afdeling, inclusief prognose.",
            ["ECON", "GOVE"], "PUBLIC", "cc0", "QUARTERLY", ["begroting", "rapportage"], "2021-01-01",
            [dist("Begroting en realisatie (XLSX)", "Kwartaalrapportage.", "XLSX",
                  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                  BASE + "/finance/begroting.xlsx", download_url=BASE + "/finance/begroting.xlsx"),
             dist("Begroting (JSON)", "Dezelfde cijfers als JSON.", "JSON", "application/json",
                  BASE + "/finance/begroting.json"),
             dist("Rapportage-API", "Cijfers per afdeling en kwartaal.", "JSON", "application/json",
                  BASE + "/finance/api/v1/begroting",
                  service=api("begroting", "finance", "Finance-API", "begroting en realisatie"))]),
]


# --- Domain "Gegevens": fictitious copies of external government sources -----------
# Clearly marked as fictitious: "(…, demo)" in the title, "Fictieve demodataset" in the
# description, links on example.org and our own contact point. Only the publisher/creator
# names and homepages refer to the real organisations.
EXTERNAL_DOMAIN = ("gegevens", "Gegevens", "Externe bronnen die wij gebruiken, zoals basisregistraties en open data van de overheid.")
NLD_AREA = [{"text": "Nederland", "uri": EU + "country/NLD"}]
GEGEVENS_CONTACT = {"name": "Team Gegevens", "email": "gegevens-data@example.org"}


def source(org, homepage):
    agent = [{"name": org, "url": homepage, "type": "http://purl.org/adms/publishertype/NationalAuthority"}]
    return {"publisher": agent, "creator": agent}


def ext(name, title, source_org, homepage, notes, theme, freq, tags, start, resources):
    return dataset("gegevens", name, "%s (%s, demo)" % (title, source_org),
                   "Fictieve demodataset met als bron %s. %s" % (source_org, notes),
                   theme, "PUBLIC", "cc0", freq, [source_org.lower()] + tags, start, resources,
                   contact=GEGEVENS_CONTACT, spatial_coverage=NLD_AREA, **source(source_org, homepage))


def svc(title, url, description_url, text):
    return {"title": title, "endpoint_url": [url], "endpoint_description": description_url, "description": text}


EXT = BASE + "/extern"
DATASETS += [
    # RDW
    ext("rdw-gekentekende-voertuigen", "Gekentekende voertuigen", "RDW", "https://www.rdw.nl",
        "Per kenteken: merk, handelsbenaming, voertuigsoort, brandstof en datum eerste toelating.",
        ["TRAN"], "DAILY", ["voertuigen", "kenteken"], "1990-01-01",
        [dist("Voertuigen (CSV)", "Volledige dagelijkse export.", "CSV", "text/csv",
              EXT + "/rdw/voertuigen.csv", download_url=EXT + "/rdw/voertuigen.csv", size=9_800_000_000),
         dist("Voertuigen-API", "Voertuiggegevens opvragen per kenteken.", "JSON", "application/json",
              EXT + "/rdw/api/voertuigen",
              service=svc("RDW Open Data-API (demo)", EXT + "/rdw/api/voertuigen", EXT + "/rdw/api/openapi.json",
                          "REST-API met filters op kenteken, merk en datum."))]),
    ext("rdw-apk-keuringen", "APK-keuringen", "RDW", "https://www.rdw.nl",
        "Uitgevoerde APK-keuringen met keuringsdatum, vervaldatum en geconstateerde gebreken.",
        ["TRAN"], "DAILY", ["apk", "voertuigen"], "2015-01-01",
        [dist("APK-keuringen (Parquet)", "Keuringen per jaar.", "PARQUET", "application/vnd.apache.parquet",
              EXT + "/rdw/apk.parquet"),
         dist("APK-API", "Keuringshistorie per kenteken.", "JSON", "application/json", EXT + "/rdw/api/apk",
              service=svc("RDW Open Data-API (demo)", EXT + "/rdw/api/apk", EXT + "/rdw/api/openapi.json",
                          "REST-API met keuringen per kenteken."))]),
    # UWV
    ext("uwv-ww-uitkeringen", "WW-uitkeringen per gemeente", "UWV", "https://www.uwv.nl",
        "Aantal lopende WW-uitkeringen per maand per gemeente, naar leeftijd en sector.",
        ["SOCI", "ECON"], "MONTHLY", ["werkloosheid", "uitkeringen"], "2018-01-01",
        [dist("WW per gemeente (CSV)", "Maandcijfers per gemeente.", "CSV", "text/csv",
              EXT + "/uwv/ww-gemeente.csv", download_url=EXT + "/uwv/ww-gemeente.csv"),
         dist("WW-cijfers-API", "Maandcijfers per gemeente en sector.", "JSON", "application/json",
              EXT + "/uwv/api/ww",
              service=svc("UWV Arbeidsmarktdata-API (demo)", EXT + "/uwv/api/ww", EXT + "/uwv/api/openapi.json",
                          "REST-API met maandcijfers."))]),
    ext("uwv-spanningsindicator", "Spanningsindicator arbeidsmarkt", "UWV", "https://www.uwv.nl",
        "Verhouding tussen vacatures en werkzoekenden per beroepsgroep en arbeidsmarktregio, per kwartaal.",
        ["ECON"], "QUARTERLY", ["arbeidsmarkt", "vacatures"], "2019-01-01",
        [dist("Spanningsindicator (XLSX)", "Kwartaaltabel per regio en beroepsgroep.", "XLSX",
              "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", EXT + "/uwv/spanning.xlsx",
              download_url=EXT + "/uwv/spanning.xlsx"),
         dist("Spanningsindicator-API", "Spanning per regio en beroepsgroep.", "JSON", "application/json",
              EXT + "/uwv/api/spanning",
              service=svc("UWV Arbeidsmarktdata-API (demo)", EXT + "/uwv/api/spanning", EXT + "/uwv/api/openapi.json",
                          "REST-API met kwartaalcijfers."))]),
    # Kadaster
    ext("kadaster-bag", "Basisregistratie Adressen en Gebouwen (BAG)", "Kadaster", "https://www.kadaster.nl",
        "Alle adressen, verblijfsobjecten, panden, openbare ruimten en woonplaatsen in Nederland.",
        ["REGI", "GOVE"], "DAILY", ["bag", "adressen", "gebouwen"], "2009-07-01",
        [dist("BAG (GeoPackage)", "Volledige extractie als GeoPackage.", "GPKG", "application/geopackage+sqlite3",
              EXT + "/kadaster/bag.gpkg", download_url=EXT + "/kadaster/bag.gpkg", size=7_500_000_000),
         dist("BAG WFS", "Panden en verblijfsobjecten als OGC Web Feature Service.", "XML", "application/gml+xml",
              EXT + "/kadaster/bag/wfs",
              service=svc("BAG WFS (demo)", EXT + "/kadaster/bag/wfs",
                          EXT + "/kadaster/bag/wfs?request=GetCapabilities&service=WFS", "OGC WFS 2.0.")),
         dist("BAG Individuele Bevragingen-API", "Adressen en panden opvragen per adres of ID.", "JSON",
              "application/hal+json", EXT + "/kadaster/bag/api",
              service=svc("BAG-API (demo)", EXT + "/kadaster/bag/api", EXT + "/kadaster/bag/api/openapi.yaml",
                          "REST-API (HAL+JSON)."))]),
    ext("kadaster-percelen", "Kadastrale percelen", "Kadaster", "https://www.kadaster.nl",
        "Kadastrale percelen met perceelnummer, kadastrale gemeente, sectie en grootte.",
        ["REGI"], "WEEKLY", ["percelen", "brk"], "2016-01-01",
        [dist("Percelen (GeoJSON)", "Percelen per gemeente.", "GEOJSON", "application/geo+json",
              EXT + "/kadaster/percelen.geojson"),
         dist("Percelen WMS", "Kaartlaag met kadastrale percelen.", "XML", "application/vnd.ogc.wms_xml",
              EXT + "/kadaster/percelen/wms",
              service=svc("Kadastrale kaart WMS (demo)", EXT + "/kadaster/percelen/wms",
                          EXT + "/kadaster/percelen/wms?request=GetCapabilities&service=WMS", "OGC WMS 1.3.0."))]),
]


def port(title, url, protocol, description=None):
    p = {"title": title, "endpoint_url": url, "protocol": protocol}
    if description:
        p["endpoint_description"] = description
    return p


# Data products link the datasets above (by name, resolved to ids), also across domains.
DATA_PRODUCTS = [
    {"name": "leveranciersprestaties", "title": "Leveranciersprestaties", "owner_org": "inkoop",
     "notes": "Prestaties per leverancier: levertijd, prijsontwikkeling en uitgaven, gecombineerd uit inkoop en grootboek.",
     "purpose": "Inkopers en contractmanagers kunnen leveranciers objectief vergelijken bij aanbestedingen en contractgesprekken.",
     "data_product_owner": "Productowner Inkoopdata", "domain": BASE + "/domein/inkoop", "lifecycle_status": "consume",
     "inputs": ["leveranciersregister", "inkooporders", "grootboekmutaties"], "outputs": ["leveranciersregister"],
     "input_ports": [port("Orderstroom", "kafka://events.example.org/inkoop.orders", "kafka")],
     "output_ports": [port("Leveranciersprestaties-API", BASE + "/inkoop/api/v1/prestaties", "https",
                           BASE + "/inkoop/api/v1/openapi.json")],
     "tags": ["leveranciers", "spend"]},
    {"name": "servicekwaliteit", "title": "Servicekwaliteit", "owner_org": "support",
     "notes": "Doorlooptijden, first-time-fix en klanttevredenheid per kanaal en productlijn.",
     "purpose": "Teamleiders sturen op servicekwaliteit en zien direct welke kanalen of producten aandacht nodig hebben.",
     "data_product_owner": "Productowner Supportdata", "domain": BASE + "/domein/support", "lifecycle_status": "deploy",
     "inputs": ["supportmeldingen", "klanttevredenheid"], "outputs": ["klanttevredenheid"],
     "input_ports": [port("Servicedesk-export", "sftp://sftp.example.org/support/export", "sftp")],
     "output_ports": [port("Servicekwaliteit-API", BASE + "/support/api/v1/kwaliteit", "https",
                           BASE + "/support/api/v1/openapi.json")],
     "tags": ["kwaliteit", "servicedesk"]},
    {"name": "klant-360", "title": "Klant 360", "owner_org": "verkoop",
     "notes": "Eén beeld van de klant: segment, omzet, supportmeldingen en tevredenheid.",
     "purpose": "Accountmanagers bereiden klantgesprekken voor met alle relevante informatie op één plek.",
     "data_product_owner": "Productowner Klantdata", "domain": BASE + "/domein/verkoop", "lifecycle_status": "build",
     "inputs": ["klantsegmenten", "omzet-per-regio", "supportmeldingen", "klanttevredenheid"],
     "outputs": ["klantsegmenten"],
     "input_ports": [port("CRM-koppeling", "jdbc:postgresql://crm.example.org/verkoop", "jdbc")],
     "output_ports": [port("Klant 360-API", BASE + "/verkoop/api/v1/klant360", "graphql",
                           BASE + "/verkoop/api/v1/schema.graphql")],
     "tags": ["klanten", "crm"]},
    {"name": "financieel-dashboard", "title": "Financieel dashboard", "owner_org": "finance",
     "notes": "Kwartaalcijfers: begroting tegenover realisatie, met uitgaven per leverancier en omzet per regio.",
     "purpose": "Directie en controllers volgen de financiële stand van zaken en sturen bij op afwijkingen.",
     "data_product_owner": "Productowner Financiële data", "domain": BASE + "/domein/finance", "lifecycle_status": "design",
     "inputs": ["grootboekmutaties", "inkooporders", "omzet-per-regio"], "outputs": ["begroting-en-realisatie"],
     "input_ports": [port("Grootboek-koppeling", BASE + "/finance/api/v1/grootboek", "https")],
     "output_ports": [port("Rapportage-API", BASE + "/finance/api/v1/dashboard", "https",
                           BASE + "/finance/api/v1/openapi.json"),
                      port("Rapportage (SPARQL)", BASE + "/finance/sparql", "sparql")],
     "tags": ["dashboard", "rapportage"]},
]


def data_product_dict(p, ids):
    d = {k: v for k, v in p.items() if k not in ("inputs", "outputs", "tags")}
    d.update({
        "type": "data-product",
        "private": False,
        "input_datasets": [ids[n] for n in p["inputs"]],
        "output_datasets": [ids[n] for n in p["outputs"]],
        "tags": [{"name": t} for t in ["demo"] + p["tags"]],
    })
    return d


def main():
    site_user = tk.get_action("get_site_user")({"ignore_auth": True}, {})["name"]
    ctx = lambda: {"ignore_auth": True, "user": site_user}  # noqa: E731

    if os.environ.get("DEMO_REMOVE"):
        for d in DATA_PRODUCTS + DATASETS:
            try:
                tk.get_action("dataset_purge")(ctx(), {"id": d["name"]})
                print("removed dataset", d["name"])
            except tk.ObjectNotFound:
                pass
        for name, _, _ in DOMAINS:
            try:
                tk.get_action("organization_purge")(ctx(), {"id": name})
                print("removed domain", name)
            except tk.ObjectNotFound:
                pass
        return

    for name, title, description in DOMAINS + [EXTERNAL_DOMAIN]:
        try:
            org = tk.get_action("organization_show")(ctx(), {"id": name})
            if not (org.get("description") or "").strip():
                tk.get_action("organization_patch")(ctx(), {"id": name, "description": description})
                print("domain description set:", name)
            else:
                print("domain exists:", name)
        except tk.ObjectNotFound:
            tk.get_action("organization_create")(ctx(), {"name": name, "title": title, "description": description})
            print("created domain:", name)

    for d in DATASETS:
        try:
            existing = tk.get_action("package_show")(ctx(), {"id": d["name"]})
            tk.get_action("package_update")(ctx(), dict(d, id=existing["id"]))
            print("updated dataset:", d["name"])
        except tk.ObjectNotFound:
            tk.get_action("package_create")(ctx(), d)
            print("created dataset:", d["name"])

    ids = {d["name"]: tk.get_action("package_show")(ctx(), {"id": d["name"]})["id"] for d in DATASETS}
    for p in DATA_PRODUCTS:
        d = data_product_dict(p, ids)
        try:
            existing = tk.get_action("package_show")(ctx(), {"id": p["name"]})
            tk.get_action("package_update")(ctx(), dict(d, id=existing["id"]))
            print("updated data product:", p["name"])
        except tk.ObjectNotFound:
            tk.get_action("package_create")(ctx(), d)
            print("created data product:", p["name"])


main()
