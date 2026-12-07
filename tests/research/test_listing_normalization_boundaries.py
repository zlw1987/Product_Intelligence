"""Architecture guards specific to normalization (PRODUCT-INTEL.3B).

Most of what 3B must prove is already covered, by construction, by the
parametrized scans in `test_research_identity_boundaries.py`: they enumerate
every file under `product_intelligence/research/` at collection time, so
`normalization.py` is automatically checked for stdlib-only imports, no
persistence/provider/benchmark/web import, and no network or filesystem
access — the same guards 2A and 3A already had to pass. This file adds only
what is specific to 3B: that `decimal` is legitimately used *here* (a
narrowing the identity and extraction guards do not relax), that extraction
still forbids it, and that the new API is actually exported and wired to
nothing new.
"""

from __future__ import annotations

import ast
from pathlib import Path

from tests.domain.test_domain_boundaries import _python_files, _top_level_imports

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_ROOT = REPO_ROOT / "product_intelligence"
RESEARCH_ROOT = PACKAGE_ROOT / "research"
NORMALIZATION_MODULE = RESEARCH_ROOT / "normalization.py"
EXTRACTION_MODULE = RESEARCH_ROOT / "extraction.py"


def test_the_normalization_module_exists() -> None:
    assert NORMALIZATION_MODULE.exists()
    assert NORMALIZATION_MODULE.read_text(encoding="utf-8").strip()


def test_normalization_and_aggregation_may_use_decimal() -> None:
    """`decimal` is legitimate in `normalization.py` (3B, where raw text
    becomes Decimal), `aggregation.py` (4A, where Decimal values are
    aggregated), `price_result_codec.py` (4B, where Decimal strings in
    a codec payload are decoded back to Decimal), `specifications.py`
    (6A, where DECIMAL specification values use Decimal), and
    `enterprise_ssd.py` (6B, where category-specific numeric normalization
    uses Decimal). No other research-core module may import it.

    `extraction.py` (3A) and `identity.py` (2A) already forbid it explicitly;
    this asserts the positive claim so the guard cannot pass vacuously.
    """
    modules = _top_level_imports(NORMALIZATION_MODULE.read_text(encoding="utf-8"))
    assert "decimal" in modules

    aggregation_module = RESEARCH_ROOT / "aggregation.py"
    if aggregation_module.exists():
        agg_modules = _top_level_imports(aggregation_module.read_text(encoding="utf-8"))
        assert "decimal" in agg_modules, (
            "aggregation.py must import decimal for price arithmetic"
        )

    codec_module = RESEARCH_ROOT / "price_result_codec.py"
    if codec_module.exists():
        codec_modules = _top_level_imports(codec_module.read_text(encoding="utf-8"))
        assert "decimal" in codec_modules, (
            "price_result_codec.py must import decimal for codec decoding"
        )

    specs_module = RESEARCH_ROOT / "specifications.py"
    if specs_module.exists():
        specs_modules = _top_level_imports(specs_module.read_text(encoding="utf-8"))
        assert "decimal" in specs_modules, (
            "specifications.py must import decimal for DECIMAL specification values"
        )

    enterprise_ssd_module = RESEARCH_ROOT / "enterprise_ssd.py"
    if enterprise_ssd_module.exists():
        essd_modules = _top_level_imports(enterprise_ssd_module.read_text(encoding="utf-8"))
        assert "decimal" in essd_modules, (
            "enterprise_ssd.py must import decimal for category-specific numeric normalization"
        )

    allowed_decimal = {
        NORMALIZATION_MODULE,
        aggregation_module,
        codec_module,
        specs_module,
        enterprise_ssd_module,
    }

    # 7B similarity scoring uses Decimal for min/max ratio computation
    similarity_module = RESEARCH_ROOT / "enterprise_ssd_similarity.py"
    if similarity_module.exists():
        allowed_decimal.add(similarity_module)

    # 7C-A comparable result codec uses Decimal for SpecificationValue encoding
    comparable_codec_module = RESEARCH_ROOT / "comparable_result_codec.py"
    if comparable_codec_module.exists():
        allowed_decimal.add(comparable_codec_module)

    # 7C-A comparable research results uses Decimal for field_similarity and
    # evidence_coverage / observed_similarity / evidence_weighted_similarity
    comparable_results_module = RESEARCH_ROOT / "comparable_research_results.py"
    if comparable_results_module.exists():
        allowed_decimal.add(comparable_results_module)

    # 4D-B commercial supplement codec uses Decimal for price_amount encoding
    supplement_codec_module = RESEARCH_ROOT / "commercial_supplement_codec.py"
    if supplement_codec_module.exists():
        allowed_decimal.add(supplement_codec_module)

    # 4D-C-A FX codec uses Decimal for rate encoding
    fx_codec_module = RESEARCH_ROOT / "fx_codec.py"
    if fx_codec_module.exists():
        allowed_decimal.add(fx_codec_module)

    # 4D-C-A FX math uses Decimal for conversion arithmetic
    fx_math_module = RESEARCH_ROOT / "fx_math.py"
    if fx_math_module.exists():
        allowed_decimal.add(fx_math_module)

    # 4D-C-A compact quote projection uses Decimal for price amounts
    compact_quote_module = RESEARCH_ROOT / "compact_quote.py"
    if compact_quote_module.exists():
        allowed_decimal.add(compact_quote_module)

    # 8A-FX-A1 FX cache contract uses Decimal for the canonical content
    # digest (exact str(Decimal) textual representation; no float)
    fx_cache_contract_module = RESEARCH_ROOT / "fx_cache_contract.py"
    if fx_cache_contract_module.exists():
        allowed_decimal.add(fx_cache_contract_module)

    # SV2-B2-B (recorded B2-B evolution): the versioned reviewed-price/2
    # + compact-quote/2 boundary uses Decimal for the IDENTICAL frozen 4A
    # bucket arithmetic over the authorized index set (money is never a
    # float in a reviewed bucket) — the versioned sibling of the frozen
    # aggregation.py / compact_quote.py entries above; no new arithmetic.
    v2_price_authority_module = RESEARCH_ROOT / "semantic_v2_price_authority.py"
    if v2_price_authority_module.exists():
        allowed_decimal.add(v2_price_authority_module)

    for path in _python_files(RESEARCH_ROOT):
        if path in allowed_decimal:
            continue
        other_modules = _top_level_imports(path.read_text(encoding="utf-8"))
        assert "decimal" not in other_modules, (
            f"{path.name} imports decimal; only normalization.py, "
            "aggregation.py, price_result_codec.py, specifications.py, "
            "enterprise_ssd.py, enterprise_ssd_similarity.py, "
            "comparable_result_codec.py, comparable_research_results.py, "
            "commercial_supplement_codec.py, fx_codec.py, fx_math.py, "
            "compact_quote.py, fx_cache_contract.py, and "
            "semantic_v2_price_authority.py may use Decimal"
        )


