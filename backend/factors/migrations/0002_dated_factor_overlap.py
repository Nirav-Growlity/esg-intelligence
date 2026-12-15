from django.db import migrations

# Two active rows for the same question, context and unit must not cover the same month: today's
# lookup then returns an arbitrary one (factors.md, edge case 12, FIX). The window mirrors the
# lookup in factors.lookup exactly, so the database refuses precisely the overlaps the lookup
# could see:
# - no end year: open-ended, whatever the end month holds;
# - end year and end month: up to the end of that month;
# - end year with no end month: today's equal-year test fails on NULL, so the row matches only
#   up to December of the year before. The upper bound is clamped to the lower one, so a row
#   that can never match is an empty range and overlaps nothing.
# make_date and integer arithmetic only, so the expression is immutable and indexable.
WINDOW = """
daterange(
    make_date(from_year, from_month, 1),
    CASE
        WHEN to_year IS NULL THEN NULL
        ELSE GREATEST(
            make_date(from_year, from_month, 1),
            CASE
                WHEN to_month IS NULL THEN make_date(to_year, 1, 1)
                ELSE make_date(to_year + to_month / 12, to_month % 12 + 1, 1)
            END
        )
    END,
    '[)'
)
"""

ADD = f"""
CREATE EXTENSION IF NOT EXISTS btree_gist;
ALTER TABLE factors_dated_factor
    ADD CONSTRAINT factors_dated_factor_no_overlap EXCLUDE USING gist (
        question_code WITH =,
        context_key WITH =,
        unit_key WITH =,
        ({WINDOW}) WITH &&
    ) WHERE (active);
"""
# The extension stays on reverse: it is shared database state, and re-creating is a no-op.
DROP = "ALTER TABLE factors_dated_factor DROP CONSTRAINT factors_dated_factor_no_overlap;"


class Migration(migrations.Migration):
    dependencies = [("factors", "0001_initial")]
    operations = [migrations.RunSQL(ADD, reverse_sql=DROP)]
