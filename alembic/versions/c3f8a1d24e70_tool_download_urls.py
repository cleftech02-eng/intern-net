"""tool download urls

Revision ID: c3f8a1d24e70
Revises: 9a7a5a8c26ba
Create Date: 2026-11-25
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "c3f8a1d24e70"
down_revision = "9a7a5a8c26ba"
branch_labels = None
depends_on = None

# Official download / product pages for every seeded tool.
URLS = {
    "VS Code": "https://code.visualstudio.com/download",
    "Chrome DevTools": "https://developer.chrome.com/docs/devtools",
    "Git and GitHub": "https://git-scm.com/downloads",
    "Figma": "https://www.figma.com/downloads/",
    "Python 3.12": "https://www.python.org/downloads/",
    "PostgreSQL": "https://www.postgresql.org/download/",
    "Docker Desktop": "https://www.docker.com/products/docker-desktop/",
    "FigJam": "https://www.figma.com/figjam/",
    "Notion": "https://www.notion.com/desktop",
    "Maze": "https://maze.co/",
    "Excel or Google Sheets": "https://www.google.com/sheets/about/",
    "Metabase": "https://www.metabase.com/start/",
    "Burp Suite Community": "https://portswigger.net/burp/communitydownload",
    "Wireshark": "https://www.wireshark.org/download.html",
}


def upgrade() -> None:
    op.add_column(
        "tools",
        sa.Column("url", sa.String(length=400), nullable=False, server_default=""),
    )
    for name, url in URLS.items():
        op.execute(
            sa.text("UPDATE tools SET url = :url WHERE name = :name").bindparams(
                url=url, name=name
            )
        )


def downgrade() -> None:
    op.drop_column("tools", "url")
