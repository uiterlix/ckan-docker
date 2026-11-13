import json
import logging

import ckan.plugins as p
import ckan.plugins.toolkit as tk
from ckan.lib.plugins import DefaultTranslation

log = logging.getLogger(__name__)

DATA_PRODUCT_TYPE = "data-product"
MANAGERS_GROUP_OPTION = "ckanext.dprod.managers_group"
MANAGERS_GROUP_DEFAULT = "data-product-managers"


# --- Data product manager role -------------------------------------------
# CKAN has no custom roles, so "data product manager" = member (any capacity) of a
# CKAN group, by default 'data-product-managers'. Sysadmins manage that group in the UI.
# Managers still need the normal org rights (editor/admin) on the org they publish in.


def is_data_product_manager(user):
    """True if `user` (name, id or User object) may create/edit/delete data products."""
    import ckan.model as model

    if not user:
        return False
    user_obj = user if isinstance(user, model.User) else model.User.get(user)
    if not user_obj or user_obj.state != "active":
        return False
    if user_obj.sysadmin:
        return True
    group_name = tk.config.get(MANAGERS_GROUP_OPTION) or MANAGERS_GROUP_DEFAULT
    group = model.Group.get(group_name)
    if not group or group.state != "active":
        return False
    return (
        model.Session.query(model.Member)
        .filter_by(
            group_id=group.id,
            table_name="user",
            table_id=user_obj.id,
            state="active",
        )
        .first()
        is not None
    )


def _type_from_request():
    """Dataset type of the current web page (e.g. /data-product/new), if any.

    CKAN's create view and search page call check_access('package_create') without
    a data_dict, so the URL is the only place the type can come from.
    """
    try:
        return (tk.request.view_args or {}).get("package_type")
    except (RuntimeError, AttributeError, TypeError):  # no request context (CLI, jobs)
        return None


def _existing_type(data_dict):
    import ckan.model as model

    ref = (data_dict or {}).get("id") or (data_dict or {}).get("name")
    pkg = model.Package.get(ref) if ref else None
    return pkg.type if pkg else None


def _deny():
    return {
        "success": False,
        "msg": tk._("Only data product managers can create or change data products"),
    }


def _user(context):
    return context.get("auth_user_obj") or context.get("user")


@tk.chained_auth_function
def package_create(next_auth, context, data_dict):
    pkg_type = (data_dict or {}).get("type") or _type_from_request()
    if pkg_type == DATA_PRODUCT_TYPE and not is_data_product_manager(_user(context)):
        return _deny()
    return next_auth(context, data_dict)


@tk.chained_auth_function
def package_update(next_auth, context, data_dict):
    # Check the stored type, and the new one so a dataset can't be turned into a data product.
    types = {_existing_type(data_dict), (data_dict or {}).get("type")}
    if DATA_PRODUCT_TYPE in types and not is_data_product_manager(_user(context)):
        return _deny()
    return next_auth(context, data_dict)


@tk.chained_auth_function
def package_delete(next_auth, context, data_dict):
    if _existing_type(data_dict) == DATA_PRODUCT_TYPE and not is_data_product_manager(
        _user(context)
    ):
        return _deny()
    return next_auth(context, data_dict)



def dprod_dataset_choices(field):
    """Choices for input/output dataset pickers: all DCAT datasets (type 'dataset').

    Values are dataset ids (stable when a dataset gets renamed), labels are titles.
    """
    try:
        result = tk.get_action("package_search")(
            {},
            {
                "fq": "dataset_type:dataset",
                "rows": 1000,
                "sort": "title_string asc",
                "fl": "id,name,title",
                "include_private": True,
            },
        )
    except Exception:
        log.exception("Could not load dataset choices")
        return []
    return [
        {"value": d["id"], "label": d.get("title") or d["name"]}
        for d in result["results"]
    ]


def dprod_contact_required(key, data, errors, context):
    """Dataset-level validator: a contact point with a name or e-mail is mandatory
    (dcat:contactPoint 1..1 in DCAT-AP-NL). scheming's `required` doesn't apply to
    repeating fields, hence this check."""
    filled = [
        v for k, v in data.items()
        if len(k) == 3 and k[0] == "contact" and k[2] in ("name", "email") and v
    ]
    if not filled:
        errors.setdefault(("contact",), []).append(
            tk._("Missing value: a contact point needs at least a name or an e-mail address")
        )


