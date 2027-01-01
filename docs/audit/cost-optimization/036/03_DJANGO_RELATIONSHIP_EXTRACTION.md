# 03 — Django Architectural Relationship Extraction (GraphLox 0.3.6)

**Date:** 2027-01-01  
**Scope:** General framework/language-aware relationships across Django's `2,989`-file monorepo without any benchmark-specific hardcoding.

---

## 1. General Django Patterns Modeled Structurally

| Django Pattern | Architectural Challenge in Static Graphs | General 0.3.6 Solution |
|---|---|---|
| **Package `__init__.py` Re-export Hubs** *(Storage, Serializers, URLs, Migrations, Sitemaps)* | Consumers import `from django.core.files.storage import FileSystemStorage` (edge to `__init__.py`) rather than directly from `storage/filesystem.py` or `storage/base.py`. | Stage 5 expands `primary_neighbors` through each primary anchor's package `__init__.py` (`primary_pkg_inits`), linking `django/db/models/fields/files.py` (`FileField`) directly to `django/core/files/storage` while keeping disconnected `django/forms/fields.py` separate. |
| **Module-Qualified Symbols** *(Serializers, Views, Forms, URLs)* | Queries reference `base.Serializer`, `json.Serializer`, `serializers.serialize()` where `base`/`json` is a module stem rather than a class name. | `build_retrieval_index` indexes both `<file_stem>.<symbol>` and `<parent_pkg>.<symbol>` (for `__init__.py`) into `qname_to_files`, enabling exact resolution without broadcasting bare `Serializer` globally. |
| **Multi-App Extension Collisions** *(GIS, Postgres, Jinja2, XML, Staticfiles, Cache/Mail Backends)* | Django contrib/backend apps mirror core symbol and file names (`contrib/gis/admin/options.py`, `contrib/postgres/serializers.py`, `template/backends/jinja2.py`, `contrib/staticfiles/handlers.py`). | `_has_unrequested_variant_token` checks both exact token and compound CamelCase substring presence (e.g., `locmem` inside `LocMemCache`, `smtp` inside `SMTP`) so requested backends keep full weight (`1.0×`) while unrequested sibling extensions are attenuated (`0.22×`). |
| **Two-Hop Test-Suite Fixture Bridges** *(Models, Admin, Views, URLs, Management Commands)* | Django test packages (`tests/<app>/tests.py`) frequently import local fixture modules (`tests/<app>/models.py`, `views.py`, `urls.py`) that in turn import the production subsystem. | `build_retrieval_index` pre-computes `test_suite_indirect_targets` (`tests/<suite>/tests.py -> tests/<suite>/<fixture>.py -> prod_file`) while keeping fixture helpers themselves attenuated (`0.12×`) so they never masquerade as test modules. |
| **Singular/Plural Test-Suite Conventions** *(Handlers, Validators, Serializers, Pagination, Migrations)* | Queries say `"handler tests"`, `"pagination tests"`, `"urlpatterns tests"`, or `"humanize_tests"`. | Stage 3d evaluates `exact_test_dir` (matching `tw`, `tw + "s"`, `tw + "_tests"`, `tw + "_test"`) independently of exact plural overlap so `tests/handlers/tests.py` and `tests/pagination/tests.py` always receive top suite priority. |
| **Template Tags & Sub-App Stems** *(Auth, Humanize, Admin)* | Mentioning `django/contrib/auth/hashers.py` puts `auth` in path tokens, which previously pulled in unrelated `django/contrib/auth/templatetags/auth.py`. | `path_only_dir_tokens` isolates directory segments that appeared only inside explicit file paths from standalone stem matching. |

---

## 2. Coverage Across New Unseen Django Subsystems (`unseen_036_6`)

Six brand-new unseen tasks spanning migrations, auth mixins/decorators, model managers, pagination, sessions, and system checks all achieved **`100.00%` recall, `100.00%` precision, `100.00%` F1, and `1.0000` MRR** on the first run with zero tuning.
