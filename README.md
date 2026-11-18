# Growth Agent

**MVP local de marca pessoal, marketing de conteúdos e prospeção B2B no LinkedIn, com IA local.** Funciona neste
computador, sem custos e, depois de instalado, sem Internet. A ligação ao LinkedIn é opcional e usa apenas
produtos oficiais de acesso livre.

> Protótipo de produto desenvolvido para uma candidatura a Product Builder. A empresa de demonstração
> (TechNova Solutions) e todos os dados de exemplo são **fictícios**.

---

## Problema

Profissionais e PME B2B sabem que o LinkedIn é importante, mas publicam sem plano, não sabem o que funciona nas
suas publicações, prospetam sem critério e perdem seguimentos. As ferramentas que prometem "automatizar o
LinkedIn" recolhem perfis e enviam mensagens automaticamente — o que viola as regras do LinkedIn e põe a conta em
risco.

## Solução

Uma aplicação com contas, em que cada utilizador:

1. **Cria conta ou entra** (email e palavra-passe, ou **Entrar com LinkedIn**).
2. No primeiro acesso, escolhe: **configurar manualmente** um perfil **pessoal** ou **de empresa**, **importar
   do LinkedIn** (ficheiros oficiais que o próprio exporta) ou **explorar a demonstração**.
3. A partir desse perfil, a IA ajuda a criar estratégia, publicações e mensagens; a aplicação analisa o desempenho
   das publicações e as hashtags, ordena a rede por relevância e organiza a prospeção e o CRM.
4. Nada é publicado nem enviado sem confirmação explícita.

## Funcionalidades

| Módulo | O que faz |
|---|---|
| Contas | Registo e login (palavras-passe com scrypt, bloqueio após tentativas falhadas), dados separados por conta, eliminação da conta. |
| Entrar com LinkedIn *(opcional)* | Login oficial OpenID Connect; associação a uma conta existente; token só na memória da sessão. |
| Perfil | Pessoal (título, competências, objetivos profissionais) ou de empresa (cliente ideal); pré-preenchimento a partir da importação. |
| Estratégia IA | Posicionamento, pilares, temas, campanhas, CTA e KPI; factos do perfil vs. recomendações da IA; versões. |
| Criador de conteúdos | 10 tipos, alternativas, reescrita, hashtags; verificações de números não fornecidos, PT-BR, inglês, ofertas não previstas, Markdown e marcadores por preencher. |
| Calendário editorial | Estados com aprovação humana; **Publicar no LinkedIn** com confirmação *(opcional)*; métricas manuais. |
| **Análise LinkedIn** | **Plano de publicações** diário/semanal nos melhores dias; **desempenho** das publicações (melhores e piores, dia da semana, comprimento) com análise da IA; **hashtags** com melhor resultado e sugestões para o perfil; **rede**: ligações ordenadas por relevância para os objetivos, com mensagem preparada e pesquisas sugeridas para abrires no LinkedIn. |
| Prospeção B2B | Importação CSV robusta, Lead Scoring 0–100 determinístico e explicado, exportação segura. |
| Mensagens | Em nome da empresa ou em nome próprio; aprovação obrigatória; registo de envio manual no CRM. |
| CRM e Dashboard | Kanban, histórico, seguimentos em atraso; métricas com definições documentadas. |
| Assistente IA | Respostas com dados internos e os dados exatos mostrados ao lado; aviso se a IA os contradisser. |

### De onde vêm os dados do LinkedIn

| Dados | Origem |
|---|---|
| Perfil, experiência, competências, publicações, ligações | Ficheiro oficial «Obter uma cópia dos seus dados» (ZIP) |
| Impressões e interações das publicações | Exportação oficial das estatísticas (Perfil → Análises → Exportar, XLSX) ou modelo CSV |
| Nome, email e foto (login) | API oficial «Sign In with LinkedIn using OpenID Connect» |
| Publicar no teu perfil | API oficial «Share on LinkedIn» (`w_member_social`) |

**Fora de âmbito, de propósito:** pesquisar ou recolher perfis de terceiros, pedidos de ligação ou mensagens
automáticas, e estatísticas por API (só disponíveis para organizações aprovadas pelo LinkedIn).

## Tecnologias

Python 3.11+ · Streamlit · SQLite + SQLAlchemy 2 · Pydantic 2 · Pandas · Plotly · openpyxl · Ollama (IA local,
opcional) · Pytest · Ruff. Tudo gratuito e open source; versões fixas em `requirements.txt`.

## Requisitos do sistema

