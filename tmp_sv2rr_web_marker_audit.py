"""PRODUCT-INTEL.SEMANTIC-V2-RECALL-RECOVERY — Workstream B1: corrected
rendered-HTML marker audit (correction of record, ADDITIVE).

The REAL-PRODUCT-UAT ``tmp_rpuat_web_uat_artifacts/results.json`` of
record reported all 14 section markers FALSE for all 10 scenarios, even
though the saved HTML of record demonstrably contains the relevant
headings and notices. The original detector was a raw whole-document
substring check (``k in html``): it cannot distinguish section headings
from body prose (the template's "Machine Price" / "Reviewed Price"
prose strings are NOT section headings — the real headings are
``<h2>Price intelligence</h2>`` and ``<h2>Reviewed price</h2>``), and
the recorded all-false output is inconsistent with the saved bytes of
record (the committed script's own marker logic, re-run over the saved
bytes, returns the true table — the recorded results.json therefore
does not correspond to the committed script iteration; the committed
script even carries an S5b scenario that the recorded run log (10
scenarios) does not execute). The exact original-defect mechanism is
NOT recoverable from the committed artifacts; what IS established of
record is: (a) the saved HTML bytes contain the required sections,
(b) the recorded marker block is unreliable, and (c) the corrected
re-evaluation below with positive AND negative controls.

This script re-evaluates ONLY the existing saved HTML (no server, no
DB, no model):
  * a stdlib ``html.parser``-based extractor separates VISIBLE text
    (script/style/head excluded) and records the actual HEADING
    boundaries (h1-h4) with their text;
  * each marker is checked against the heading structure where the
    contract renders a heading (the review-surface sections +
    Variant Offers + the AI section), and against visible text (with
    counts + section context) where the contract renders prose;
  * every scenario is checked with POSITIVE controls (the sections /
    notices the scenario must present) and NEGATIVE controls (the
    sections / notices the scenario must NOT present — e.g. no
    confirmed blocks on an unreviewed card, no same-product price
    contribution from a variant, no review cards where the live model
    admitted nothing);
  * each scenario is explicitly labeled LIVE_MODEL_DECISION (the
    rendered run carries the live model's actual recorded decision) or
    RECORDED_RESPONSE_CONSTRUCTED (the candidate was constructed with
    a contract-coherent recorded model response — these are
    workflow-machinery demonstrations and are NOT live-model
    admissions, of which there were zero on the recorded evidence).

Output (additive — the original results.json is preserved unchanged):
  ``tmp_sv2rr_web_markers_corrected.json``
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ART = ROOT / "tmp_rpuat_web_uat_artifacts"

_SKIP = {"script", "style", "noscript", "template", "head"}


class _VisibleTextParser(HTMLParser):
    """Visible text + heading boundaries (stdlib only)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._heading: tuple[int, list[str]] | None = None
        self.visible_parts: list[str] = []
        self.headings: list[dict] = []
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP:
            self._skip_depth += 1
        if tag == "title":
            self._in_title = True
        if tag in ("h1", "h2", "h3", "h4"):
            if self._heading is None:
                self._heading = (int(tag[1]), [])

    def handle_endtag(self, tag):
        if tag in _SKIP and self._skip_depth > 0:
            self._skip_depth -= 1
        if tag == "title":
            self._in_title = False
        if tag in ("h1", "h2", "h3", "h4") and self._heading is not None:
            level, parts = self._heading
            text = re.sub(r"\s+", " ", "".join(parts)).strip()
            self.headings.append({
                "level": level, "text": text,
                "visible_offset": len("".join(self.visible_parts)),
            })
            self._heading = None

    def handle_data(self, data):
        if self._in_title:
            self.title += data
            return
        if self._skip_depth:
            return
        if self._heading is not None:
            self._heading[1].append(data)
        self.visible_parts.append(data)

    @property
    def visible_text(self) -> str:
        return "".join(self.visible_parts)


