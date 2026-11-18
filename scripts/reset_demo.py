"""Repõe os dados de demonstração de todas as contas (apenas os ficheiros demo.db; os dados reais nunca são tocados).

Executar com a aplicação parada:  python scripts/reset_demo.py
Cada conta também pode repor a sua demonstração em Definições → Dados.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from growth_agent.config import data_dir, load_dotenv  # noqa: E402
from growth_agent.constants import Workspace  # noqa: E402
from growth_agent.workspace import open_workspace, reset_demo  # noqa: E402


def main() -> None:
    load_dotenv()
    users = data_dir() / "users"
    demos = sorted(users.glob("*/demo.db")) if users.exists() else []
    if not demos:
        print("Não há demonstrações para repor (nenhuma conta abriu ainda o espaço de demonstração).")
        return
    for path in demos:
        db = open_workspace(path.parent, Workspace.DEMO)
        reset_demo(db)
        db.dispose()
        print(f"Demonstração reposta: {path}")


if __name__ == "__main__":
    main()
