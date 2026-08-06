"""Bootstrap the Phase 1 and Phase 2 schema.

The first revision delegates table creation to the SQLAlchemy metadata so a
fresh installation and the existing development database use the same schema.
Future schema changes should be generated with ``alembic revision --autogenerate``.
"""

from alembic import op

from app.db.base import Base
import app.db.models  # noqa: F401


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