def dprod_license_choices(field):
    """Licence choices for a distribution: the DCAT-AP-NL list (value = licence URI)."""
    from ckan.model.license import LicenseRegister

    return [
        {"value": lic.url, "label": lic.title}
        for lic in LicenseRegister().licenses
        if lic.url
    ]


def dprod_linked_datasets(value):
    """Resolve stored dataset ids to [{title, url}] for display.

    Datasets the current user may not see (or that were deleted) get url=None.
    """
    if not value:
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            value = [value]
    datasets = []
    for ref in value:
        try:
            pkg = tk.get_action("package_show")({}, {"id": ref})
        except (tk.ObjectNotFound, tk.NotAuthorized):
            datasets.append({"title": ref, "url": None})
            continue
        if pkg.get("state") != "active":
            datasets.append({"title": pkg.get("title") or pkg["name"], "url": None})
            continue
        datasets.append({
            "title": pkg.get("title") or pkg["name"],
            "url": tk.url_for(pkg["type"] + ".read", id=pkg["name"]),
        })
    return datasets


def _count_by_org(context, dataset_type):
    result = tk.get_action("package_search")(
        dict(context),
        {
            "fq": "dataset_type:" + dataset_type,
            "rows": 0,
            "facet.field": ["organization"],
            "facet.limit": -1,
            "include_private": True,
        },
    )
    return result["count"], result["facets"].get("organization", {})


def dprod_domain_overview(products_per_domain=4):
    """Data for the home page: every organization (= domain) with its counts.

    Counts and listed data products respect what the current user is allowed to see.
    """
    context = {"user": tk.g.user, "auth_user_obj": tk.g.userobj} if tk.g.get("user") else {}
    try:
        orgs = tk.get_action("organization_list")(
            dict(context), {"all_fields": True, "sort": "title asc", "limit": 1000}
        )
        total_datasets, datasets_by_org = _count_by_org(context, "dataset")
        total_products, products_by_org = _count_by_org(context, DATA_PRODUCT_TYPE)
        products = tk.get_action("package_search")(
            dict(context),
            {
                "fq": "dataset_type:" + DATA_PRODUCT_TYPE,
                "rows": 1000,
                "sort": "title_string asc",
                "fl": "name,title,organization,owner_org",
                "include_private": True,
            },
        )["results"]
    except Exception:
        log.exception("Could not build domain overview")
        return None

    names_by_id = {o["id"]: o["name"] for o in orgs}
    products_by_domain = {}
    for prod in products:
        org_name = names_by_id.get(prod.get("owner_org")) or prod.get("organization")
        if isinstance(org_name, dict):
            org_name = org_name.get("name")
        products_by_domain.setdefault(org_name, []).append(prod)

    domains = []
    for org in orgs:
        listed = products_by_domain.get(org["name"], [])
        domains.append({
            "name": org["name"],
            "title": org.get("display_name") or org.get("title") or org["name"],
            "description": org.get("description") or "",
            "image_url": org.get("image_display_url") or "",
            "dataset_count": datasets_by_org.get(org["name"], 0),
            "product_count": products_by_org.get(org["name"], 0),
            "products": listed[:products_per_domain],
        })
    return {
        "domains": domains,
        "total_datasets": total_datasets,
        "total_products": total_products,
    }


def _data_product_labels():
    # Full sentences instead of CKAN's "Add {object_type}" templates: those are mostly
    # untranslated in CKAN's Dutch catalog, and Dutch word order/compounds differ anyway.
    _ = tk._
    return {
        "add link": _("Add data product"),
        "breadcrumb": _("Data products"),
        "content tab": _("Data products"),
        "create label": _("Create data product"),
        "create title": _("Create data product"),
        "delete confirmation": _("Are you sure you want to delete this data product?"),
        "description placeholder": _("A little information about this data product..."),
        "edit label": _("Edit data product"),
        "facet label": _("Data products"),
        "form label": _("Data product form"),
        "main nav": _("Data products"),
        "my label": _("My data products"),
        "view label": _("View data product"),
        "name placeholder": _("My data product"),
        "no any objects": _("There are currently no data products for this site"),
        "no description": _("There is no description for this data product"),
        "no label": _("No data product"),
        "page title": _("Data products"),
        "save label": _("Save data product"),
        "update label": _("Update data product"),
        "search placeholder": _("Search data products..."),
    }


