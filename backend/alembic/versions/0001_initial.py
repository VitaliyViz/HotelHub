"""Initial PostgreSQL schema.

Revision ID: 0001_initial
"""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def _schema():
    # Frozen snapshot: later ORM edits do not change this migration.
    spec = spec_from_file_location("hotelhub_schema_v1", Path(__file__).parents[1] / "schema_v1.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Base.metadata


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    _schema().create_all(bind=op.get_bind(), checkfirst=False)


def downgrade():
    _schema().drop_all(bind=op.get_bind(), checkfirst=False)
    # Leave btree_gist installed: it may be shared by other objects.
