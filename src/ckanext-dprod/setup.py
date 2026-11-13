from setuptools import setup, find_packages

setup(
    name="ckanext-dprod",
    version="0.1.0",
    description="DPROD (Data Product Ontology) data products for CKAN",
    packages=find_packages(),
    namespace_packages=["ckanext"],
    include_package_data=True,
    package_data={"ckanext.dprod": ["schemas/*.yaml", "templates/**/*.html", "public/**/*", "i18n/*/LC_MESSAGES/*.mo", "licenses/*.json"]},
    zip_safe=False,
    entry_points="""
        [ckan.plugins]
        dprod = ckanext.dprod.plugin:DprodPlugin

        [ckan.rdf.profiles]
        dcat_ap_nl = ckanext.dprod.dcat_profile:DcatApNlProfile
    """,
)