# --- CLI: `ckan dprod init` ------------------------------------------------


def _cli():
    import click

    @click.group(name="dprod", short_help="ckanext-dprod commands")
    def dprod():
        pass

    @dprod.command(short_help="Create what dprod needs (safe to run repeatedly)")
    def init():
        """Create the data product managers group if it doesn't exist yet."""
        import ckan.model as model

        name = tk.config.get(MANAGERS_GROUP_OPTION) or MANAGERS_GROUP_DEFAULT
        group = model.Group.get(name)
        if group and group.state == "active":
            click.echo("dprod: group '%s' already exists" % name)
            return
        site_user = tk.get_action("get_site_user")({"ignore_auth": True}, {})
        context = {"ignore_auth": True, "user": site_user["name"]}
        if group:  # deleted earlier: bring it back rather than failing on the name
            tk.get_action("group_patch")(context, {"id": group.id, "state": "active"})
            click.echo("dprod: restored deleted group '%s'" % name)
            return
        tk.get_action("group_create")(context, {
            "name": name,
            "title": "Dataproductmanagers",
            "description": "Leden van deze groep mogen dataproducten aanmaken, wijzigen en verwijderen.",
        })
        click.echo("dprod: created group '%s'" % name)

    return [dprod]


# --- Search with a category picker (data.overheid.nl style) -----------------

SEARCH_TYPES = ("dataset", DATA_PRODUCT_TYPE)
SEARCH_FQ = "+dataset_type:(%s)" % " OR ".join(SEARCH_TYPES)
RESULTS_PER_PAGE = 20


def dprod_search_categories():
    """Options of the "Categorie" picker: (value, label, route for that category)."""
    _ = tk._
    return [
        {"value": "alles", "label": _("Everything"), "route": "dprod.search"},
        {"value": "datasets", "label": _("Datasets"), "route": "dataset.search"},
        {"value": "dataproducten", "label": _("Data products"), "route": DATA_PRODUCT_TYPE + ".search"},
        {"value": "domeinen", "label": _("Domains"), "route": "organization.index"},
    ]


def _user_context():
    if tk.g.get("user"):
        return {"user": tk.g.user, "auth_user_obj": tk.g.userobj}
    return {}


def dprod_recent_items(limit=6):
    """Most recently changed datasets and data products the current user can see."""
    try:
        return tk.get_action("package_search")(
            _user_context(),
            {
                "fq": SEARCH_FQ,
                "rows": limit,
                "sort": "metadata_modified desc",
                "include_private": True,
            },
        )["results"]
    except Exception:
        log.exception("Could not load recent items")
        return []


def dprod_org_type_counts(org_id, q=""):
    """Number of datasets and data products of one organization (domain), per type."""
    try:
        result = tk.get_action("package_search")(
            _user_context(),
            {
                "q": q or "",
                "fq": '+owner_org:"%s" %s' % (org_id, SEARCH_FQ),
                "rows": 0,
                "facet.field": ["dataset_type"],
                "include_private": True,
            },
        )
    except Exception:
        log.exception("Could not count types for organization %s", org_id)
        return None
    by_type = result["facets"].get("dataset_type", {})
    return {
        "all": result["count"],
        "dataset": by_type.get("dataset", 0),
        DATA_PRODUCT_TYPE: by_type.get(DATA_PRODUCT_TYPE, 0),
    }


