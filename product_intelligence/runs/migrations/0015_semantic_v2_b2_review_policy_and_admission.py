# Generated for PRODUCT-INTEL.SEMANTIC-V2-B2-A: the default-safe persisted
# V2 review representation (contract sections 4.3 / 4.9 — "representation
# early, activation late").
#
# ONE additive migration, two additive fields, nothing else touched:
#
# * ``ResearchRun.review_engine_policy`` — the versioned run-level review
#   engine policy (bounded choices V1_FIRST / V2_PRIMARY, NOT NULL, default
#   V1_FIRST). Historical rows carry the default via the backfill; their
#   behavior is unchanged without any data rewrite. No general
#   configuration, request parameter, web control, or runtime flag may
#   activate V2_PRIMARY in this phase — the column is stamped at creation
#   from the frozen code constant CURRENT_REVIEW_POLICY_VERSION (V1_FIRST)
#   and is immutable after establishment (the model save guard).
#
# * ``AiAssistedReviewCandidate.v2_review_admission`` — the nullable,
#   versioned V2 review-admission classification (contract
#   v2-review-admission/1). NULL for every V1 candidate and every
#   historical row; set exactly once at creation by the runs-owned
#   admission producer (the smallest testable representation — no new
#   model, no new ledger row, no new codec adapter, no ledger schema
#   change).
#
# No other table, constraint, or column is touched; every existing row
# stays legal.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('runs', '0014_vendor_refresh_web_ui_trigger_source'),
    ]

    operations = [
        migrations.AddField(
            model_name='researchrun',
            name='review_engine_policy',
            field=models.CharField(
                choices=[('V1_FIRST', 'V1_FIRST'), ('V2_PRIMARY', 'V2_PRIMARY')],
                default='V1_FIRST',
                editable=False,
                help_text='Versioned run-level review engine policy (V1_FIRST / '
                'V2_PRIMARY). Set at creation from CURRENT_REVIEW_POLICY_VERSION; '
                'immutable after establishment.',
                max_length=16,
            ),
        ),
        migrations.AddField(
            model_name='aiassistedreviewcandidate',
            name='v2_review_admission',
            field=models.JSONField(
                blank=True,
                default=None,
                editable=False,
                help_text='Immutable persisted V2 review-admission classification '
                '(contract v2-review-admission/1). NULL for V1 candidates and for '
                'every historical row; set exactly once at creation by the '
                'runs-owned admission producer and never modified by confirm, '
                'reject, undo, or report rendering.',
                null=True,
            ),
        ),
    ]
