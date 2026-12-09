"""SEMANTIC-V2-B2-B-FU1 F3 — deterministic closed reproduction of the
B2-B full-run FX assertion failure.

Recorded failure (the committed B2-B full-run JUnit of record,
``tmp_sv2b2b_full_junit.xml`` — preserved unchanged):

    tests/execution/test_fx_cache_authority.py::
        TestAuthorityInvariance::
            test_usd_equivalent_identical_live_vs_cache_hit

    AssertionError: assert ['$1,858.780000 USD'] == ['$6,388.71 U...8.780000 USD']
      At index 0 diff: '$1,858.780000 USD' != '$6,388.71 USD'
      Right contains one more item: '$1,858.780000 USD'

This script demonstrates, with ZERO external network (a local loopback
vendor server answering a canned bounded section body), that the extra
row ``'$6,388.71 USD'`` is a VENDOR row produced by the run's 4D-B
vendor commercial lookup. The FX test executes the REAL pipeline
(``execute_research_run``) and does not neutralize the ambient
``PI_VENDOR_LOOKUP_BASE_URL``; the vendor adapter performs its one
network call through a dedicated cached ``OpenerDirector``
(``_get_vendor_opener``), which the test's patch of
``urllib.request.urlopen`` does NOT cover. An asymmetric live response
between the two runs (first lookup failed / second lookup succeeded)
yields exactly the recorded failure lists.

Scenarios:
    A — asymmetric server (lookup #1 -> HTTP 500, lookup #2 -> 200 with
        the canned 6388.71 USD body): reproduces the recorded assertion
        failure node-for-node (live: ['$1,858.780000 USD']; hit:
        ['$6,388.71 USD', '$1,858.780000 USD']);
    B — control, env var absent: no vendor lookup at all; the assertion
        PASSES (both runs: ['$1,858.780000 USD']);
    C — control, symmetric server (always 200): BOTH runs carry the
        identical vendor row; the assertion PASSES (both runs:
        ['$6,388.71 USD', '$1,858.780000 USD']) — proving the row source
        is the vendor lookup, not B2-B code (the frozen V1_FIRST replay
        path is byte-identical between the pre-B2-B endpoint 82b67b0 and
        the B2-B endpoint 0b51e23: git diff of the FX test, the
        orchestration vendor/FX steps, the vendor adapter, and the FX
        modules between the two endpoints is EMPTY).

The throwaway database is a temp file SQLite; the external vendor
endpoint is never contacted.
"""

from __future__ import annotations

import os
import sys
import tempfile
import threading
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

_db_dir = tempfile.mkdtemp(prefix="tmp_sv2b2bfu1_fxdb_")
from django.conf import settings  # noqa: E402

settings.DATABASES["default"] = {
    "ENGINE": "django.db.backends.sqlite3",
    "NAME": os.path.join(_db_dir, "repro.sqlite3"),
}
django.setup()

from django.core.management import call_command  # noqa: E402

call_command("migrate", run_syncdb=True, verbosity=0)

from product_intelligence.execution.compact_quote_replay import (  # noqa: E402
    replay_compact_quote_projection,
)
from product_intelligence.runs.models import (  # noqa: E402
    FxObservationStore,
    PriceIntelligenceSnapshot,
    ResearchFxSnapshot,
    ResearchRun,
    ResearchSupplementSnapshot,
)

sys.path.insert(0, os.path.join(HERE, "tests"))
import tests.execution.test_fx_cache_authority as fxm  # noqa: E402

# The canned bounded section body: exactly the PROD-FIX1/FU3 production
# wire shape (the same template test_4d_b_vendor_section_integration.py
# proves usable) with the FX test's fixture MPN and the recorded price.
CANNED_BODY = (
    "Ingram Product: {'vendorPartNumber': 'MZ-QL23T800', "
    "'pricing': {'customerPrice': 6388.71, 'retailPrice': 7000.00, "
    "'currencyCode': 'USD'}, 'availability': False, 'Avl_Quantity': 0, "
    "'vendorName': 'REPRO-VENDOR', 'warehouse': 'REPRO-WH'}\n"
    "CDW Product: {Not Found}\n"
    "Synnex EU Product: {Not Found}\n"
)


class _VendorHandler(BaseHTTPRequestHandler):
    mode = "symmetric"
    calls: list = []

    def do_GET(self) -> None:  # noqa: N802
        _VendorHandler.calls.append(self.path)
        if self.mode == "asymmetric" and len(self.calls) == 1:
            self.send_response(500)
            self.end_headers()
            return
        body = CANNED_BODY.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:  # silence
        pass


def _usd_rows(run: ResearchRun) -> list:
    replay = replay_compact_quote_projection(str(run.id))
    return [
        row.usd_equivalent
        for row in replay.projection.rows
        if row.usd_equivalent and row.usd_equivalent != "Unavailable"
    ]


