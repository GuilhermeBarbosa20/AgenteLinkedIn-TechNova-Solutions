"""Verificação do ambiente antes de uma apresentação.

Executar:  python scripts/check_environment.py

Verifica: versão do Python, dependências, pasta de dados, bases de dados, ficheiros de
demonstração, porta 8501 e disponibilidade do Ollama/modelo (opcional).
"""

from __future__ import annotations

import importlib
import socket
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

OK, WARN, FAIL = "[OK]   ", "[AVISO]", "[ERRO] "
REQUIRED = ["streamlit", "pandas", "plotly", "sqlalchemy", "pydantic", "requests"]


def check_python() -> bool:
    version = sys.version_info
    if version >= (3, 11):
        print(f"{OK} Python {version.major}.{version.minor}.{version.micro}")
        return True
    print(f"{FAIL} Python {version.major}.{version.minor} — é necessário 3.11 ou superior")
    return False


def check_packages() -> bool:
    ok = True
    for name in REQUIRED:
        try:
            module = importlib.import_module(name)
            print(f"{OK} {name} {getattr(module, '__version__', '')}")
        except ImportError:
            print(f"{FAIL} {name} não está instalado — executa: pip install -r requirements.txt")
            ok = False
    return ok


def check_data() -> bool:
    from growth_agent.config import data_dir, default_store
    from growth_agent.constants import Workspace
    from growth_agent.workspace import open_workspace

    directory = data_dir()
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / ".escrita"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        print(f"{OK} Pasta de dados com permissão de escrita: {directory}")
    except OSError as exc:
        print(f"{FAIL} Sem permissão de escrita em {directory}: {exc}")
        return False
    try:
        from growth_agent.accounts.service import AccountService
        from growth_agent.services.container import build_services

        accounts = AccountService(directory / "accounts.db")
        print(f"{OK} Base de dados de contas: {accounts.count()} conta(s)")
        accounts.db.dispose()
        with tempfile.TemporaryDirectory() as tmp:  # verifica a criação da demonstração sem tocar nos dados reais
            db = open_workspace(Path(tmp), Workspace.DEMO)
            services = build_services(db)
            print(f"{OK} Dados de demonstração: {services.prospects.count()} potenciais clientes, "
                  f"{services.linkedin.counts()['posts']} publicações LinkedIn fictícias, esquema v{db.schema_version}")
            db.dispose()
    except Exception as exc:  # noqa: BLE001
        print(f"{FAIL} Não foi possível abrir as bases de dados: {exc}")
        return False
    config = default_store().load()
    print(f"{OK} Modo de IA configurado: {config.ai_mode.value}")
    from growth_agent.linkedin.oauth import LinkedInSettings

    linkedin = LinkedInSettings.from_env()
    print(f"{OK if linkedin.configured else WARN} LinkedIn (Entrar/Publicar): "
          + ("configurado" if linkedin.configured else "não configurado (opcional; ver docs/LINKEDIN_SETUP.md)"))
    from growth_agent.ai.claude_provider import api_key_configured

    print(f"{OK if api_key_configured() else WARN} Claude (opcional, pago): "
          + ("chave da API presente no .env (não testada aqui; usa Definições → IA → Testar Claude)"
             if api_key_configured() else "não configurado — a aplicação funciona com o Ollama ou a demonstração"))
    for name in ("potenciais_clientes_demo.csv", "potenciais_clientes_com_erros.csv"):
        path = ROOT / "data" / "demo" / name
        print(f"{OK if path.is_file() else FAIL} Ficheiro de demonstração {name}")
    return True


def check_port(port: int = 8501) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        in_use = sock.connect_ex(("127.0.0.1", port)) == 0
    if in_use:
        print(f"{WARN} A porta {port} já está ocupada (a aplicação já está a correr?). "
              f"Para usar outra: streamlit run app.py --server.port 8502")
    else:
        print(f"{OK} Porta {port} livre")


def check_ollama() -> None:
    from growth_agent.ai.local_provider import LocalAIProvider
    from growth_agent.config import default_store

    config = default_store().load()
    status = LocalAIProvider(config.ollama_url, config.ollama_model, timeout_s=10).status()
    if status.available:
        print(f"{OK} {status.message}")
    else:
        print(f"{WARN} IA local indisponível: {status.message}")
        print("        A aplicação funciona na mesma no modo de demonstração (respostas predefinidas).")


def main() -> int:
    print("Verificação do ambiente — Growth Agent\n")
    ok = check_python() and check_packages()
    if ok:
        ok = check_data()
    check_port()
    if ok:
        check_ollama()
    print("\nResultado:", "pronto para apresentar." if ok else "há problemas a corrigir (ver [ERRO] acima).")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
