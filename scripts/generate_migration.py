#!/usr/bin/env python3
"""Generate initial Alembic migration offline."""

import os

os.environ["DATABASE_URL"] = "sqlite:///./temp_migrate.db"
os.environ["DATABASE_URL_SYNC"] = "sqlite:///./temp_migrate.db"

from src.models.__all_models import *  # noqa: F401, F403
from src.models.base import Base

lines = [
    '"""initial_schema',
    "",
    "Revision ID: 001_initial_schema",
    "Revises: None",
    "Create Date: 2026-07-20",
    '"""',
    "from typing import Sequence, Union",
    "",
    "from alembic import op",
    "import sqlalchemy as sa",
    "",
    "revision: str = '001_initial_schema'",
    "down_revision: Union[str, None] = None",
    "branch_labels: Union[str, Sequence[str], None] = None",
    "depends_on: Union[str, Sequence[str], None] = None",
    "",
    "",
    "def upgrade() -> None:",
]

for table_name in sorted(Base.metadata.tables.keys()):
    table = Base.metadata.tables[table_name]
    lines.append(f"    op.create_table('{table_name}',")
    for col in table.columns:
        col_type = str(col.type)
        nullable = "nullable=True" if col.nullable else "nullable=False"
        pk = ", primary_key=True" if col.primary_key else ""
        idx = ", index=True" if col.index else ""
        unique = ", unique=True" if col.unique else ""
        default = ""
        if col.default is not None and hasattr(col.default, "arg"):
            default = f", server_default=sa.text('{col.default.arg}')"
        lines.append(
            f"        sa.Column('{col.name}', sa.{col_type}(), {nullable}{pk}{idx}{unique}{default}),"
        )
    lines.append("    )")
    lines.append("")

lines.append("")
lines.append("")
lines.append("def downgrade() -> None:")
lines.append("    pass")

output_path = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "alembic",
    "versions",
    "001_initial_schema.py",
)
with open(output_path, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))

print(f"Migration written to {output_path}")
print(f"Tables: {', '.join(sorted(Base.metadata.tables.keys()))}")