def search_view():
    """/zoeken: "Alles" across datasets, data products and domains.

    Other categories redirect to CKAN's own search page for that type, which keeps
    its facets and sorting.
    """
    from ckan.lib.helpers import Page

    q = (tk.request.args.get("q") or "").strip()
    category = tk.request.args.get("categorie") or "alles"
    for cat in dprod_search_categories():
        if cat["value"] == category and cat["value"] != "alles":
            return tk.redirect_to(tk.url_for(cat["route"], q=q) if q else tk.url_for(cat["route"]))

    try:
        page_number = max(int(tk.request.args.get("page", 1)), 1)
    except ValueError:
        page_number = 1

    context = _user_context()
    query = tk.get_action("package_search")(
        dict(context),
        {
            "q": q,
            "fq": SEARCH_FQ,
            "rows": RESULTS_PER_PAGE,
            "start": (page_number - 1) * RESULTS_PER_PAGE,
            "sort": "score desc, metadata_modified desc" if q else "metadata_modified desc",
            "facet.field": ["dataset_type"],
            "include_private": True,
        },
    )
    type_counts = query["facets"].get("dataset_type", {})
    domains = tk.get_action("organization_list")(
        dict(context), {"q": q, "all_fields": True, "limit": 1000}
    ) if q else []

    def pager_url(q=None, page=None):
        return tk.url_for("dprod.search", q=q or None, page=page)

    page = Page(
        collection=query["results"],
        page=page_number,
        url=pager_url,
        item_count=query["count"],
        items_per_page=RESULTS_PER_PAGE,
    )
    page.items = query["results"]
    counts = {
        "alles": query["count"] + len(domains),
        "datasets": type_counts.get("dataset", 0),
        "dataproducten": type_counts.get(DATA_PRODUCT_TYPE, 0),
        "domeinen": len(domains) if q else None,
    }
    return tk.render(
        "dprod/search.html",
        extra_vars={"q": q, "page": page, "domains": domains[:4], "domain_count": len(domains), "counts": counts},
    )


@tk.chained_helper
def humanize_entity_type(next_helper, entity_type, object_type, purpose):
    """Proper (translatable) labels for the data-product type in buttons and titles."""
    if entity_type == "package" and object_type == DATA_PRODUCT_TYPE:
        label = _data_product_labels().get(purpose)
        if label:
            return label
        object_type = "data_product"
    return next_helper(entity_type, object_type, purpose)


class DprodPlugin(p.SingletonPlugin, DefaultTranslation):
    p.implements(p.IConfigurer)
    p.implements(p.ITemplateHelpers)
    p.implements(p.IAuthFunctions)
    p.implements(p.ITranslation)
    p.implements(p.IBlueprint)
    p.implements(p.IClick)
    p.implements(p.IValidators)

    # IValidators
    def get_validators(self):
        return {"dprod_contact_required": dprod_contact_required}
    p.implements(p.IConfigDeclaration)

    # IConfigDeclaration
    def declare_config_options(self, declaration, key):
        declaration.annotate("ckanext-dprod")
        declaration.declare(key.ckanext.dprod.managers_group, MANAGERS_GROUP_DEFAULT).set_description(
            "Name of the CKAN group whose members may create, edit and delete data products."
        )

    # IClick
    def get_commands(self):
        return _cli()

    # IBlueprint
    def get_blueprint(self):
        from flask import Blueprint

        bp = Blueprint("dprod", self.__module__)
        bp.add_url_rule("/zoeken", "search", search_view)
        return bp

    # IConfigurer
    def update_config(self, config):
        tk.add_template_directory(config, "templates")
        tk.add_public_directory(config, "public")
        # DCAT-AP-NL licence value list (Geonovum) instead of CKAN's default licences
        if not config.get("licenses_group_url"):
            import os
            path = os.path.join(os.path.dirname(__file__), "licenses", "dcat-ap-nl.json")
            config["licenses_group_url"] = "file://" + path

    # IAuthFunctions
    def get_auth_functions(self):
        return {
            "package_create": package_create,
            "package_update": package_update,
            "package_delete": package_delete,
        }

    # ITemplateHelpers
    def get_helpers(self):
        return {
            "dprod_dataset_choices": dprod_dataset_choices,
            "dprod_license_choices": dprod_license_choices,
            "dprod_linked_datasets": dprod_linked_datasets,
            "dprod_domain_overview": dprod_domain_overview,
            "dprod_search_categories": dprod_search_categories,
            "dprod_recent_items": dprod_recent_items,
            "dprod_org_type_counts": dprod_org_type_counts,
            "humanize_entity_type": humanize_entity_type,
        }
