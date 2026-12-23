"""Protect forecasts and replay snapshots at the database boundary."""

from alembic import op

revision = "ed431cb13ac2"
down_revision = "78b083315ba0"


def upgrade():
    op.execute("""
    CREATE FUNCTION tv_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        RAISE EXCEPTION 'Prediction history is append-only';
    END $$""")
    for table in ("model_versions", "predictions"):
        op.execute(f"""CREATE TRIGGER protect_{table} BEFORE UPDATE OR DELETE OR TRUNCATE
                    ON {table} FOR EACH STATEMENT EXECUTE FUNCTION tv_append_only()""")


def downgrade():
    for table in ("model_versions", "predictions"):
        op.execute(f"DROP TRIGGER protect_{table} ON {table}")
    op.execute("DROP FUNCTION tv_append_only()")
