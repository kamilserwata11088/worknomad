"""create submissions table

Revision ID: 0001
Revises:
Create Date: 2024-05-14

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "submissions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("age", sa.Integer(), nullable=False),
        sa.Column("place_of_living", sa.String(length=256), nullable=False),
        sa.Column("gender", sa.String(length=64), nullable=False),
        sa.Column("country_of_origin", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("photo_object_key", sa.String(length=512), nullable=False, unique=True),
        sa.Column("photo_content_type", sa.String(length=128), nullable=False),
        sa.Column("classification_label", sa.String(length=256), nullable=False),
        sa.Column("classification_confidence", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_submissions_user_id", "submissions", ["user_id"], unique=False)
    op.create_index("ix_submissions_age", "submissions", ["age"], unique=False)
    op.create_index("ix_submissions_gender", "submissions", ["gender"], unique=False)
    op.create_index("ix_submissions_place_of_living", "submissions", ["place_of_living"], unique=False)
    op.create_index("ix_submissions_country_of_origin", "submissions", ["country_of_origin"], unique=False)
    op.create_index("ix_submissions_created_at", "submissions", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_submissions_created_at", table_name="submissions")
    op.drop_index("ix_submissions_country_of_origin", table_name="submissions")
    op.drop_index("ix_submissions_place_of_living", table_name="submissions")
    op.drop_index("ix_submissions_gender", table_name="submissions")
    op.drop_index("ix_submissions_age", table_name="submissions")
    op.drop_index("ix_submissions_user_id", table_name="submissions")
    op.drop_table("submissions")
