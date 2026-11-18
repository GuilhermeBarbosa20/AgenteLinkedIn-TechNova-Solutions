# LinkedIn AI Growth Agent

**MVP local de marketing de conteúdos e prospeção B2B com IA**, centrado no LinkedIn, que funciona neste
computador, sem custos, sem Internet (depois de instalado) e sem ligação ao LinkedIn.

> Protótipo de produto desenvolvido para uma candidatura a Product Builder. A empresa de demonstração
> (TechNova Solutions) e todos os dados de exemplo são **fictícios**.

---

## Problema

As PME B2B sabem que o LinkedIn é um canal importante, mas raramente têm uma equipa de marketing dedicada ou um
processo comercial organizado. O resultado: publicações irregulares e genéricas, listas de potenciais clientes em
folhas de cálculo sem critério de prioridade, mensagens comerciais escritas do zero e oportunidades esquecidas.

## Solução

Uma aplicação que liga marketing e vendas num único percurso:

**Perfil → Estratégia → Publicações → Calendário → Prospeção (Lead Scoring) → Mensagens → CRM → Dashboard**, com
um assistente que responde com base nos dados guardados.

A IA ajuda a escrever e a analisar; as regras de negócio (pontuação, estados, métricas) são determinísticas e
explicáveis; e nada é publicado ou enviado sem aprovação humana.

## Funcionalidades

| Módulo | O que faz |
|---|---|
| Perfil empresarial | Onboarding, validação, completude do perfil e critérios do cliente ideal (ICP). |
| Estratégia IA | Posicionamento, pilares, temas, campanhas, CTA e KPI; distingue **factos do perfil** de **recomendações da IA**; versões. |
| Criador de conteúdos | 10 tipos de publicação, 3 alternativas, reescrever/tom/encurtar/desenvolver/CTA, hashtags, edição, cópia; verificações automáticas (números não fornecidos, termos de PT-BR, excesso de hashtags). |
| Calendário editorial | Vista mensal, lista, próximas e histórico; estados com transições validadas; métricas do LinkedIn introduzidas manualmente. |
| Prospeção B2B | Importação CSV robusta (`;`/`,`, UTF-8/Windows-1252, pré-visualização, erros por linha, duplicados), **Lead Scoring 0–100 determinístico e explicado**, exportação segura. |
| Mensagens comerciais | 7 tipos, alternativas, personalização, **aprovação humana obrigatória**, registo de envio manual com atualização do CRM. |
| CRM | Kanban e tabela, fases, próxima ação, seguimentos em atraso, interações, histórico de alterações, motivo de perda. |
| Dashboard | Métricas com definições documentadas, gráficos, filtros por período e pontos de atenção. |
| Assistente IA | Perguntas em linguagem natural respondidas com dados internos (só leitura), com as fontes usadas. |
| Definições | Modo de IA, ligação ao Ollama, pesos do Lead Scoring, limites, exportação/eliminação de dados, qualidade da IA, privacidade. |

## Tecnologias

Python 3.11+ · Streamlit · SQLite + SQLAlchemy 2 · Pydantic 2 · Pandas · Plotly · Ollama (IA local, opcional) ·
Pytest · Ruff. Tudo gratuito e open source; versões fixas em `requirements.txt`.

## Requisitos do sistema

- Windows 10/11, macOS ou Linux, Python 3.11 ou superior.
- 4 GB de RAM para o modo de demonstração.
- Para a IA local: Ollama e 8 GB de RAM (modelo leve) ou 16 GB / GPU (modelo recomendado, ~4,7 GB em disco).

## Instalação

### Windows (PowerShell)

```powershell
cd "caminho\para\AgenteLinkedIn-TechNova Solutions"
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

Ou manualmente:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

### macOS / Linux

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
```

### IA local (opcional, gratuita)

1. Instala o Ollama a partir do site oficial (ollama.com) ou, no Windows, com
   `winget install --id Ollama.Ollama -e`.
2. Descarrega o modelo recomendado: `ollama pull qwen2.5:7b` (alternativa leve: `ollama pull llama3.2:3b`).
3. Na aplicação: **Definições → IA → IA local (Ollama) → Testar ligação**. Antes de uma apresentação, usa
   **Pré-carregar o modelo** (a primeira resposta depois de arrancar o Ollama demora ~1 minuto).
