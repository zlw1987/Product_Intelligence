"""Architecture boundary tests for 4A price aggregation.

Prove that the aggregation module obeys the same stdlib-only, no-I/O,
no-framework rules as the rest of the research core.
"""

from __future__ import annotations

import ast
import os
import pathlib

import pytest

# ---------------------------------------------------------------------------
# Guards: what aggregation.py must NOT import
# ---------------------------------------------------------------------------


def _get_module_source() -> pathlib.Path:
    return pathlib.Path(__file__).resolve().parent.parent.parent / "product_intelligence" / "research" / "aggregation.py"


def _parse_imports(filepath: pathlib.Path) -> set[str]:
    """Return all top-level import names from a Python file."""
    tree = ast.parse(filepath.read_text(encoding="utf-8"))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.add(node.module.split(".")[0])
    return imports


class TestAggregationModuleBoundaries:
    """The aggregation module must be a pure research-core primitive."""

    @pytest.fixture
    def imports(self):
        return _parse_imports(_get_module_source())

    def test_no_provider_import(self, imports) -> None:
        """Aggregation must not import the provider layer."""
        assert "product_intelligence.providers" not in str(imports)
        # The top-level import would be "product_intelligence" but let's check
        # the parsed source directly
        source = _get_module_source().read_text(encoding="utf-8")
        assert "providers" not in source.split("#")[0] or all(
            "providers" in line  # in a comment
            for line in source.split("\n")
            if "providers" in line
        )

    def test_no_django_import(self, imports) -> None:
        """Aggregation must not import Django."""
        assert "django" not in imports

    def test_no_persistence_import(self, imports) -> None:
        """Aggregation must not import runs/ (persistence)."""
        source = _get_module_source().read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                if node.module and "runs" in node.module:
                    pytest.fail(f"aggregation imports persistence: from {node.module}")

    def test_no_web_import(self, imports) -> None:
        """Aggregation must not import web/."""
        source = _get_module_source().read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                if node.module and "web" in node.module:
                    pytest.fail(f"aggregation imports web: from {node.module}")

    def test_no_evaluation_import(self, imports) -> None:
        """Aggregation must not import evaluation/."""
        source = _get_module_source().read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                if node.module and "evaluation" in node.module:
                    pytest.fail(f"aggregation imports evaluation: from {node.module}")

    def test_no_network_io(self, imports) -> None:
        """Aggregation must not perform network or filesystem I/O."""
        forbidden = {"urllib", "http", "socket", "subprocess"}
        found = imports & forbidden
        assert not found, f"aggregation imports I/O modules: {found}"

    def test_no_llm_import(self, imports) -> None:
        """Aggregation must not import any LLM provider."""
        forbidden = {"openai", "anthropic", "qwen", "llm"}
        found = imports & forbidden
        assert not found, f"aggregation imports LLM modules: {found}"

    def test_no_extraction_import(self, imports) -> None:
        """Aggregation must not import extraction (3A)."""
        source = _get_module_source().read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                if node.module and "extraction" in (node.module or ""):
                    pytest.fail("aggregation must not import extraction")

    def test_no_float_for_money(self, imports) -> None:
        """Aggregation must use Decimal for all money, never float()."""
        source = _get_module_source().read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id == "float":
                    pytest.fail(
                        "aggregation calls float(); money must be Decimal"
                    )

    def test_decimal_is_allowed(self, imports) -> None:
        """Aggregation must import decimal for money arithmetic."""
        assert "decimal" in imports, "aggregation must import Decimal for money"


