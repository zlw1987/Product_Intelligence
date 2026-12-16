"""Architecture guards for the persistence layer.

Two boundaries have to hold once a database exists:

* **a run records the canonical request and nothing about who asked.** The
  research core is caller-independent by design, and a persisted record is
  exactly where that would quietly stop being true — one "just for audit"
  column at a time;
* **persistence stays out of the domain and out of the research core.** The
  domain must remain importable without a framework, and the engine must remain
  reasonable about without a database.

Like the other guards in this suite, these are mechanical: a later phase that
breaks a boundary should fail a test rather than merely contradict a document.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.db import models

# Reused rather than restated, so the lists cannot drift apart.
from tests.domain.test_domain_boundaries import (
    CALLER_TOKENS,
    VENDOR_TOKENS,
    _find_tokens,
    _python_files,
    _top_level_imports,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_ROOT = REPO_ROOT / "product_intelligence"
RUNS_ROOT = PACKAGE_ROOT / "runs"
RESEARCH_ROOT = PACKAGE_ROOT / "research"

# The complete set of concrete fields on a research run. Written out here so
# that adding a column is a decision someone has to make twice: once in the
# model, once against this list, with the review that implies.
EXPECTED_FIELDS = {
    "id",
    "manufacturer_part_number",
    "description",
    "state",
    "created_at",
    "started_at",
    "finished_at",
    "review_engine_policy",  # SV2-B2-A: versioned run-level review policy (additive, default V1_FIRST)
    "price_intelligence_snapshot",  # 4B: reverse OneToOne from snapshot
    "execution_evidence",  # 4C-A: reverse FK to execution evidence records
    "ai_assisted_review_candidates",  # HUMAN-REVIEW: reverse FK to review candidates
    "research_supplement_snapshot",  # 4D-B: reverse OneToOne from supplement snapshot
    "research_fx_snapshot",  # 4D-C-A: reverse OneToOne from FX snapshot
    "research_micron_alias_snapshot",  # 4D-D: reverse OneToOne from alias snapshot
    "semantic_decision_records",  # S2-B: reverse FK to semantic decision records
}

# The exact fields on ResearchMicronAliasSnapshot (4D-D).
EXPECTED_MICRON_ALIAS_SNAPSHOT_FIELDS = {
    "run",
    "schema_version",
    "payload",
    "created_at",
}

# The exact fields on PriceIntelligenceSnapshot (4B).
EXPECTED_SNAPSHOT_FIELDS = {
    "run",
    "schema_version",
    "payload",
    "created_at",
}

# The exact fields on AiAssistedReviewCandidate (HUMAN-REVIEW).
EXPECTED_REVIEW_CANDIDATE_FIELDS = {
    "id",
    "run",
    "assessment_index",
    "source_url",
    "target_mpn",
    "target_description",
    "candidate_title",
    "candidate_mpn_field",
    "candidate_sku",
    "candidate_specs",
    "evidence_source",
    "semantic_confidence",
    "semantic_reason_code",
    "semantic_matched_attributes",
    "semantic_conflicting_attributes",
    "actual_provider",
    "actual_model",
    "prompt_version",
    "v2_review_admission",  # SV2-B2-A: immutable persisted V2 admission metadata (additive; null for V1 / historical rows)
    "review_state",
    "created_at",
    "reviewed_at",
}

# The exact fields on ResearchSupplementSnapshot (4D-B).
EXPECTED_SUPPLEMENT_FIELDS = {
    "run",
    "schema_version",
    "payload",
    "created_at",
}



def test_runs_package_has_source_files_to_check() -> None:
    assert _python_files(RUNS_ROOT)


def test_a_research_run_has_exactly_the_approved_fields() -> None:
    from product_intelligence.runs.models import ResearchRun

    assert {field.name for field in ResearchRun._meta.get_fields()} == EXPECTED_FIELDS


def test_a_price_snapshot_has_exactly_the_approved_fields() -> None:
    from product_intelligence.runs.models import PriceIntelligenceSnapshot

    assert (
        {field.name for field in PriceIntelligenceSnapshot._meta.get_fields()}
        == EXPECTED_SNAPSHOT_FIELDS
    )



def test_ai_assisted_review_candidate_has_exactly_the_approved_fields() -> None:
    """HUMAN-REVIEW: The new model has exactly the approved field set."""
    from product_intelligence.runs.models import AiAssistedReviewCandidate

    assert (
        {field.name for field in AiAssistedReviewCandidate._meta.get_fields()}
        == EXPECTED_REVIEW_CANDIDATE_FIELDS
    )


def test_ai_assisted_review_candidate_has_unique_constraint() -> None:
    """HUMAN-REVIEW: One candidate per (run, assessment_index) is enforced."""
    from product_intelligence.runs.models import AiAssistedReviewCandidate

    constraints = {
        c.name: c for c in
        AiAssistedReviewCandidate._meta.constraints
    }
    assert "ai_assisted_review_unique_candidate_per_run_assessment" in constraints
    uc = constraints["ai_assisted_review_unique_candidate_per_run_assessment"]
    assert isinstance(uc, models.UniqueConstraint)
    assert set(uc.fields) == {"run", "assessment_index"}


def test_ai_assisted_review_candidate_has_review_state_choices() -> None:
    """HUMAN-REVIEW: The review_state field uses the approved vocabulary."""
    from product_intelligence.runs.models import AiAssistedReviewCandidate

    field = AiAssistedReviewCandidate._meta.get_field("review_state")
    choices = {code for code, label in field.choices}
    assert choices == {"UNREVIEWED", "CONFIRMED", "REJECTED"}
    assert field.default == "UNREVIEWED"


def test_research_supplement_snapshot_has_exactly_the_approved_fields() -> None:
    """4D-B: The supplemental snapshot has exactly the approved field set."""
    from product_intelligence.runs.models import ResearchSupplementSnapshot

    assert (
        {field.name for field in ResearchSupplementSnapshot._meta.get_fields()}
        == EXPECTED_SUPPLEMENT_FIELDS
    )


def test_research_micron_alias_snapshot_has_exactly_the_approved_fields() -> None:
    """4D-D: The alias snapshot has exactly the approved field set."""
    from product_intelligence.runs.models import ResearchMicronAliasSnapshot

    assert (
        {field.name for field in ResearchMicronAliasSnapshot._meta.get_fields()}
        == EXPECTED_MICRON_ALIAS_SNAPSHOT_FIELDS
    )


def test_ai_assisted_review_candidate_uuid_primary_key() -> None:
    """HUMAN-REVIEW: The primary key is a UUID with uuid4 default."""
    from product_intelligence.runs.models import AiAssistedReviewCandidate

    pk = AiAssistedReviewCandidate._meta.get_field("id")
    assert pk.primary_key is True
    assert isinstance(pk, models.UUIDField)
    # Check default is uuid.uuid4
    import uuid as uuid_mod
    assert pk.default == uuid_mod.uuid4


def test_a_price_snapshot_carries_no_caller_or_provider_data() -> None:
    from product_intelligence.runs.models import PriceIntelligenceSnapshot

    field_names = {field.name for field in PriceIntelligenceSnapshot._meta.get_fields()}
    forbidden = {
        "caller",
        "client",
        "source_system",
        "search_provider",
        "llm_provider",
        "provider",
        "model_name",
        "order_number",
        "customer",
        "user",
    }

    assert not field_names & forbidden


def test_a_price_snapshot_carries_no_raw_business_columns() -> None:
    """The snapshot is a versioned JSON box, not a denormalised fact table."""
    from product_intelligence.runs.models import PriceIntelligenceSnapshot

    field_names = {field.name for field in PriceIntelligenceSnapshot._meta.get_fields()}
    forbidden = {
        "seller",
        "seller_name",
        "price",
        "price_amount",
        "currency",
        "currency_code",
        "status",
        "decision",
        "manufacturer_part_number",
        "description",
        "report_html",
        "error",
        "error_message",
    }

    assert not field_names & forbidden


def test_a_research_run_carries_no_caller_or_provider_data() -> None:
    """The names a caller-shaped column would plausibly arrive under."""
    from product_intelligence.runs.models import ResearchRun

    field_names = {field.name for field in ResearchRun._meta.get_fields()}
    forbidden = {
        "caller",
        "client",
        "source_system",
        "calling_system",
        "order_number",
        "order_line",
        "customer",
        "customer_number",
        "user",
        "username",
        "requested_by",
        "session",
        "referer",
        "user_agent",
        "ip_address",
        "search_provider",
        "llm_provider",
        "provider",
        "model_name",
    }

    assert not field_names & forbidden


@pytest.mark.parametrize("path", _python_files(RUNS_ROOT), ids=lambda p: p.name)
def test_the_persistence_layer_names_no_calling_system(path: Path) -> None:
    found = _find_tokens(path.read_text(encoding="utf-8"), CALLER_TOKENS)

    assert not found, (
        f"{path.name} references calling-system concepts {found}; a persisted "
        "run records the canonical request, not who sent it."
    )


@pytest.mark.parametrize("path", _python_files(RUNS_ROOT), ids=lambda p: p.name)
def test_the_persistence_layer_names_no_external_vendor(path: Path) -> None:
    found = _find_tokens(path.read_text(encoding="utf-8"), VENDOR_TOKENS)

    assert not found, f"{path.name} references external vendors {found}"


@pytest.mark.parametrize(
    "path",
    _python_files(PACKAGE_ROOT / "domain") + _python_files(RESEARCH_ROOT),
    ids=lambda p: f"{p.parent.name}/{p.name}",
)
def test_the_domain_and_research_core_stay_free_of_persistence(path: Path) -> None:
    modules = _top_level_imports(path.read_text(encoding="utf-8"))

    assert "django" not in modules, (
        f"{path} imports Django; persistence belongs to product_intelligence.runs, "
        "not to the domain or the research core."
    )


def test_the_research_core_defines_no_models() -> None:
    assert not list(RESEARCH_ROOT.rglob("models.py"))
    assert not list(RESEARCH_ROOT.rglob("migrations"))


def test_the_domain_does_not_import_the_persistence_layer() -> None:
    """The dependency runs one way: runs imports domain, never the reverse."""
    for path in _python_files(PACKAGE_ROOT / "domain"):
        source = path.read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("product_intelligence.runs"), path
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("product_intelligence.runs"), path


def test_the_evaluation_corpus_is_not_persisted() -> None:
    """0B stays reference infrastructure; it is not runtime state.

    A run must not depend on the benchmark, and no benchmark case may become a
    database row — otherwise a migration or a research run could edit evaluation
    truth.
    """
    from django.apps import apps

    model_labels = {model._meta.label for model in apps.get_models()}
    expected = {
        "runs.ResearchRun",
        "runs.PriceIntelligenceSnapshot",
        "runs.ExecutionEvidenceRecord",  # 4C-A
        "runs.AiAssistedReviewCandidate",  # HUMAN-REVIEW
        "runs.ComparableResearchExecution",  # 7C-A
        "runs.ResearchSupplementSnapshot",  # 4D-B
        "runs.ResearchFxSnapshot",  # 4D-C-A
        "runs.ResearchMicronAliasSnapshot",  # 4D-D
        "runs.FxObservationStore",  # 8A-FX-A1
        "runs.SemanticDecisionRecord",  # S2-B
        "runs.VendorRefreshExecution",  # VREF-R0
    }
    assert model_labels == expected

    for path in _python_files(RUNS_ROOT):
        modules = _top_level_imports(path.read_text(encoding="utf-8"))
        assert "product_intelligence.evaluation" not in modules

    for path in _python_files(PACKAGE_ROOT / "evaluation"):
        source = path.read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("product_intelligence.runs"), path


def test_the_domain_still_imports_without_django_present() -> None:
    """The 1A regression: adding a database must not make the domain need one.

    The domain guard covers imports declared in its own files. This covers the
    other direction — that nothing added in this phase caused the domain to pull
    a framework in transitively when imported on its own.
    """
    script = (
        "import sys, json\n"
        "before = set(sys.modules)\n"
        "import product_intelligence.domain\n"
        "print(json.dumps(sorted(\n"
        "    name for name in set(sys.modules) - before\n"
        "    if name.split('.')[0] in {'django', 'sqlite3'}\n"
        ")))\n"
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
# ===========================================================================
# SV2-B2-A — the narrow runs/ -> pure-research/ import allowlist (contract
# section 6.4 — "re-pinned by the boundary tests (the recorded
# runs->research allowlist)").
# ===========================================================================


def test_runs_research_import_allowlist() -> None:
    """SV2-B2-A: the runs layer imports research ONLY through the
    recorded narrow set, and in ONLY ONE file.

    Before B2-A the runs layer imported no research module at all
    (this guard proves that for every runs file other than the
    authority-owning review service). The review service
    (``ai_assisted_review.py``) imports exactly:

    * the version-dispatching snapshot decode
      (``product_intelligence.research.price_result_codec``);
    * the ledger digest + strict codec helpers
      (``product_intelligence.research.semantic_decision_codec``);
    * the v2-review-admission/1 pure rules
      (``product_intelligence.research.semantic_v2_review_admission`` —
      the record codec, the shared verified-admission-evidence entry,
      the confirmation verifier, and the admission predicate).

    NO runs/ -> execution/ import is introduced in ANY runs service file:
    the runs layer owns its loads (model query + digest verification +
    strict codec dispatch); the pure research layer owns the
    verification rules (one rule, site-specific loading wrappers —
    the execution-layer replay sites compose the same pure rules over
    their own loading path). The documented O4 carve-out (the
    management command ``vendor_refresh.py`` performs the post-commit
    execution) remains the command ONLY and is preserved, not
    widened.
    """
    # SV2-B2-A (evolved by SV2-B2-B — recorded): the B2-A confirm-
    # guard call sites moved to the SHARED V2 persisted-state
    # verification (the trusted price-authority service below — one
    # verification rule, not separately evolving confirmation and
    # pricing rules), so the review service's import set carries the
    # producer symbols only.
    expected_service_imports: dict[str, set[str]] = {
        "product_intelligence.research.price_result_codec": {
            "PriceResultCodecError",
            "decode_price_aggregation_result",
        },
        "product_intelligence.research.semantic_decision_codec": {
            "SemanticDecisionCodecError",
            "canonical_payload_digest",
            "decode_semantic_decision_record",
        },
        "product_intelligence.research.semantic_v2_review_admission": {
            "V2_REVIEW_ADMISSION_CONTRACT",
            "V2AdvisoryClass",
            "V2ReviewAdmissionRecord",
            "encode_v2_review_admission_record",
            "is_v2_review_admissible",
            "verify_v2_admission_evidence",
        },
    }
    # SV2-B2-B: the trusted V2 price-authority service (the runs-owned
    # half of the version-first price boundary — the trusted
    # persisted-state verification reusing the B2-A confirmation
    # verification logic, the partition over it, and the web
    # supplementary structural binding pre-filter). The exact recorded
    # narrow import set (re-pinned in
    # tests/research/test_semantic_v2_review_admission.py — two pins,
    # one recorded truth).
    expected_price_authority_imports: dict[str, set[str]] = {
        "product_intelligence.research.compact_quote": {
            "CompactQuoteProjectionError",
        },
        "product_intelligence.research.matching": {
            "ListingIdentityAssessment",
        },
        "product_intelligence.research.price_result_codec": {
            "PriceAggregationResult",
            "PriceResultCodecError",
            "decode_price_aggregation_result",
        },
        "product_intelligence.research.semantic_decision_codec": {
            "SemanticDecisionCodecError",
            "canonical_payload_digest",
            "decode_semantic_decision_record",
        },
        "product_intelligence.research.semantic_v2_price_authority": {
            "REVIEWED_PRICE_V2_CONTRACT",
            "SUSPECTED_VARIANT_OFFER_LABEL",
            "ReviewedPriceIndexAuthorization",
            "V2PartitionRefusal",
            "V2PartitionRefusalReason",
            "V2ReviewPricePartitions",
            "V2VariantOffer",
            "format_v2_sales_unit_evidence",
        },
        "product_intelligence.research.semantic_v2_review_admission": {
            "V2AdvisoryClass",
            "V2ReviewAdmissionDecodeError",
            "V2ReviewCandidateIdentity",
            "decode_v2_review_admission_record",
            "v2_candidate_provenance_fields_bind",
            "verify_v2_review_confirmation",
        },
        "product_intelligence.research.working_quote_policy": {
            "has_hard_identity_conflict",
        },
    }
    # SV2-F (recorded): the trusted read-only semantic-evaluation
    # display surface (the runs-owned projection of the persisted
    # ledger / candidate / snapshot state for the report presentation
    # — the amendment's SV2-F spec; display evidence only, never
    # authority; the B2-B precedent for a runs-owned read service with
    # its own recorded narrow import set).
    # SV2-F-FU1 F1/F2 (recorded evolution): the surface reuses the
    # EXISTING complete trusted evidence-binding rule (the single-
    # sourced B1 binding rule — no classification derivation, no
    # admission predicate: the B1 classifier firewall is preserved)
    # and the persisted advisory-class vocabulary (the disposition
    # dispatch over the verified persisted metadata the shared runs-
    # owned verification returns).
    expected_review_surface_imports: dict[str, set[str]] = {
        "product_intelligence.research.price_result_codec": {
            "PriceAggregationResult",
            "PriceResultCodecError",
            "decode_price_aggregation_result",
        },
        "product_intelligence.research.semantic_decision_codec": {
            "SemanticDecisionCodecError",
            "canonical_payload_digest",
            "decode_semantic_decision_record",
        },
        "product_intelligence.research.semantic_decision_v1": {
            "SemanticDecisionRecordV1",
        },
        "product_intelligence.research.semantic_decision_v2": {
            "SemanticDecisionRecordV2",
        },
        "product_intelligence.research.semantic_decision_v2_perf": {
            "SemanticDecisionRecordV2Perf",
        },
        "product_intelligence.research.semantic_v2": {
            "is_v2_semantic_eligible",
        },
        "product_intelligence.research.semantic_v2_review_admission": {
            "V2AdvisoryClass",
            "verify_v2_record_evidence_binding",
        },
    }
    for path in _python_files(RUNS_ROOT):
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        research_imports: dict[str, set[str]] = {}
        execution_imports: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                if node.module.startswith("product_intelligence.research"):
                    research_imports.setdefault(node.module, set()).update(
                        alias.asname or alias.name for alias in node.names
                    )
                elif node.module.startswith("product_intelligence.execution"):
                    execution_imports.append(node.module)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("product_intelligence.execution"):
                        execution_imports.append(alias.name)
        # The runs layer never imports the execution layer — except the
        # documented O4 carve-out, which remains the management COMMAND
        # ONLY (management/commands/vendor_refresh.py performs the
        # post-commit execution; every other runs file is command-free).
        if "management" not in path.parts:
            assert not execution_imports, (path.name, execution_imports)
        else:
            assert path.name == "vendor_refresh.py" or not execution_imports, (
                path.name, execution_imports
            )
        if path.name == "ai_assisted_review.py":
            assert research_imports == expected_service_imports, (
                path.name,
                research_imports,
            )
        elif path.name == "semantic_v2_price_authority.py":
            assert research_imports == expected_price_authority_imports, (
                path.name,
                research_imports,
            )
        elif path.name == "semantic_v2_review_surface.py":
            # SV2-F: the recorded narrow display-surface import set.
            assert research_imports == expected_review_surface_imports, (
                path.name,
                research_imports,
            )
        else:
            # Every other runs file imports no research module (the
            # pre-B2-A invariant, preserved).
            assert not research_imports, (path.name, research_imports)
