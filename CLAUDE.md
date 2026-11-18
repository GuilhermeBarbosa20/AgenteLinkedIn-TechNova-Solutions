# CLAUDE.md — LinkedIn AI Growth Agent

Contexto para sessões de desenvolvimento com agentes. A especificação completa está em `MASTER_PROMPT.md`; o
estado atual em `docs/PROGRESS.md`.

## Restrições inegociáveis

- Orçamento 0 €: sem APIs pagas, contas, cartões ou alojamento pago. Só software gratuito com licença verificada.
- Funciona localmente e sem Internet; servidor só em `localhost`; sem CDN externos; sem telemetria.
- Nada de LinkedIn: sem ligação, scraping, automatização de pedidos ou envio de mensagens/publicações.
- Honestidade: nunca apresentar dados fictícios como reais nem funcionalidades simuladas como implementadas;
  nunca mudar em silêncio para o modo de demonstração quando a IA local falha.
- Sem credenciais no código. URL do Ollama restrito a endereços locais.
- Interface, documentação e mensagens em **português de Portugal**.

## Convenções

- Código e identificadores em inglês; textos da interface em PT-PT (etiquetas de domínio em `constants.py`).
- Camadas: `ui/pages` só chamam `services`; serviços não importam Streamlit; SQL só via SQLAlchemy.
- A IA nunca escreve na base de dados; o Lead Scoring é determinístico (`services/scoring.py`).
- Novos prompts em `ai/prompts/` com identificador de versão e dados em `data_block()`.
- Novas tarefas de IA precisam de resposta em `ai/demo_responses.py`.
- Erros de domínio: `services/errors.py` (mensagens prontas a mostrar). Na interface, usar `ui.run_action`.
- Alterar o esquema: nova função em `db/migrations.py` e incrementar `SCHEMA_VERSION`.

## Comandos

```powershell
.\.venv\Scripts\streamlit.exe run app.py          # aplicação em http://localhost:8501
.\.venv\Scripts\python.exe -m pytest              # testes (não precisam do Ollama)
.\.venv\Scripts\ruff.exe check .                  # lint
.\.venv\Scripts\python.exe scripts\check_environment.py
.\.venv\Scripts\python.exe scripts\reset_demo.py  # com a aplicação parada
.\.venv\Scripts\python.exe scripts\build_demo_csv.py
.\.venv\Scripts\python.exe scripts\evaluate_local_ai.py --model qwen2.5:7b --label <rótulo>  # qualidade da IA
```

Ao alterar um prompt: incrementar a versão (`content-v3` → `content-v4`), correr a avaliação e comparar com o
relatório anterior em `docs/evaluations/`.

Dados de execução em `data/runtime/` (ignorado pelo Git). `GROWTH_AGENT_DEBUG=1` faz as páginas relançarem
exceções (usado nos testes).
