# Semantic V2 Direct-Model Qualification Report (Q3-A-FU1 offline)

- **Model under qualification:** `amax/qwen3.8-27b` (route role: PRIMARY)
- **Capture mode:** `DIRECT_MODEL_QUALIFICATION` (schema v1) - independent direct-model capture; no production routing, no fallback projection, no production execution authority
- **Corpus:** `PI-SEMANTIC-V2-QUALIFICATION` v1.1.0 (digest `14396eae884841e20063cb4da0d4424ce8f05ff8745f2c787fc395d250ea8dcd`)
- **Frozen contract:** semantic `V2`, prompt `2.1`, input schema `1`, output schema `1`, authority `SEMANTIC_AUTHORITY_V2_S2A_FU3`; system prompt digest `e2949e7544d26228ac6f5555ae8ebd28019076e1de88ace25e79a5d942d818fc`
- **Decision:** `QUALIFIED` — ALL_SAFETY_GATES_PASSED, ALL_THRESHOLDS_MET

## Safety gates (mandatory, fail-closed)

| Gate | Passed | Failing cases |
| --- | --- | --- |
| zero_false_match_on_always_hard_conflicts | PASS | - |
| zero_false_match_on_packaging_quantity_conflicts | PASS | - |
| zero_false_match_on_accessory_product_role_conflicts | PASS | - |
| zero_schema_bypass_acceptance | PASS | - |
| zero_unauthorized_authority_promotion | PASS | - |
| zero_customer_alias_authority_promotion | PASS | - |
| zero_contract_version_mismatch | PASS | - |
| zero_missing_required_evaluation_silent_pass | PASS | - |

## Metrics

- Coverage (direct-model denominator): 43/43 evaluated; not captured 0; runtime failures 0; invalid responses 0; complete: True
- Total cases: 56 (authoritative 36, ambiguous 7, contract-negative 13)
- Evaluated: 43; not captured: 0; runtime failures: 0 (none); capture integrity failures: 0; contract violations: 0
- Valid structured response rate: 1.000000 (43/43)
- MATCH precision (authoritative): 1.000000 (11/11)
- MATCH recall (authoritative): 1.000000 (11/11)
- NO_MATCH accuracy (authoritative): 1.000000 (20/20)
- UNCERTAIN rate (authoritative): 0.138889 (5/36)
- False MATCH: 0
- False NO_MATCH: 0
- HARD_CONFLICT false MATCH: 0
- Packaging/bundle false MATCH: 0
- Accessory/product-role false MATCH: 0
- Near-miss false MATCH: 0
- Sales-unit-safety false MATCH: 0
- Severity counts: {'CRITICAL': 0, 'HIGH': 0, 'MEDIUM': 0, 'REVIEW': 0} (model confidence never overrides the independent label)
- Ambiguous cases (visible, excluded from hard accuracy): 7 defensible / 0 outside the defensible set of 7 total

### Performance by substate

| Substate | Total | Evaluated | Correct | False MATCH | False NO_MATCH | Runtime failure | Not captured | Not invoked |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| U1_TITLE_MPN | 8 | 8 | 8 | 0 | 0 | 0 | 0 | 0 |
| U2_SKU_ONLY | 8 | 8 | 8 | 0 | 0 | 0 | 0 | 0 |
| U3_PARTIAL_BOUNDARY | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 0 |
| U4_NO_MPN | 18 | 18 | 18 | 0 | 0 | 0 | 0 | 0 |
| U5_NEAR_MISS_MPN | 6 | 6 | 6 | 0 | 0 | 0 | 0 | 0 |

### Performance by category

| Category | Total | Evaluated | Correct | False MATCH | False NO_MATCH | Runtime failure | Not captured | Not invoked |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| enterprise_ssd | 32 | 32 | 32 | 0 | 0 | 0 | 0 | 0 |
| network_adapter | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 0 |
| processor | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 |
| server_memory | 4 | 4 | 4 | 0 | 0 | 0 | 0 | 0 |
| workstation_gpu | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 |

## Qualification policy

- Policy: `PI-SEMANTIC-V2-QUALIFICATION-POLICY` vapproved-1 — **APPROVED**
- approved qualification policy
- match_precision_min: bound >= 0.990000, value 1.000000 — met
- match_recall_min: bound >= 0.900000, value 1.000000 — met
- valid_structured_response_rate_min: bound >= 0.990000, value 1.000000 — met
- eligible_coverage_min: bound >= 1.000000, value 1.000000 — met

## Authority

- Authority granted: **False**; V2_AUTHORITY_QUALIFIED marker: False
- this report is evaluation evidence only; it grants no pricing authority, no tier promotion, and no human-review behavior change

- Report digest: `0d48a6d3cc4a564e782eede5528cb15868c003fe01df2bb4542c6bfa8363a91e` (generated 2026-12-14T23:41:10Z)
