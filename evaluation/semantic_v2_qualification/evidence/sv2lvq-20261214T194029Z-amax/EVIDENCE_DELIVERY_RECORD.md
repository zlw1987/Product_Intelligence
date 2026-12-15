# Evidence Delivery Record — PRODUCT-INTEL.SEMANTIC-V2-LIVE-QUALIFICATION

Raw evidence delivery (AD-111 follow-up): byte-identical, tracked copies of the
two original raw capture artifacts of record, for ChatGPT final verification.
Additive record — changes nothing else.

## Scope

Source (LOCAL ONLY, gitignored by `.gitignore` line 23 `/semantic_v2_live_captures/`
— protection PRESERVED; originals byte-unchanged):

- `semantic_v2_live_captures/sv2lvq-20261214T194029Z-amax/sv2lvq-20261214T194029Z-amax__direct__amax_qwen3.8-27b.json`
- `semantic_v2_live_captures/sv2lvq-20261214T194029Z-amax/sv2lvq-20261214T194029Z-amax__direct__amax_qwen3.8-27b__manifest.json`

Destination (NEW tracked paths):

- `evaluation/semantic_v2_qualification/evidence/sv2lvq-20261214T194029Z-amax/sv2lvq-20261214T194029Z-amax__direct__amax_qwen3.8-27b.json`
- `evaluation/semantic_v2_qualification/evidence/sv2lvq-20261214T194029Z-amax/sv2lvq-20261214T194029Z-amax__direct__amax_qwen3.8-27b__manifest.json`

## Binding to the previously committed evidence manifest

The AD-111 task committed `tmp_sv2lvq_evidence_manifest.json` (SHA-256
`d170211bdcf982c41fa2ff54cc2e91849194dc3742c949af5d40fc0e2be670d2`, 18,975
bytes), which digest-binds the two original artifacts under
`artifacts.raw_capture_document` / `artifacts.raw_capture_manifest` with the
LOCAL-ONLY flag. That manifest is UNCHANGED by this delivery; the new tracked
paths carry the SAME original digests below.

## Digest binding (original == copy == staged blob)

| artifact | SHA-256 | bytes |
| --- | --- | --- |
| capture JSON | `b96cbd176d644759b50df950f5dac826594c14af8a9d4449f7ab537a3a56c090` | 37,517 |
| capture manifest | `d1e414e549f7b754ef997c34875633b8d054401a827ef332dbddf18b51e662e0` | 21,389 |

Verified BEFORE copying against the committed manifest; copies made as raw
byte copies (no reserialization, redaction, newline conversion, rewriting, or
regeneration); the staged Git blob SHA-256 and size re-verified equal after
`git add`.

## Line-ending normalization check

Both artifacts are pure LF (zero CR bytes). Under the repository
`core.autocrlf=true` + `* text=auto` (`.gitattributes`), no CRLF→LF
transformation applies to these files at staging time, so NO path-specific
`.gitattributes` correction was necessary; the staged blob equality above is
the empirical confirmation.

## Sensitive-data review (repeat, these two files only)

The existing boolean-only scan (`tmp_sv2lvq_sensitive_scan.py` — identical
`KEY_PATTERNS`, forbidden-host derivation from ambient base-URL environment
values, ambient key-value presence checks; values never echoed) was repeated
on the two delivered files only: **CLEAN** (0 problems each). Ambient values
checked at run time: 4 forbidden hostnames + 4 key values (boolean-only).

## Invariants of this delivery

- ZERO new live model calls; no re-capture; no full regression re-run.
- No production code, test, prompt, policy, corpus or report file changed.
- `V2_AUTHORITY_QUALIFIED` and `CURRENT_REVIEW_POLICY_VERSION` unchanged.
- F-2 deployment security HOLD remains OPEN.
- No destructive Git command; no merge, no deployment, no production activation.

## Status

RAW EVIDENCE DELIVERY — PENDING CHATGPT FINAL VERIFICATION. This record does
NOT claim final qualification approval on ChatGPT's behalf.
