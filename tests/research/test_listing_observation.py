"""The raw listing observation contract (PRODUCT-INTEL.3A).

What it accepts, what it refuses, and — most of what matters — which fields it
deliberately does not have. A numeric price field on this contract would let a
page's text enter arithmetic as though it were a verified market observation,
which is the same argument that kept one off `SearchResult` in 2B (AD-039).
"""

from __future__ import annotations

from dataclasses import fields

import pytest

from product_intelligence.research import MAX_DESCRIPTION_TEXT_LENGTH
from product_intelligence.research.listings import ExtractionMethod, ListingObservation

URL = "https://example.com/product/1"


def _observation(**overrides) -> ListingObservation:
    values = {"source_url": URL, "extraction_method": ExtractionMethod.JSON_LD}
    values.update(overrides)
    return ListingObservation(**values)


class TestTheFieldList:
    def test_the_contract_is_exactly_these_fields(self) -> None:
        """Asserted exactly, so a later phase widening it has to say so.

        The absent fields are the point: no `Decimal`, no currency enum, no
        quantity, no unit price, no condition or availability vocabulary, no
        accept/reject decision, no score, no confidence.

        Recorded in-place evolution (SEMANTIC-V2-A1, approved bounded
        implementation): ONE additive named RAW field —
        `description_text` (the page-published description /
        specification text; the same strip-or-None discipline as its
        siblings; explicitly absent when the extractor's bounded rule
        publishes none). It is appended AFTER `raw_reference`, so every
        pre-existing field keeps its position; the design of record
        (PRODUCT-INTEL.SEMANTIC-V2-PRODUCT-CONTRACT-AMENDMENT section
        4.11, FU3 F1) records this as a 3A frozen-contract ADDITION.
        """
        assert [field.name for field in fields(ListingObservation)] == [
            "source_url",
            "extraction_method",
            "product_title",
            "manufacturer_part_number_text",
            "sku_text",
            "brand_text",
            "price_text",
            "currency_text",
            "availability_text",
            "condition_text",
            "seller_text",
            "offer_url_text",
            "raw_reference",
            "description_text",
        ]

    @pytest.mark.parametrize(
        "forbidden",
        [
            "price",
            "price_decimal",
            "amount",
            "currency",
            "unit_price",
            "quantity",
            "pack_size",
            "condition",
            "availability",
            "accepted",
            "rejected",
            "decision",
            "reason",
            "confidence",
            "score",
            "match_type",
            "identity",
            "rank",
            "shipping_cost",
        ],
    )
    def test_no_normalized_or_decided_field_exists(self, forbidden: str) -> None:
        assert forbidden not in {field.name for field in fields(ListingObservation)}

    def test_every_observed_field_is_text_or_absent(self) -> None:
        """The type annotations are part of the guarantee, not decoration."""
        annotations = {field.name: field.type for field in fields(ListingObservation)}

        for name, annotation in annotations.items():
            if name == "extraction_method":
                continue
            assert "str" in str(annotation), (name, annotation)


class TestConstruction:
    def test_it_records_what_a_page_published(self) -> None:
        observation = _observation(
            product_title="A Thing",
            manufacturer_part_number_text="ABC-123",
            sku_text="R-99",
            brand_text="Acme",
            price_text="199.00",
            currency_text="USD",
            availability_text="https://schema.org/InStock",
            condition_text="https://schema.org/NewCondition",
            seller_text="Reseller Ltd",
            offer_url_text="/offers/1",
            raw_reference='{"@type": "Product"}',
        )

        assert observation.price_text == "199.00"
        assert observation.has_price_text is True
        assert observation.has_published_part_number is True

    def test_a_source_url_is_required(self) -> None:
        with pytest.raises(ValueError, match="re-open"):
            _observation(source_url="   ")

    def test_the_extraction_method_must_be_a_vocabulary_member(self) -> None:
        with pytest.raises(TypeError):
            _observation(extraction_method="JSON_LD")

    def test_an_absent_field_stays_absent(self) -> None:
        observation = _observation()

        assert observation.price_text is None
        assert observation.has_price_text is False
        assert observation.has_published_part_number is False

    def test_a_blank_value_is_the_same_as_absent(self) -> None:
        """"The page said nothing here" gets one representation."""
        assert _observation(price_text="   ").price_text is None

    def test_it_is_frozen(self) -> None:
        observation = _observation(price_text="199.00")

        with pytest.raises(Exception):
            observation.price_text = "1.00"  # type: ignore[misc]

    @pytest.mark.parametrize("value", [199.0, 199, True, ["199"], {"v": "199"}])
    def test_a_non_text_observation_is_a_caller_defect(self, value: object) -> None:
        """Converting on the way in is what this contract exists to prevent."""
        with pytest.raises(TypeError):
            _observation(price_text=value)

    def test_a_non_string_raw_reference_is_refused(self) -> None:
        """Preserved material is opaque, not a structure to read a key out of."""
        with pytest.raises(TypeError):
            _observation(raw_reference={"@type": "Product"})


