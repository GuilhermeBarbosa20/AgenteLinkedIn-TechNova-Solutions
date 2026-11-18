"""Espaços de dados: a demonstração e os dados reais ficam em ficheiros SQLite separados.

Repor a demonstração recria apenas ``demo.db``; os dados reais (``workspace.db``) nunca são tocados.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from growth_agent.constants import Workspace
from growth_agent.db import Database
from growth_agent.db.migrations import recreate


def database_path(data_dir: Path, workspace: Workspace) -> Path:
    return data_dir / f"{workspace.value}.db"


def open_workspace(data_dir: Path, workspace: Workspace, *, today: date | None = None) -> Database:
    """Abre (e cria, se necessário) a base de dados do espaço. A demonstração é semeada na primeira abertura."""
    db = Database(database_path(data_dir, workspace))
    if workspace == Workspace.DEMO:
        from growth_agent.demo.seed import is_seeded, seed_demo_data

        if not is_seeded(db):
            seed_demo_data(db, today=today)
    return db


def reset_demo(db: Database, *, today: date | None = None) -> None:
    """Apaga e volta a criar os dados de demonstração na base de dados indicada (deve ser a demo.db)."""
    if db.path.name != f"{Workspace.DEMO.value}.db":
        raise ValueError("A reposição só pode ser feita na base de dados de demonstração.")
    from growth_agent.demo.seed import seed_demo_data

    recreate(db.engine)
    seed_demo_data(db, today=today)
