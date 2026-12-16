# CLAUDE.md — Growth Agent

Contexto para sessões de desenvolvimento com agentes. A especificação completa está em `MASTER_PROMPT.md`; o
estado atual em `docs/PROGRESS.md`.

## Restrições inegociáveis

- Orçamento 0 €: sem APIs pagas, contas, cartões ou alojamento pago. Só software gratuito com licença verificada.
  **Exceção decidida pelo utilizador (22/11/2026):** o modo opcional «Claude» (API da Anthropic, paga, com a chave
  do próprio utilizador no `.env`). Tem de continuar opcional: a aplicação funciona sem ele (Ollama ou demonstração)
  e a interface avisa sempre do custo e de que os dados do pedido são enviados à Anthropic.
- Funciona localmente e sem Internet (exceto o modo Claude e a ligação ao LinkedIn, ambos opcionais); servidor só
  em `localhost`; sem CDN externos; sem telemetria.
- LinkedIn só por vias oficiais e verificadas na documentação: ficheiros que o utilizador exporta, «Sign In with
  LinkedIn using OpenID Connect» e «Share on LinkedIn» (publicar só com clique e confirmação explícitos). Nunca
  scraping, pesquisa ou recolha de perfis de terceiros, pedidos de ligação ou mensagens automáticas. Não inventar
  capacidades das APIs (as estatísticas por API não estão disponíveis para esta aplicação).
- O token do LinkedIn vive só na memória da sessão (`st.session_state`); nunca em disco nem nos logs.
- Honestidade: nunca apresentar dados fictícios como reais nem funcionalidades simuladas como implementadas;
  nunca mudar em silêncio para o modo de demonstração quando a IA local falha.
- Sem credenciais no código. URL do Ollama restrito a endereços locais.
- Interface, documentação e mensagens em **português de Portugal**.

## Convenções

- Código e identificadores em inglês; textos da interface em PT-PT (etiquetas de domínio em `constants.py`).
- Camadas: `ui/pages` só chamam `services`; serviços não importam Streamlit; SQL só via SQLAlchemy.
- A IA nunca escreve na base de dados; o Lead Scoring é determinístico (`services/scoring.py`).
- Novos prompts em `ai/prompts/` com identificador de versão e dados em `data_block()`.
- Novas tarefas de IA precisam de resposta em `ai/demo_responses.py` e têm de funcionar com os três fornecedores
  (Ollama, Claude e demonstração). Esquemas de saída: o Claude não aceita `minLength`/`maxLength`/limites numéricos
  (`claude_schema()` remove-os; a validação Pydantic faz-se depois).
- Média: a IA só escreve o texto; os gráficos/PDF são desenhados em `media/cards.py`. Publicar é sempre ação do
  utilizador com confirmação (`services/publishing_service.py`, `ui/publish.py`).
- Erros de domínio: `services/errors.py` (mensagens prontas a mostrar). Na interface, usar `ui.run_action`.
- Alterar o esquema: nova função em `db/migrations.py` e incrementar `SCHEMA_VERSION`.
- Contas em `data/runtime/accounts.db` (`accounts/`); dados de cada conta em `data/runtime/users/<id>/`
  (`demo.db`, `workspace.db`). A interface obtém tudo por `ui.context.get_context()`.
- Limpar estado de páginas com `ui.reset_page_state()` (nunca `st.session_state.clear()`: termina a sessão).
- Perfis `company` e `person`: prompts e verificações têm de funcionar com os dois (`voice_rule`,
  `message_rules(profile_type)`).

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
exceções (usado nos testes). Credenciais do LinkedIn só no `.env` do utilizador (ver `docs/LINKEDIN_SETUP.md`);
os testes do LinkedIn usam respostas HTTP simuladas.