class TestValuesAreKeptAsPublished:
    @pytest.mark.parametrize(
        "published",
        [
            "1,055.85",
            "$1055.85",
            "USD 1,055.85",
            "undefined",
            "Call for pricing",
            "0.00",
            "1055.85 - 1299.00",
        ],
    )
    def test_a_price_is_stored_character_for_character(self, published: str) -> None:
        assert _observation(price_text=published).price_text == published

    def test_a_published_part_number_keeps_a_prefix_a_real_page_wrote(self) -> None:
        """Stripping `mpn:` is a normalization rule, and 3A makes none."""
        observation = _observation(manufacturer_part_number_text="mpn:MZ-QL23T800")

        assert observation.manufacturer_part_number_text == "mpn:MZ-QL23T800"

    def test_interior_whitespace_is_never_rewritten(self) -> None:
        assert _observation(product_title="A   spaced   name").product_title == (
            "A   spaced   name"
        )

    def test_a_non_vocabulary_availability_is_kept(self) -> None:
        assert _observation(availability_text="false").availability_text == "false"


class TestExtractionMethod:
    def test_exactly_the_implemented_mechanisms_are_declared(self) -> None:
        """The mixed variants are real provenance states, not placeholders."""
        assert {member.name for member in ExtractionMethod} == {
            "JSON_LD",
            "META",
            "JSON_LD_WITH_VISIBLE_MPN",
            "META_WITH_VISIBLE_MPN",
        }

    def test_a_mechanism_is_not_a_trustworthiness_rating(self) -> None:
        """No ordering, no score, no confidence mapping.

        A JSON-LD price is still one page's claim — the recorded manufacturer
        fixture publishes the literal string `undefined` in exactly that
        position.
        """
        assert not hasattr(ExtractionMethod, "confidence")
        for member in ExtractionMethod:
            assert isinstance(member.value, str)


class TestDescriptionTextSemantics:
    """SEMANTIC-V2-A1: the additive named RAW description field.

    Same discipline as its siblings: untrusted external content, kept as
    the page wrote it, explicitly absent when nothing is published.
    """

    def test_a_published_description_is_carried_as_raw_text(self) -> None:
        observation = _observation(description_text="  3.84TB enterprise SSD.  ")

        assert observation.description_text == "3.84TB enterprise SSD."

    def test_interior_whitespace_is_never_rewritten(self) -> None:
        observation = _observation(
            description_text="Line one\nLine two   with gaps"
        )

        assert observation.description_text == "Line one\nLine two   with gaps"

    def test_a_missing_description_is_explicitly_absent(self) -> None:
        assert _observation().description_text is None

    def test_a_blank_description_is_the_same_as_absent(self) -> None:
        """"The page said nothing here" gets one representation."""
        assert _observation(description_text="   ").description_text is None

    @pytest.mark.parametrize("value", [199.0, 199, True, ["x"], {"v": "x"}])
    def test_a_non_text_description_is_a_caller_defect(self, value: object) -> None:
        """Converting on the way in is what this contract exists to prevent."""
        with pytest.raises(TypeError):
            _observation(description_text=value)