def extract(path: Path) -> dict:
    parser = _VisibleTextParser()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    return {"title": parser.title.strip(),
            "visible_text": parser.visible_text,
            "headings": parser.headings}


def find_heading(doc: dict, text: str) -> dict | None:
    """A heading whose normalized text contains ``text`` (exact phrase)."""
    for h in doc["headings"]:
        if text in h["text"]:
            return h
    return None


def section_text(doc: dict, heading: dict) -> str:
    """Visible text from the heading to the next heading of the same or
    higher level (the actual section boundary)."""
    start = heading["visible_offset"]
    level = heading["level"]
    end = len(doc["visible_text"])
    for h in doc["headings"]:
        if h["visible_offset"] > start and h["level"] <= level:
            end = h["visible_offset"]
            break
    return doc["visible_text"][start:end]


def text_marker(doc: dict, phrase: str) -> dict:
    """Visible-text marker with count + first owning section."""
    n = doc["visible_text"].count(phrase)
    section = None
    snippet = None
    if n:
        idx = doc["visible_text"].find(phrase)
        for h in reversed(doc["headings"]):
            if h["visible_offset"] <= idx:
                section = h["text"]
                break
        snippet = re.sub(r"\s+", " ",
                         doc["visible_text"][max(0, idx - 60):
                                             idx + len(phrase) + 80])[:200]
    return {"present": n > 0, "count": n, "section": section,
            "snippet": snippet}


def heading_marker(doc: dict, phrase: str) -> dict:
    h = find_heading(doc, phrase)
    if h is None:
        return {"present": False, "heading": None, "section_text": None,
                "count": 0}
    body = section_text(doc, h)
    return {"present": True, "heading": h["text"],
            "section_text": re.sub(r"\s+", " ", body)[:400],
            "count": sum(1 for x in doc["headings"] if phrase in x["text"])}


def review_markers_corrected(doc: dict) -> dict:
    """The corrected marker table: heading-boundary checks for the
    contract's rendered sections; visible-text checks for the notices
    (with counts + owning section)."""
    return {
        # --- section headings (actual boundaries) ---
        "ai_review_section": heading_marker(doc, "AI-assisted evidence & review"),
        "same_product_awaiting_section": heading_marker(doc, "Same-product proposals awaiting review"),
        "same_product_confirmed_section": heading_marker(doc, "Confirmed same-product offers"),
        "variant_awaiting_section": heading_marker(doc, "Suspected variants awaiting review"),
        "variant_confirmed_section": heading_marker(doc, "Confirmed variant offers"),
        "review_evidence_unavailable_section": heading_marker(doc, "Review evidence unavailable"),
        "variant_offers_section": heading_marker(doc, "Variant Offers"),
        "price_intelligence_section": heading_marker(doc, "Price intelligence"),
        "reviewed_price_section": heading_marker(doc, "Reviewed price"),
        "rejected_block": text_marker(doc, "Rejected proposals"),
        # --- notices / labels (visible text) ---
        "proposal_framing": text_marker(doc, "The AI match below is a PROPOSAL"),
        "card_proposal_notice": text_marker(doc, "AI match is a proposal, not a verified identity"),
        "not_price_eligible_condition": text_marker(doc, "not price-eligible for the Reviewed Price: condition not stated"),
        "no_persisted_price_evidence": text_marker(doc, "no persisted price evidence"),
        "price_not_available": text_marker(doc, "Not available"),
        "no_price_groups": text_marker(doc, "No price groups are available"),
        "rejected_no_contribution": text_marker(doc, "no price contribution of any kind"),
        "sales_unit_unknown_label": text_marker(doc, "Sales unit unknown — not normalized"),
        "suspected_variant_label": text_marker(doc, "Suspected variant — pending verification"),
        "price_snapshot_recorded_label": text_marker(doc, "Price snapshot recorded"),
        "variant_never_price_block": text_marker(doc, "never same-product price, never a quote row"),
        "aggregation_unknown": text_marker(doc, "No comparable price was established for this request"),
    }


