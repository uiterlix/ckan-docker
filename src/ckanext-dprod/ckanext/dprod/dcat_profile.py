"""RDF profile `dcat_ap_nl`: DCAT-AP-NL 3.0 additions on top of euro_dcat_ap_3.

Use after the standard profiles:
    ckanext.dcat.rdf.profiles = euro_dcat_ap_3 euro_dcat_ap_scheming dcat_ap_nl

- dct:format: CKAN format codes (e.g. "CSV") become EU File Type NAL URIs, as
  DCAT-AP-NL requires that value list.
- dct:creator (mandatory in DCAT-AP-NL): when empty, the publisher is used.
- foaf:page / dct:conformsTo on the dataset are stored as {uri, title} items.
  They are written the DCAT way, with the label on the linked resource:
      <dataset> foaf:page <https://ex.org/guide> .
      <https://ex.org/guide> a foaf:Document ; dct:title "Gebruikershandleiding" .
  and read back the same way on import.
"""
import json

from rdflib import URIRef, Literal
from rdflib.namespace import RDF

from ckanext.dcat.profiles.base import RDFProfile, URIRefOrLiteral, DCAT, DCT, FOAF

FILE_TYPE = "http://publications.europa.eu/resource/authority/file-type/"

# dataset field -> (predicate, class of the linked resource)
LABELED_LINKS = {
    "documentation": (FOAF.page, FOAF.Document),
    "conforms_to": (DCT.conformsTo, DCT.Standard),
}


def labeled_link_items(value):
    """Normalise a labeled-link field value to a list of {uri, title} dicts.

    Accepts a list (of dicts or plain strings, the pre-label format), or that
    list as a JSON string (as it may come from extras)."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            value = [value]
    items = []
    for item in value or []:
        if isinstance(item, dict):
            uri, title = (item.get("uri") or "").strip(), (item.get("title") or "").strip()
        else:
            uri, title = str(item).strip(), ""
        if uri:
            items.append({"uri": uri, "title": title})
    return items


class DcatApNlProfile(RDFProfile):

    def parse_dataset(self, dataset_dict, dataset_ref):
        # euro_dcat_ap_* put these in extras as a JSON list of URIs; replace
        # that with {uri, title} items, taking the label from dct:title.
        for key, (predicate, _cls) in LABELED_LINKS.items():
            items = []
            for obj in self.g.objects(dataset_ref, predicate):
                title = ""
                if not isinstance(obj, Literal):
                    title = self._object_value(obj, DCT.title) or ""
                items.append({"uri": str(obj), "title": title})
            dataset_dict["extras"] = [
                e for e in dataset_dict.get("extras", []) if e["key"] != key
            ]
            if items:
                dataset_dict[key] = items
        return dataset_dict

    def graph_from_dataset(self, dataset_dict, dataset_ref):
        g = self.g

        # labeled links: replace what euro_dcat_ap_* wrote (it treats each
        # item as a plain value) with the URI + dct:title on that resource
        for key, (predicate, cls) in LABELED_LINKS.items():
            value = self._get_dict_value(dataset_dict, key)
            if not value:
                continue
            g.remove((dataset_ref, predicate, None))
            for item in labeled_link_items(value):
                obj = URIRefOrLiteral(item["uri"])
                g.add((dataset_ref, predicate, obj))
                if isinstance(obj, URIRef):
                    g.add((obj, RDF.type, cls))
                    if item["title"]:
                        g.add((obj, DCT.title, Literal(item["title"])))

        # creator falls back to publisher
        if not list(g.objects(dataset_ref, DCT.creator)):
            for publisher in g.objects(dataset_ref, DCT.publisher):
                g.add((dataset_ref, DCT.creator, publisher))

        # CKAN format codes -> EU File Type URIs
        for distribution in g.objects(dataset_ref, DCAT.distribution):
            for fmt in list(g.objects(distribution, DCT["format"])):
                code = None
                if isinstance(fmt, Literal):
                    code = str(fmt)
                elif not isinstance(fmt, URIRef):  # blank node with rdfs:label
                    labels = [str(o) for o in g.objects(fmt, None) if isinstance(o, Literal)]
                    code = labels[0] if labels else None
                if code and code.replace("_", "").isalnum():
                    g.remove((distribution, DCT["format"], fmt))
                    g.add((distribution, DCT["format"], URIRef(FILE_TYPE + code.upper())))

    def graph_from_catalog(self, catalog_dict, catalog_ref):
        pass