class TestBoundedDescriptionText:
    """SEMANTIC-V2-A1-FU1: the bounded RAW description limit.

    The accepted description text (after the surrounding-whitespace
    normalization) is bounded to `MAX_DESCRIPTION_TEXT_LENGTH` characters.
    An accepted description longer than the bound is UNSUPPORTED content:
    the field stays explicitly `None` — never truncated, never presented
    as the page's complete description, with the rest of the observation
    unaffected. The bound applies to directly constructed observations
    (this class) as much as to extracted ones.
    """

    def test_the_documented_bound_is_pinned(self) -> None:
        """The limit of record is the frozen publication constant: 10,000
        characters of accepted (normalized) text — bounded against the
        supported V2 input budget (see the constant's docstring of
        record)."""
        assert MAX_DESCRIPTION_TEXT_LENGTH == 10_000

    def test_a_description_of_exactly_the_bound_is_carried_verbatim(self) -> None:
        """Positive boundary: the accepted text of exactly
        MAX_DESCRIPTION_TEXT_LENGTH characters (interior whitespace
        included) is preserved exactly — the bound cuts nothing real.
        """
        published = "a" * (MAX_DESCRIPTION_TEXT_LENGTH - 7) + "  tail."
        assert len(published) == MAX_DESCRIPTION_TEXT_LENGTH

        observation = _observation(description_text=published)

        assert observation.description_text == published
        assert len(observation.description_text) == MAX_DESCRIPTION_TEXT_LENGTH

    def test_a_description_one_over_the_bound_stays_explicitly_absent(self) -> None:
        """Negative boundary: one character over the bound is unsupported
        content — explicit absence, the same representation as "the page
        said nothing here".
        """
        published = "b" * (MAX_DESCRIPTION_TEXT_LENGTH + 1)

        observation = _observation(description_text=published)

        assert observation.description_text is None

    def test_the_bound_applies_after_the_surrounding_whitespace_normalization(self) -> None:
        """The bound is checked on the ACCEPTED (stripped) form: padding
        that strip-or-None removes does not count against the limit, and
        the accepted text is preserved exactly.
        """
        exactly = "c" * MAX_DESCRIPTION_TEXT_LENGTH
        padded_ok = f"  {exactly}  "  # raw 10,004; accepted 10,000
        padded_over = "  " + "d" * (MAX_DESCRIPTION_TEXT_LENGTH + 1) + "  "  # accepted 10,001

        assert _observation(description_text=padded_ok).description_text == exactly
        assert _observation(description_text=padded_over).description_text is None

    def test_an_oversized_description_is_never_truncated_or_partial(self) -> None:
        """Fail-safe: no prefix of the oversized text is stored anywhere on
        the observation — it is absent, not "complete up to N characters".
        """
        oversized = "e" * (MAX_DESCRIPTION_TEXT_LENGTH + 100)

        observation = _observation(
            description_text=oversized,
            raw_reference='{"@type": "Product", "description": "e"}',
        )

        assert observation.description_text is None
        for field in fields(observation):
            value = getattr(observation, field.name)
            if isinstance(value, str):
                assert oversized[:MAX_DESCRIPTION_TEXT_LENGTH] not in value

    def test_an_oversized_description_leaves_every_other_field_untouched(self) -> None:
        """Fail-safe: the unsupported description drops only the
        description channel; the rest of the observation (the evidence
        3B / 3C / 4A depend on) is preserved exactly.
        """
        observation = _observation(
            product_title="A Thing",
            manufacturer_part_number_text="ABC-123",
            price_text="199.00",
            currency_text="USD",
            seller_text="Reseller Ltd",
            raw_reference='{"@type": "Product"}',
            description_text="f" * (MAX_DESCRIPTION_TEXT_LENGTH + 1),
        )

        assert observation.product_title == "A Thing"
        assert observation.manufacturer_part_number_text == "ABC-123"
        assert observation.price_text == "199.00"
        assert observation.currency_text == "USD"
        assert observation.seller_text == "Reseller Ltd"
        assert observation.raw_reference == '{"@type": "Product"}'
        assert observation.description_text is None