def _vendor_row_facts(run: ResearchRun) -> list:
    replay = replay_compact_quote_projection(str(run.id))
    return [
        (row.source_type, str(row.price_amount), row.price_currency)
        for row in replay.projection.rows
        if row.source_type == "VENDOR_API"
    ]


def _clean() -> None:
    ResearchSupplementSnapshot.objects.all().delete()
    ResearchFxSnapshot.objects.all().delete()
    PriceIntelligenceSnapshot.objects.all().delete()
    ResearchRun.objects.all().delete()
    FxObservationStore.objects.all().delete()


def _scenario(tag: str, mode: str | None) -> None:
    _clean()
    _VendorHandler.calls = []
    server = None
    if mode is not None:
        _VendorHandler.mode = mode
        server = ThreadingHTTPServer(("127.0.0.1", 0), _VendorHandler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        os.environ["PI_VENDOR_LOOKUP_BASE_URL"] = (
            f"http://127.0.0.1:{server.server_address[1]}/vendor"
        )
    else:
        os.environ.pop("PI_VENDOR_LOOKUP_BASE_URL", None)
    try:
        t = fxm.TestAuthorityInvariance()
        run_live = t._live_run()
        run_hit = t._cache_hit_run()
        live_rows = _usd_rows(run_live)
        hit_rows = _usd_rows(run_hit)
        live_sup = ResearchSupplementSnapshot.objects.filter(
            run=run_live
        ).count()
        hit_sup = ResearchSupplementSnapshot.objects.filter(
            run=run_hit
        ).count()
        print(f"[{tag}] vendor lookups made: {len(_VendorHandler.calls)}")
        print(f"[{tag}] supplement rows: live={live_sup} hit={hit_sup}")
        print(f"[{tag}] live usd_rows: {live_rows}")
        print(f"[{tag}] hit  usd_rows: {hit_rows}")
        print(f"[{tag}] live vendor rows: {_vendor_row_facts(run_live)}")
        print(f"[{tag}] hit  vendor rows: {_vendor_row_facts(run_hit)}")
        if tag == "A":
            assert live_rows == ["$1,858.780000 USD"], live_rows
            assert hit_rows == ["$6,388.71 USD", "$1,858.780000 USD"], hit_rows
            assert _vendor_row_facts(run_hit) == [
                ("VENDOR_API", "6388.71", "USD")
            ], _vendor_row_facts(run_hit)
            assert _vendor_row_facts(run_live) == []
            print(
                "[A] REPRODUCED: exactly the recorded failure lists "
                "('$1,858.780000 USD' vs ['$6,388.71 USD', "
                "'$1,858.780000 USD']); the extra row is a VENDOR_API row "
                "at price 6388.71 USD from the run's persisted "
                "ResearchSupplementSnapshot (the live run's lookup FAILED "
                "-> no usable observation -> no vendor row)."
            )
        if tag == "B":
            assert live_rows == hit_rows == ["$1,858.780000 USD"], (
                live_rows,
                hit_rows,
            )
            assert _VendorHandler.calls == []
            print(
                "[B] CONTROL PASSES: with PI_VENDOR_LOOKUP_BASE_URL "
                "absent the pipeline makes zero vendor calls and the "
                "assertion holds."
            )
        if tag == "C":
            assert live_rows == hit_rows == [
                "$6,388.71 USD",
                "$1,858.780000 USD",
            ], (live_rows, hit_rows)
            print(
                "[C] CONTROL PASSES: with a symmetric vendor response "
                "BOTH runs carry the identical vendor row and the "
                "assertion holds — the failure requires ASYMMETRIC live "
                "responses, i.e. mutable external vendor data, not a "
                "code defect."
            )
    finally:
        if server is not None:
            server.shutdown()
        _clean()


if __name__ == "__main__":
    print("=== Scenario A: asymmetric live vendor response ===")
    _scenario("A", "asymmetric")
    print()
    print("=== Scenario B: control, vendor env absent ===")
    _scenario("B", None)
    print()
    print("=== Scenario C: control, symmetric vendor response ===")
    _scenario("C", "symmetric")
    print()
    print("F3 REPRO COMPLETE: root cause = the 8A-FX-A1 test executes the")
    print("real pipeline with the ambient PI_VENDOR_LOOKUP_BASE_URL; the")
    print("vendor adapter's dedicated OpenerDirector is outside the test's")
    print("urllib.request.urlopen patch, so live mutable vendor data can")
    print("enter one run's ResearchSupplementSnapshot and project a vendor")
    print("row into the replayed compact quote. Pre-B2-B mechanism (the")
    print("FX test, orchestration, vendor adapter, and FX modules are")
    print("byte-identical between endpoints 82b67b0 and 0b51e23).")