_CARD_ID_RE = re.compile(r'id="ai-candidate-[0-9a-f-]{36}"')


def cards_in_section(doc: dict, heading_phrase: str) -> int:
    h = find_heading(doc, heading_phrase)
    if h is None:
        return 0
    return len(_CARD_ID_RE.findall(section_text(doc, h)))


def semantic_presentation_state(doc: dict) -> dict:
    """The F-UX-1 state: does the report present ANYTHING about the
    semantic evaluation (cards or the review-surface sections)?"""
    cards = sum(cards_in_section(doc, p) for p in (
        "Same-product proposals awaiting review",
        "Confirmed same-product offers",
        "Suspected variants awaiting review",
        "Confirmed variant offers",
    ))
    rejected = "Rejected proposals" in doc["visible_text"]
    ai_section = find_heading(doc, "AI-assisted evidence & review") is not None
    return {"ai_section_present": ai_section,
            "review_cards_present": cards,
            "rejected_present": rejected,
            "semantic_evaluation_presentation_missing": (
                not ai_section and cards == 0 and not rejected
            )}


# ---------------------------------------------------------------------------
# Scenario expectations (positive + negative controls), of record.
# Positive = the scenario MUST present; negative = the scenario MUST NOT
# present. These follow from the frozen B2-B4 presentation contract (the
# six candidate states, the separate variant block, the truthful
# price-eligibility notes) — not from the rendered bytes.
# ---------------------------------------------------------------------------

S1_BEFORE = {
    "positive": ["ai_review_section", "same_product_awaiting_section",
                 "proposal_framing", "card_proposal_notice",
                 "price_intelligence_section"],
    "negative": ["same_product_confirmed_section",
                 "variant_awaiting_section", "variant_confirmed_section",
                 "variant_offers_section", "rejected_block",
                 "not_price_eligible_condition", "no_price_groups",
                 "reviewed_price_section"],
}
S1_AFTER = {
    "positive": ["ai_review_section", "same_product_confirmed_section",
                 "proposal_framing", "price_intelligence_section",
                 "reviewed_price_section", "no_price_groups",
                 "not_price_eligible_condition"],
    "negative": ["same_product_awaiting_section",
                 "variant_awaiting_section", "variant_confirmed_section",
                 "variant_offers_section", "rejected_block",
                 "sales_unit_unknown_label"],
}
S2_BEFORE = {
    "positive": ["ai_review_section", "variant_awaiting_section",
                 "proposal_framing"],
    "negative": ["same_product_awaiting_section",
                 "same_product_confirmed_section",
                 "variant_confirmed_section", "variant_offers_section",
                 "reviewed_price_section"],
}
S2_AFTER = {
    "positive": ["ai_review_section", "variant_confirmed_section",
                 "variant_offers_section", "suspected_variant_label",
                 "price_snapshot_recorded_label",
                 "sales_unit_unknown_label",
                 "variant_never_price_block"],
    "negative": ["variant_awaiting_section",
                 "same_product_awaiting_section",
                 "same_product_confirmed_section", "rejected_block",
                 "reviewed_price_section"],
}
S3 = {
    "positive": ["ai_review_section", "rejected_block",
                 "rejected_no_contribution"],
    "negative": ["same_product_awaiting_section",
                 "same_product_confirmed_section",
                 "variant_awaiting_section", "variant_confirmed_section",
                 "variant_offers_section"],
}
S4 = {
    "positive": ["ai_review_section", "same_product_awaiting_section",
                 "proposal_framing", "card_proposal_notice"],
    "negative": ["same_product_confirmed_section",
                 "variant_awaiting_section", "variant_confirmed_section",
                 "rejected_block", "variant_offers_section",
                 "no_price_groups", "not_price_eligible_condition",
                 "reviewed_price_section"],
}
S5 = {
    "positive": ["ai_review_section", "same_product_confirmed_section",
                 "price_not_available", "no_persisted_price_evidence",
                 "reviewed_price_section", "no_price_groups"],
    "negative": ["same_product_awaiting_section", "rejected_block",
                 "variant_offers_section"],
}
S6_BEFORE = {
    "positive": ["ai_review_section", "same_product_awaiting_section",
                 "proposal_framing", "price_intelligence_section"],
    "negative": ["same_product_confirmed_section",
                 "variant_offers_section", "reviewed_price_section"],
}
S6_AFTER = {
    "positive": ["ai_review_section", "same_product_confirmed_section",
                 "price_intelligence_section", "reviewed_price_section",
                 "no_price_groups", "not_price_eligible_condition"],
    "negative": ["same_product_awaiting_section", "variant_offers_section"],
}
S6B_BEFORE = {
    "positive": ["ai_review_section", "variant_awaiting_section",
                 "proposal_framing"],
    "negative": ["variant_confirmed_section",
                 "same_product_confirmed_section",
                 "variant_offers_section", "reviewed_price_section"],
}
S6B_AFTER = {
    "positive": ["ai_review_section", "variant_confirmed_section",
                 "variant_awaiting_section", "variant_offers_section",
                 "suspected_variant_label", "sales_unit_unknown_label",
                 "price_snapshot_recorded_label"],
    "negative": ["same_product_confirmed_section",
                 "same_product_awaiting_section",
                 "reviewed_price_section"],
}
P1_S7 = {
    "positive": ["price_intelligence_section"],
    "negative": ["ai_review_section",
                 "same_product_awaiting_section",
                 "same_product_confirmed_section",
                 "variant_awaiting_section", "variant_confirmed_section",
                 "variant_offers_section", "rejected_block"],
}