- Windows 10/11, macOS ou Linux, Python 3.11 ou superior.
- 4 GB de RAM para o modo de demonstração; para a IA local, Ollama e 8 GB (modelo leve) ou 16 GB / GPU (`qwen2.5:7b`).
- Internet apenas para instalar, descarregar o modelo e, se o usares, para o login e a publicação no LinkedIn.

## Instalação

### Windows (PowerShell)

```powershell
cd "caminho\para\AgenteLinkedIn-TechNova Solutions"
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

### macOS / Linux

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
```

### IA local (opcional, gratuita)

1. Instala o Ollama (ollama.com) ou, no Windows, `winget install --id Ollama.Ollama -e`.
2. `ollama pull qwen2.5:7b` (alternativa leve: `llama3.2:3b`).
3. Na aplicação: **Definições → IA → IA local (Ollama) → Testar ligação** e, antes de apresentar,
   **Pré-carregar o modelo**.

### LinkedIn (opcional)

Segue [docs/LINKEDIN_SETUP.md](docs/LINKEDIN_SETUP.md): aplicação gratuita no LinkedIn Developer Portal e duas
variáveis no `.env`.

## Execução

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run.ps1
```

ou `.\.venv\Scripts\streamlit.exe run app.py`. Abre <http://localhost:8501>, cria uma conta e escolhe como
começar. Antes de uma apresentação: `python scripts/check_environment.py`.

## Testes

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\python.exe scripts\evaluate_local_ai.py --model qwen2.5:7b --label <rótulo>
```

Resultado verificado em 18/11/2026: **286 testes aprovados** (o teste com o Ollama real é ignorado
automaticamente se o Ollama não estiver em execução). Detalhes em [docs/TESTING.md](docs/TESTING.md) e avaliações
do modelo em [docs/evaluations/](docs/evaluations/README.md).

## Estrutura

```
app.py                     ponto de entrada (regresso do LinkedIn → sessão → arranque → aplicação)
growth_agent/
  accounts/                contas, palavras-passe, bloqueio, OAuth state
  linkedin/                ficheiros exportados, OAuth (OpenID Connect), publicação, fluxo de regresso
  db/                      modelos, ligação SQLite, migrações (esquema v2)
  schemas/                 validação Pydantic (entradas e respostas da IA)
  ai/                      fornecedores (Local/Demo), motor, proteção de prompts, prompts por tarefa
  services/                regras de negócio (um serviço por módulo)
  demo/                    dados de demonstração fictícios
  ui/                      interface: contexto, componentes e páginas
tests/                     pytest (unitários, integração e AppTest)
scripts/                   instalação, arranque, verificação, reposição, avaliação da IA, CSV de demonstração
data/demo/                 ficheiros CSV fictícios
docs/                      produto, arquitetura, LinkedIn, testes, avaliações e apresentação
```

## Limitações

- Aplicação local: as contas e os dados ficam neste computador. **Recarregar a página termina a sessão** (é
  preciso entrar de novo); não há recuperação de palavra-passe por email.
- A integração com o LinkedIn (login e publicação) foi implementada segundo a documentação oficial e testada com
  respostas simuladas; **não foi testada com credenciais reais**. O endereço de retorno `http://localhost` pode ter
  de passar a HTTPS (ver docs/LINKEDIN_SETUP.md).
- As estatísticas do LinkedIn entram por ficheiro; o formato do XLSX é do LinkedIn e pode mudar (há um modelo CSV
  como alternativa). A associação entre estatísticas e textos usa o URL e, em último caso, a data.
- A qualidade do texto depende do modelo local: o `qwen2.5:7b` ainda usa termos de PT-BR e, às vezes, apresenta
  hipóteses como factos; a aplicação assinala o que consegue detetar e todo o texto exige revisão humana.
- Alguns textos internos do Streamlit aparecem em inglês.
- As medidas de privacidade implementadas **não tornam, por si só, o tratamento conforme ao RGPD**.

## Documentação

[Plano](docs/PLAN.md) · [Requisitos](docs/PRODUCT_REQUIREMENTS.md) · [Arquitetura](docs/ARCHITECTURE.md) ·
[LinkedIn](docs/LINKEDIN_SETUP.md) · [Roadmap](docs/ROADMAP.md) · [Guião da demonstração](docs/DEMO_SCRIPT.md) ·
[Testes](docs/TESTING.md) · [Avaliações da IA](docs/evaluations/README.md) · [Progresso](docs/PROGRESS.md) ·
[Iterações](docs/CHANGELOG.md) · [Teste de usabilidade](docs/USABILITY_TEST.md)
