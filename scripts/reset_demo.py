"""Repõe os dados de demonstração (apenas demo.db; os dados reais nunca são tocados).

Executar com a aplicação parada:  python scripts/reset_demo.py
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
    db = open_workspace(data_dir(), Workspace.DEMO)
    reset_demo(db)
    db.dispose()
    print(f"Dados de demonstração repostos em {db.path}")


if __name__ == "__main__":
    main()
