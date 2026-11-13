"""RDF profile `dcat_ap_nl`: DCAT-AP-NL 3.0 additions on top of euro_dcat_ap_3.

Use after the standard profiles:
    ckanext.dcat.rdf.profiles = euro_dcat_ap_3 euro_dcat_ap_scheming dcat_ap_nl

- dct:format: CKAN format codes (e.g. "CSV") become EU File Type NAL URIs, as
  DCAT-AP-NL requires that value list.
- dct:creator (mandatory in DCAT-AP-NL): when empty, the publisher is used.
"""
from rdflib import URIRef, Literal

from ckanext.dcat.profiles.base import RDFProfile, DCAT, DCT

FILE_TYPE = "http://publications.europa.eu/resource/authority/file-type/"


class DcatApNlProfile(RDFProfile):

    def graph_from_dataset(self, dataset_dict, dataset_ref):
        g = self.g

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
