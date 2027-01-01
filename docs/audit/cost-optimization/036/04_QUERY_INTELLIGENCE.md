# 04 — Query Intelligence & Identifier Resolution (GraphLox 0.3.6)

**Date:** 2027-01-01  
**Implementation:** `analyze_query_intent()` in [retrieval_pipeline.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/retrieval_pipeline.py)

---

## 1. Five Query-Understanding Mechanisms

1. **Path-Stripped Signal Extraction:** Explicit file/directory paths (`django/core/serializers/__init__.py`, `sql/compiler.py`) and explicit filenames are stripped from the prose copy before extracting dotted symbols and standalone identifiers, preventing path segments from polluting standalone symbol/stem queries.
2. **Qualified-First Dotted Symbol Separation:** Expressions like `BaseHandler.load_middleware`, `URLResolver.resolve`, `base.Serializer`, and `json.Serializer` are kept in `dotted_symbols` rather than decomposed into global bare tokens. Bare member names only fall back to global search if the qualified expression produced zero production matches in `qname_to_files`. CamelCase owners (`BaseHandler`) are retained as class anchors *only* when the dotted expression is not already bound to an explicit file path (`"Field.clean in django/forms/fields.py"`).
3. **Clause-Scoped Symbol Binding:** Regex-bounded local clause parsing detects `"SymbolA[, SymbolB] in path/to/file.py"` (bounded to the local clause after `through/across/from/to/on/via/between`). When the referenced file is present in `explicit_path_files` and defines `SymbolA`, global broadcast of `SymbolA` to unrelated files is suppressed (eliminating `check_password` → `base_user.py`/`models.py` and `QuerySet` → `filters.py`).
4. **Case-Aware Class vs. Method Resolution:** CamelCase identifiers (`QuerySet`, `FileField`, `ModelAdmin`, `Template`) match against the case-preserved `exact_sym_to_files` index first, preventing lowercase methods (`ListFilter.queryset`) from hijacking class queries.
5. **Distinct Test-Target Cardinality & Topic Matching:** `distinct_explicit_test_targets` counts unique explicitly requested test names (`test_security` = `1`; `test_hashers` + `test_auth_backends` = `2`) rather than colliding file counts across the repository, ensuring single-test queries return the single best-aligned test module.
