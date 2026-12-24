"""Separate paper accounts from legacy manually recorded fills."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "fa15e1240aa0"
down_revision = "ed431cb13ac2"


def upgrade():
    op.create_table(
        "paper_books",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "owner_id",
            sa.Integer,
            sa.ForeignKey("users.id"),
            unique=True,
            nullable=False,
        ),
        sa.Column("state", JSONB, nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
        *(
            sa.Column(key, sa.DateTime(timezone=True), nullable=False)
            for key in ("observed_at", "published_at", "available_at")
        ),
        sa.Column(
            "ingested_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_paper_books_available_at", "paper_books", ["available_at"])
    op.create_index("ix_paper_books_observed_at", "paper_books", ["observed_at"])

    op.execute("""
    CREATE FUNCTION paper_history_guard() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF OLD.owner_id <> NEW.owner_id OR OLD.state->'capital' IS DISTINCT FROM NEW.state->'capital'
         OR jsonb_array_length(NEW.state->'orders') < jsonb_array_length(OLD.state->'orders')
         OR EXISTS (
           SELECT 1 FROM jsonb_array_elements(OLD.state->'orders') WITH ORDINALITY AS o(item,n)
           WHERE item->>'status' <> 'open'
             AND item IS DISTINCT FROM NEW.state->'orders'->(n::int-1)
         ) THEN
        RAISE EXCEPTION 'Final paper orders and account ownership are immutable';
      END IF;
      RETURN NEW;
    END $$""")
    op.execute(
        "CREATE TRIGGER paper_history BEFORE UPDATE ON paper_books FOR EACH ROW EXECUTE FUNCTION paper_history_guard()"
    )
    op.execute(
        "CREATE TRIGGER protect_paper BEFORE DELETE OR TRUNCATE ON paper_books FOR EACH STATEMENT EXECUTE FUNCTION tv_append_only()"
    )


def downgrade():
    op.drop_table("paper_books")
    op.execute("DROP FUNCTION paper_history_guard()")