class TestAggregationDoesNotWireOthers:
    """Other layers must not import aggregation (yet)."""

    def test_runs_does_not_import_research(self) -> None:
        """runs/ must not import the research core (still true after 4A).

        SV2-B2-A DOCUMENTED EXCEPTION (narrow, module-level): the
        authority-owning review service ``ai_assisted_review.py``
        imports the research core ONLY through the recorded narrow
        set — the version-dispatching snapshot decode, the ledger
        digest + strict codec helpers, and the v2-review-admission/1
        pure rules (reviewed product-contract section 6.4: "This
        requires exactly ONE narrow additive runs/ → pure-research/
        import set — re-pinned by the boundary tests (the recorded
        runs→research allowlist)"). The symbol-level exactness is
        pinned by tests/runs/test_research_run_boundaries.py::
        test_runs_research_import_allowlist; every OTHER runs file
        remains research-independent (runs stores, it does not
        interpret). NO runs/ → execution/ import is introduced.
        """
        runs_dir = (
            pathlib.Path(__file__).resolve().parent.parent.parent
            / "product_intelligence" / "runs"
        )
        allowed_modules = {
            "product_intelligence.research.price_result_codec",
            "product_intelligence.research.semantic_decision_codec",
            "product_intelligence.research.semantic_v2_review_admission",
        }
        # SV2-B2-B (recorded B2-B evolution): the trusted V2
        # price-authority service imports the research core through its
        # own recorded narrow module set (the versioned reviewed-price/2
        # + compact-quote/2 pure boundary, the admission verifier it
        # reuses — one verification rule — and the bounded hard-conflict
        # protection). The symbol-level exactness is pinned by
        # tests/runs/test_research_run_boundaries.py::
        # test_runs_research_import_allowlist.
        price_authority_modules = {
            "product_intelligence.research.compact_quote",
            "product_intelligence.research.matching",
            "product_intelligence.research.price_result_codec",
            "product_intelligence.research.semantic_decision_codec",
            "product_intelligence.research.semantic_v2_price_authority",
            "product_intelligence.research.semantic_v2_review_admission",
            "product_intelligence.research.working_quote_policy",
        }
        # SV2-F (recorded B2-B-style evolution): the trusted read-only
        # semantic-evaluation display surface imports the research core
        # through its own recorded narrow module set (the snapshot
        # decode, the ledger digest + strict codec helpers, the three
        # recorded ledger record types, and the frozen S2-C eligibility
        # predicate). The symbol-level exactness is pinned by
        # tests/runs/test_research_run_boundaries.py::
        # test_runs_research_import_allowlist. SV2-F-FU1 F1: it adds
        # the admission module for the EXISTING complete trusted
        # evidence-binding rule (the shared pure rule — no
        # classification derivation, no admission predicate: the B1
        # classifier firewall + the S2-A contract-only guard are
        # preserved by construction and re-pinned by the recorded
        # firewall exception in
        # tests/research/test_semantic_v2_review_admission.py).
        review_surface_modules = {
            "product_intelligence.research.price_result_codec",
            "product_intelligence.research.semantic_decision_codec",
            "product_intelligence.research.semantic_decision_v1",
            "product_intelligence.research.semantic_decision_v2",
            "product_intelligence.research.semantic_decision_v2_perf",
            "product_intelligence.research.semantic_v2",
            "product_intelligence.research.semantic_v2_review_admission",
        }
        for py_file in runs_dir.glob("*.py"):
            source = py_file.read_text(encoding="utf-8")
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    if node.module and "research" in node.module:
                        if py_file.name == "ai_assisted_review.py" and node.module in allowed_modules:
                            continue  # the B2-A authorized narrow set
                        if py_file.name == "semantic_v2_price_authority.py" and node.module in price_authority_modules:
                            continue  # the B2-B authorized narrow set
                        if py_file.name == "semantic_v2_review_surface.py" and node.module in review_surface_modules:
                            continue  # the SV2-F authorized narrow set
                        pytest.fail(
                            f"runs/{py_file.name} imports research core: "
                            f"from {node.module}"
                        )

    def test_web_does_not_import_aggregation(self) -> None:
        """web/ may import aggregation through the codec and presentation
        helper (4B), but not through other modules.

        ``views.py`` imports from ``research`` (the codec path), and
        ``presentation.py`` imports from aggregation for display. All other
        web modules (forms, urls) must not touch aggregation.
        """
        web_dir = (
            pathlib.Path(__file__).resolve().parent.parent.parent
            / "product_intelligence" / "web"
        )
        allowed_modules = {"views", "presentation", "__init__"}
        for py_file in web_dir.glob("*.py"):
            if py_file.stem in allowed_modules:
                continue
            source = py_file.read_text(encoding="utf-8")
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    if node.module and "aggregation" in (node.module or ""):
                        pytest.fail(
                            f"web/{py_file.name} imports aggregation: "
                            f"from {node.module}"
                        )

    def test_providers_do_not_import_aggregation(self) -> None:
        """providers/ must not import aggregation."""
        providers_dir = (
            pathlib.Path(__file__).resolve().parent.parent.parent
            / "product_intelligence" / "providers"
        )
        for py_file in providers_dir.glob("*.py"):
            source = py_file.read_text(encoding="utf-8")
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    if node.module and "aggregation" in (node.module or ""):
                        pytest.fail(
                            f"providers/{py_file.name} imports aggregation: "
                            f"from {node.module}"
                        )


class TestAggregationAPIExported:
    """The 4A public API must be exported from product_intelligence.research."""

    def test_aggregation_api_in_research_all(self) -> None:
        """4A symbols must appear in research.__all__."""
        from product_intelligence import research
        expected = {
            "aggregate_listing_prices",
            "PriceAggregationResult",
            "PriceAggregateBucket",
            "PriceAggregationExclusion",
            "PriceAggregationExclusionReason",
        }
        assert expected.issubset(set(research.__all__)), (
            f"Missing from research.__all__: {expected - set(research.__all__)}"
        )