def test_extraction_still_computes_no_numbers() -> None:
    """3B must not have relaxed 3A's boundary to make its own job easier."""
    modules = _top_level_imports(EXTRACTION_MODULE.read_text(encoding="utf-8"))

    assert not modules & {"decimal", "fractions", "statistics", "numbers", "math"}


def test_normalization_performs_no_network_or_filesystem_access() -> None:
    """Restated narrowly here even though the parametrized 3A/2A guard already
    covers every file under `research/`, because this is the one module a
    reviewer would most expect to reach for `requests` "just this once"."""
    modules = _top_level_imports(
        NORMALIZATION_MODULE.read_text(encoding="utf-8")
    ) | {
        module
        for node in ast.walk(ast.parse(NORMALIZATION_MODULE.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom) and node.module and not node.level
        for module in [node.module]
    }
    forbidden = {
        "requests",
        "httpx",
        "urllib.request",
        "urllib3",
        "socket",
        "ssl",
        "http",
        "pathlib",
        "sqlite3",
        "os",
        "subprocess",
        "webbrowser",
    }
    offending = {m for m in modules for f in forbidden if m == f or m.startswith(f"{f}.")}

    assert not offending, f"normalization.py imports {sorted(offending)}"


def test_normalization_imports_no_django_provider_or_benchmark() -> None:
    tree = ast.parse(NORMALIZATION_MODULE.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            imported.add(node.module)

    for forbidden in (
        "django",
        "product_intelligence.runs",
        "product_intelligence.providers",
        "product_intelligence.evaluation",
        "product_intelligence.web",
    ):
        offending = {
            module
            for module in imported
            if module == forbidden or module.startswith(f"{forbidden}.")
        }
        assert not offending, f"normalization.py imports {sorted(offending)}"


def test_normalization_imports_the_3a_contract_and_nothing_more_of_research() -> None:
    """Normalization depends on `listings.ListingObservation`; it does not
    depend on `extraction` (it consumes an already-extracted observation) or
    on `identity` (§24 — commercial normalization never touches identity)."""
    tree = ast.parse(NORMALIZATION_MODULE.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and not node.level:
            imported.add(node.module)

    research_imports = {m for m in imported if m.startswith("product_intelligence.research")}
    assert research_imports == {"product_intelligence.research.listings"}


def test_the_research_core_exports_the_phase_3b_api() -> None:
    import product_intelligence.research as research

    assert {
        "NormalizationIssue",
        "NormalizationIssueCode",
        "NormalizedAvailability",
        "NormalizedCondition",
        "NormalizedListingObservation",
        "normalize_listing_observation",
        "normalize_listing_observations",
    } <= set(research.__all__)


def test_importing_the_research_core_still_pulls_in_no_third_party_dependency() -> None:
    """The 2A/3A structural guard already proves this for the whole package;
    restated as a direct check that `normalization` alone is clean, in a clean
    subprocess so it cannot disturb classes (like the two vocabularies above)
    that other already-running test modules hold references to. Reloading the
    module in-process was tried and rejected for exactly that reason: it
    mints new `Enum` classes, and `is`-identity checks elsewhere in the suite
    against the original classes then fail for a reason that has nothing to
    do with normalization itself.
    """
    import json
    import os
    import subprocess
    import sys

    script = (
        "import sys, json\n"
        "before = set(sys.modules)\n"
        "import product_intelligence.research.normalization\n"
        "loaded = {name.split('.')[0] for name in set(sys.modules) - before}\n"
        "third_party = sorted(\n"
        "    name for name in loaded\n"
        "    if not name.startswith('_')\n"
        "    and name != 'product_intelligence'\n"
        "    and name not in sys.stdlib_module_names\n"
        ")\n"
        "print(json.dumps(third_party))\n"
    )
    env = dict(os.environ, PYTHONPATH=str(REPO_ROOT))

    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )

    assert json.loads(result.stdout.strip().splitlines()[-1]) == []