SCENARIOS = [
    # (results.json scenario tag, page key, file, expectations, mode, note)
    ("P1_nomatch_ledger", "page", "P1_nomatch_ledger.html", P1_S7,
     "LIVE_MODEL_DECISION",
     "the rendered run carries the LIVE model's recorded NO_MATCH/HIGH "
     "decision (RPUAT-008); no candidate was constructed"),
    ("P1_uncertain_ledger", "page", "P1_uncertain_ledger.html", P1_S7,
     "LIVE_MODEL_DECISION",
     "the rendered run carries the LIVE model's recorded UNCERTAIN/MEDIUM "
     "abstention (RPUAT-011, PACKAGING_QUANTITY listed); no candidate "
     "was constructed"),
    ("S7_no_usable_price", "page", "S7_no_usable_same_product_price.html",
     P1_S7, "LIVE_MODEL_DECISION",
     "live-evidence run (RPUAT-002, the recorded samsung.com page whose "
     "own JSON-LD publishes price 'undefined'); the live model's recorded "
     "decision carried no admission — no candidate was constructed"),
    ("S1_same_product_confirm", "before", "S1_before_confirm.html",
     S1_BEFORE, "RECORDED_RESPONSE_CONSTRUCTED",
     "constructed with a contract-coherent RECORDED MATCH response over "
     "the recorded oempcworld evidence — NOT a live-model admission (the "
     "live evaluation of this evidence, RPUAT-001, abstained "
     "UNCERTAIN)"),
    ("S1_same_product_confirm", "after", "S1_after_confirm.html", S1_AFTER,
     "RECORDED_RESPONSE_CONSTRUCTED",
     "confirmation of the RECORDED-response candidate — workflow "
     "machinery, not a live-model admission"),
    ("S2_variant_confirm", "before", "S2_before_confirm.html", S2_BEFORE,
     "RECORDED_RESPONSE_CONSTRUCTED",
     "constructed RECORDED MATCH + REVISION_OR_SUFFIX over the recorded "
     "Micron JABYY catalog sibling — not a live-model admission (the "
     "live evaluation RPUAT-051 abstained UNCERTAIN)"),
    ("S2_variant_confirm", "after", "S2_after_confirm.html", S2_AFTER,
     "RECORDED_RESPONSE_CONSTRUCTED",
     "confirmation of the RECORDED-response variant — the variant offers "
     "block is display-only; zero price contribution by construction"),
    ("S3_reject", "page", "S3_rejected.html", S3,
     "RECORDED_RESPONSE_CONSTRUCTED",
     "rejection of a RECORDED-response candidate — not a live-model "
     "admission"),
    ("S4_unreviewed", "page", "S4_unreviewed.html", S4,
     "RECORDED_RESPONSE_CONSTRUCTED",
     "CORRECTION OF RECORD (B1): this is a CONSTRUCTED scenario — the "
     "candidate exists only under the recorded MATCH response. The LIVE "
     "evaluation of the same recorded evidence (RPUAT-001) abstained "
     "UNCERTAIN and admitted nothing, so no live-model unreviewed "
     "candidate exists on this evidence. Prior descriptions presenting "
     "S4 as a live-model surface state are inaccurate."),
    ("S5_confirmed_incomplete_commercial", "page",
     "S5_confirmed_no_price.html", S5,
     "RECORDED_RESPONSE_CONSTRUCTED",
     "RECORDED-response candidate over the recorded samsung.com page "
     "(price 'undefined' in its own JSON-LD) — truthful exclusion; not a "
     "live-model admission. NOTE (correction of record): the committed "
     "script of record additionally defines an S5b shape (the recorded "
     "exxactcorp price-without-currency page) that the recorded run log "
     "(10 scenarios) does not execute — the S5b rendered evidence is NOT "
     "in the saved artifacts of record; it is named here only to "
     "reconcile the script/artifact discrepancy, not claimed as "
     "executed."),
    ("S6_mixed_report", "before", "S6_mixed_before.html", S6_BEFORE,
     "RECORDED_RESPONSE_CONSTRUCTED",
     "mixed report: V1-EXACT machine-accepted offer (recorded exxactcorp "
     "page) + RECORDED-response V2 candidate — the candidate is not a "
     "live-model admission"),
    ("S6_mixed_report", "after", "S6_mixed_after.html", S6_AFTER,
     "RECORDED_RESPONSE_CONSTRUCTED",
     "confirmation of the RECORDED-response candidate in the mixed "
     "report"),
    ("S6b_mixed_report_with_variant", "before",
     "S6b_mixed_variant_before.html", S6B_BEFORE,
     "RECORDED_RESPONSE_CONSTRUCTED",
     "base V1-EXACT (no machine price — the catalog publishes no price) "
     "+ two RECORDED-response variant candidates"),
    ("S6b_mixed_report_with_variant", "after",
     "S6b_mixed_variant_after.html", S6B_AFTER,
     "RECORDED_RESPONSE_CONSTRUCTED",
     "one RECORDED-response variant confirmed + one left unreviewed — "
     "variants contribute nothing to any price surface"),
]