4. Para avaliar a qualidade de um modelo: `python scripts/evaluate_local_ai.py --model qwen2.5:7b`.

Verificado com Ollama 0.40.16 e `qwen2.5:7b` numa RTX 3060: publicações em 5–11 s, mensagens em 1–6 s,
estratégia em ~30 s. Resultados em [docs/evaluations/](docs/evaluations/README.md).

Sem Ollama, a aplicação funciona no **modo de demonstração**, com respostas predefinidas sempre identificadas
como tal.

## Configuração

Opcional: copia `.env.example` para `.env`. Variáveis disponíveis: `GROWTH_AGENT_DATA_DIR`,
`GROWTH_AGENT_AI_MODE`, `OLLAMA_URL` (só endereços locais), `OLLAMA_MODEL`, `OLLAMA_TIMEOUT_S`. Os valores
guardados em **Definições** prevalecem sobre o `.env`. Não há segredos nem credenciais.

## Execução

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run.ps1
```

ou `.\.venv\Scripts\streamlit.exe run app.py` (macOS/Linux: `.venv/bin/streamlit run app.py`). Abre
<http://localhost:8501>. No primeiro arranque escolhe **Explorar a demonstração** ou **Configurar a minha empresa**.

Antes de uma apresentação: `python scripts/check_environment.py`. Para repor a demonstração com a aplicação
parada: `python scripts/reset_demo.py` (ou, com a aplicação aberta, **Definições → Dados**).

## Testes

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\ruff.exe check .
```

Resultado verificado em 18/11/2026: **223 testes aprovados**, incluindo o teste com o Ollama real (que é ignorado
automaticamente se o Ollama não estiver em execução). Detalhes em [docs/TESTING.md](docs/TESTING.md).

## Estrutura

```
app.py                     ponto de entrada Streamlit
growth_agent/
  config.py, constants.py  configuração e domínio
  db/                      modelos SQLAlchemy, ligação SQLite, migrações
  schemas/                 validação Pydantic (entradas e respostas da IA)
  ai/                      fornecedores (Local/Demo), motor, proteção de prompts, prompts por tarefa
  services/                regras de negócio (um serviço por módulo)
  demo/                    dados de demonstração fictícios
  ui/                      interface: contexto, componentes e páginas
tests/                     pytest (unitários, integração e AppTest)
scripts/                   instalação, arranque, verificação, reposição e geração de CSV
data/demo/                 ficheiros CSV fictícios para a demonstração
docs/                      documentação de produto, arquitetura, testes e apresentação
```

## Limitações

- Aplicação local de **utilizador único**, sem autenticação (por isso só aceita ligações de `localhost`).
- Não se liga ao LinkedIn: não publica, não envia mensagens e não recolhe métricas; métricas do LinkedIn só
  existem se forem introduzidas manualmente.
- A qualidade do texto depende do modelo local: o `qwen2.5:7b` ainda produz alguns termos de PT-BR e formatação
  Markdown, que a aplicação assinala como avisos; todo o texto gerado exige revisão humana. O modo de demonstração
  usa modelos de texto fixos.
- Alguns textos internos do Streamlit (carregamento de ficheiros, seletor de datas, menus das tabelas) aparecem em
  inglês e não são configuráveis.
- A correspondência de localização usa uma tabela simplificada distrito → região.
- As medidas de privacidade implementadas **não tornam, por si só, o tratamento conforme ao RGPD**.

## Próximos passos

Ver [docs/ROADMAP.md](docs/ROADMAP.md): validação com utilizadores, autenticação e contas, infraestrutura de
produção e, mais tarde, um SaaS com integrações oficiais e autorizadas.

## Documentação

[Plano](docs/PLAN.md) · [Requisitos](docs/PRODUCT_REQUIREMENTS.md) · [Arquitetura](docs/ARCHITECTURE.md) ·
[Roadmap](docs/ROADMAP.md) · [Guião da demonstração](docs/DEMO_SCRIPT.md) · [Testes](docs/TESTING.md) ·
[Progresso](docs/PROGRESS.md) · [Iterações](docs/CHANGELOG.md) · [Teste de usabilidade](docs/USABILITY_TEST.md)
