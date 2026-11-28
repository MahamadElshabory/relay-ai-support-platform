
from alembic import op

revision = "0002_sparse_search"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE INDEX ix_chunks_content_fts
        ON kb_chunks
        USING GIN (to_tsvector('english'::regconfig, content));
    """)


def downgrade():
    op.execute("""
        DROP INDEX ix_chunks_content_fts;
    """)