# The original 14-marker key -> the corrected marker key it maps to.
ORIGINAL_KEY_MAP = (
    ("proposal_framing", "proposal_framing"),
    ("same_product_awaiting", "same_product_awaiting_section"),
    ("same_product_confirmed", "same_product_confirmed_section"),
    ("variant_awaiting", "variant_awaiting_section"),
    ("variant_confirmed", "variant_confirmed_section"),
    ("rejected_block", "rejected_block"),
    ("unavailable_block", "review_evidence_unavailable_section"),
    ("variant_offers_block", "variant_offers_section"),
    ("reviewed_price_label", "reviewed_price_section"),
    ("machine_price_label", "price_intelligence_section"),
    ("sales_unit_unknown_label", "sales_unit_unknown_label"),
    ("suspected_variant_label", "suspected_variant_label"),
    ("price_snapshot_recorded_label", "price_snapshot_recorded_label"),
    ("ai_review_heading", "ai_review_section"),
)


def run_controls(expectations: dict, markers: dict) -> dict:
    pos = {k: bool(markers[k]["present"]) for k in expectations["positive"]}
    neg = {k: not markers[k]["present"] for k in expectations["negative"]}
    return {"positive_controls": pos,
            "negative_controls": neg,
            "all_controls_pass": all(pos.values()) and all(neg.values())}


