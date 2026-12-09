"""SEMANTIC-V2-B2-B-FU1 F2 — reproduce the pre-fix failure with REAL
persisted confirmed suspected-variant candidates.

The B2-B endpoint's ``V2VariantOffer.__post_init__`` refused the
half-recorded commercial evidence shapes (a price without a currency,
a currency without a valid numeric price) that the existing normalizer
legitimately produces — while the producer
(``_build_variant_offer`` in the runs service) passes the persisted
``price_amount`` / ``currency_code`` directly into the constructor.

This script:
1. builds a REAL persisted confirmed suspected-variant candidate over
   a price-without-currency observation (throwaway file SQLite — the
   same real-DB construction the committed integration tests use);
2. loads the PRE-FIX ``V2VariantOffer`` (the bytes committed at the
   B2-B endpoint 0b51e23, extracted read-only via ``git show``) and
   patches it into the runs service's namespace;
3. invokes the authorized replay, the public replay, and the live web
   report — demonstrating the pre-fix crash (unbounded ValueError,
   i.e. a 500 on the live report) node-for-node;
4. restores the fixed bytes and demonstrates the corrected behavior
   (the offer is preserved truthfully, no crash).

Zero external network; zero live model / provider calls (fake
recorded transport only).
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

_db_dir = tempfile.mkdtemp(prefix="tmp_sv2b2bfu1_f2db_")
from django.conf import settings  # noqa: E402

settings.DATABASES["default"] = {
    "ENGINE": "django.db.backends.sqlite3",
    "NAME": os.path.join(_db_dir, "repro.sqlite3"),
}
settings.ALLOWED_HOSTS.append("testserver")
django.setup()

from django.core.management import call_command  # noqa: E402

call_command("migrate", run_syncdb=True, verbosity=0)

BASE = "0b51e232d8fbe173b9ba9c56feb6b8aeec718716"
MODULE_PATH = "product_intelligence/research/semantic_v2_price_authority.py"
RUNS_MODULE_PATH = "product_intelligence/runs/semantic_v2_price_authority.py"


def _load_old_module(alias: str, path: str) -> importlib.util.ModuleType:
    source = subprocess.run(
        ["git", "show", f"{BASE}:{path}"],
        cwd=HERE,
        check=True,
        capture_output=True,
    ).stdout  # raw bytes — the UTF-8 source is preserved exactly
    mod_file = os.path.join(_db_dir, f"{alias}.py")
    with open(mod_file, "wb") as f:
        f.write(source)
    spec = importlib.util.spec_from_loader(
        alias, importlib.machinery.SourceFileLoader(alias, mod_file)
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[alias] = module
    spec.loader.exec_module(module)
    return module


old_module = _load_old_module("old_v2pa_prefixed", MODULE_PATH)
old_runs_module = _load_old_module("old_runs_v2pa_prefixed", RUNS_MODULE_PATH)
# The old runs module's top-level import bound the CURRENT research
# module's V2VariantOffer; rebind the PRE-FIX class so the old producer
# and the old class are demonstrated together (as committed at the
# B2-B endpoint).
old_runs_module.V2VariantOffer = old_module.V2VariantOffer

# The real-DB construction (the committed integration tests' helper).
sys.path.insert(0, os.path.join(HERE, "tests"))
import tests.execution.test_semantic_v2_b2_price_isolation as b2  # noqa: E402

from product_intelligence.execution.compact_quote_public_replay import (  # noqa: E402
    replay_public_compact_quote_projection,
)
from product_intelligence.execution.compact_quote_replay import (  # noqa: E402
    replay_compact_quote_projection,
)
from product_intelligence.runs.semantic_v2_price_authority import (  # noqa: E402
    _build_variant_offer,
)

OBS_NO_CURRENCY = b2._observation(
    product_title=b2.OBS_U1.product_title, currency_text=None
)
OBS_NO_PRICE = b2._observation(
    product_title=b2.OBS_U1.product_title, price_text="on request"
)


def _clean() -> None:
    from product_intelligence.runs.models import (
        AiAssistedReviewCandidate,
        PriceIntelligenceSnapshot,
        ResearchRun,
    )
    from product_intelligence.runs.models import (
        SemanticDecisionRecord as SemanticDecisionRecordRow,
    )

    AiAssistedReviewCandidate.objects.all().delete()
    SemanticDecisionRecordRow.objects.all().delete()
    PriceIntelligenceSnapshot.objects.all().delete()
    ResearchRun.objects.all().delete()


def _confirmed_variant_run(observation):
    run = b2._build_run(
        policy=b2.REVIEW_ENGINE_POLICY_V2_PRIMARY,
        observation=observation,
        v2_response=b2._variant_v2_response(),
        create_v2_candidate=True,
        confirm=True,
    )
    return run


def _web_report(run):
    from django.test import Client

    from product_intelligence.web.views import research_detail

    client = Client()
    from django.urls import reverse

    return client.get(reverse("research-detail", kwargs={"run_id": run.id}))


def _label(run) -> str:
    return "price-without-currency" if observation_is_no_currency else (
        "currency-without-valid-price"
    )


for observation_is_no_currency, obs in (
    (True, OBS_NO_CURRENCY),
    (False, OBS_NO_PRICE),
):
    _clean()
    run = _confirmed_variant_run(obs)
    candidate = b2.AiAssistedReviewCandidate.objects.get(run=run)
    assert candidate.v2_review_admission["advisory_class"] == (
        "V2_ADVISORY_VARIANT_SUSPECTED"
    )
    assert candidate.review_state == candidate.REVIEW_STATE_CONFIRMED
    print(f"=== {_label(run)}: real persisted confirmed variant candidate "
          f"(run {run.id}, candidate {candidate.id}) ===")

    # --- PRE-FIX: the B2-B-endpoint producer + V2VariantOffer (git
    #     show bytes) over the same real persisted candidate ---
    import product_intelligence.runs.semantic_v2_price_authority as runs_svc

    original_offer = runs_svc.V2VariantOffer
    original_builder = runs_svc._build_variant_offer
    runs_svc.V2VariantOffer = old_module.V2VariantOffer
    runs_svc._build_variant_offer = old_runs_module._build_variant_offer
    try:
        for surface, fn in (
            ("authorized replay", lambda: replay_compact_quote_projection(str(run.id))),
            ("public replay", lambda: replay_public_compact_quote_projection(run=run)),
            ("live web report", lambda: _web_report(run).status_code),
        ):
            try:
                fn()
                print(f"  PRE-FIX {surface}: NO FAILURE (unexpected)")
            except ValueError as exc:
                print(f"  PRE-FIX {surface}: CRASH ValueError: {exc}")
            except Exception as exc:  # noqa: BLE001
                print(f"  PRE-FIX {surface}: CRASH {type(exc).__name__}: {exc}")
    finally:
        runs_svc.V2VariantOffer = original_offer
        runs_svc._build_variant_offer = original_builder

    # --- POST-FIX: the corrected projection ---
    authorized = replay_compact_quote_projection(str(run.id))
    public = replay_public_compact_quote_projection(run=run)
    offer_a = authorized.variant_offers[0]
    offer_p = public.variant_offers[0]
    resp = _web_report(run)
    if observation_is_no_currency:
        assert offer_a.price_amount.__class__.__name__ == "Decimal"
        assert str(offer_a.price_amount) == "1500"
        assert offer_a.price_currency is None
        assert offer_p.price_amount == offer_a.price_amount
        assert offer_p.price_currency is None
        web_price = "1500 (currency not recorded)"
    else:
        assert offer_a.price_amount is None
        assert offer_a.price_currency == "USD"
        assert offer_p.price_amount is None
        assert offer_p.price_currency == "USD"
        web_price = "USD (amount not recorded)"
    assert resp.status_code == 200
    content = resp.content.decode("utf-8")
    assert web_price in content, web_price
    assert "Human Confirmed" not in content
    print(
        f"  POST-FIX: authorized replay offer "
        f"(price_amount={offer_a.price_amount!r}, "
        f"price_currency={offer_a.price_currency!r}); public replay "
        f"identical; live web report 200 rendering "
        f"{web_price!r} truthfully (no fabricated pair, no crash)."
    )

print()
print("F2 REPRO COMPLETE: the pre-fix (B2-B endpoint) constructor crash is")
print("reproduced over real persisted confirmed suspected-variant candidates")
print("on all three surfaces; the corrected projection preserves the")
print("independently recorded commercial evidence truthfully.")