def main() -> int:
    results = json.loads((ART / "results.json").read_text(encoding="utf-8"))
    out = []
    all_ok = True
    for (tag, page_key, fname, expectations, mode, note) in SCENARIOS:
        rec = next(r for r in results
                   if r["scenario"] == tag and page_key in r)
        fpath = ART / fname
        doc = extract(fpath)
        markers = review_markers_corrected(doc)
        state = semantic_presentation_state(doc)
        controls = run_controls(expectations, markers)
        original = (rec.get("markers") if page_key == "page"
                    else rec.get(f"markers_{page_key}")) or {}
        out.append({
            "scenario": tag,
            "page": page_key,
            "file": str(fpath.relative_to(ROOT)),
            "file_sha256": hashlib.sha256(fpath.read_bytes()).hexdigest(),
            "evidence_mode": mode,
            "mode_note": note,
            "document_title": doc["title"],
            "headings": [h["text"] for h in doc["headings"]],
            "semantic_evaluation_presentation": state,
            "corrected_markers": markers,
            "original_recorded_markers": original,
            "original_vs_corrected": {
                orig_key: {"original": original.get(orig_key),
                           "corrected": bool(markers[new_key]["present"])}
                for orig_key, new_key in ORIGINAL_KEY_MAP
            },
            "controls": controls,
        })
        all_ok = all_ok and controls["all_controls_pass"]
    payload = {
        "correction_of_record": True,
        "supersedes": ("the 'markers' / 'markers_before' / "
                       "'markers_after' blocks of "
                       "tmp_rpuat_web_uat_artifacts/results.json (that "
                       "file is PRESERVED unchanged — all 14 markers "
                       "recorded false for all 10 scenarios, which is "
                       "inconsistent with the saved HTML bytes of "
                       "record; the corrected table below is the "
                       "re-evaluation over those same bytes)"),
        "method": ("stdlib html.parser: visible text (script/style/head "
                   "excluded) + actual h1-h4 heading boundaries; "
                   "sections checked by heading, notices by visible "
                   "text with count + owning section"),
        "honesty_note": ("the RECORDED_RESPONSE_CONSTRUCTED scenarios "
                         "(S1-S6b) demonstrate the human-review "
                         "WORKFLOW machinery under contract-coherent "
                         "recorded model responses; they are NOT "
                         "live-model admissions — the live model "
                         "admitted zero candidates on the recorded "
                         "evidence (Workstream B of record)"),
        "scenarios": out,
        "all_controls_pass": all_ok,
    }
    out_path = ROOT / "tmp_sv2rr_web_markers_corrected.json"
    out_path.write_text(json.dumps(payload, indent=1, ensure_ascii=False),
                        encoding="utf-8")
    for s in out:
        c = s["controls"]
        print(f"{s['scenario']}/{s['page']}: controls "
              f"{'PASS' if c['all_controls_pass'] else 'FAIL'} "
              f"(positive {sum(c['positive_controls'].values())}/"
              f"{len(c['positive_controls'])}, negative "
              f"{sum(c['negative_controls'].values())}/"
              f"{len(c['negative_controls'])}); "
              f"presentation_missing="
              f"{s['semantic_evaluation_presentation']['semantic_evaluation_presentation_missing']}")
        if not c["all_controls_pass"]:
            for k, v in {**c["positive_controls"], **c["negative_controls"]}.items():
                if not v:
                    print(f"   failed: {k}")
    print(f"\nALL CONTROLS PASS: {all_ok}")
    print(f"recorded: {out_path}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
