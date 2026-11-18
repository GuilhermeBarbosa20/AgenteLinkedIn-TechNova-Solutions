# Plano (Etapa A) — LinkedIn AI Growth Agent

Registo da descoberta e do planeamento que orientaram a implementação. Data: 18/11/2026.

## 1. Problema

PME B2B usam o LinkedIn de forma irregular: sem estratégia de conteúdos, sem critério para priorizar potenciais
clientes, com mensagens comerciais escritas do zero e oportunidades geridas em folhas de cálculo. As ferramentas
existentes são caras, fragmentadas (marketing separado de vendas) ou dependem de automatizações que violam os
termos do LinkedIn.

## 2. Utilizadores-alvo

- **Responsável comercial / fundador de PME** (decide e vende; pouco tempo).
- **Marketeer generalista** (cria conteúdos sem equipa dedicada).
- **Comercial júnior / SDR** (precisa de saber a quem ligar primeiro e o que dizer).

## 3. Necessidades principais

1. Saber o que publicar e quando, de forma coerente com o posicionamento.
2. Escrever publicações e mensagens mais depressa, sem perder a voz da empresa.
3. Priorizar potenciais clientes com critérios claros e explicáveis.
4. Não perder seguimentos comerciais.
5. Ver resultados sem métricas inventadas.

## 4. Proposta de valor

Um único percurso, do perfil da empresa à oportunidade ganha, em que a IA acelera a escrita e a análise, as
regras de negócio são transparentes e nada sai da empresa sem aprovação humana — a custo zero e sem enviar dados
para fora do computador.

## 5. Prioridades (MoSCoW)

| Prioridade | Funcionalidades |
|---|---|
| **Must** (percurso da demonstração) | Perfil; estratégia; gerar/editar/guardar publicação; calendário com estados; importação CSV com validação; Lead Scoring explicado; mensagem com aprovação; CRM com fases; dashboard; modo de demonstração; testes. |
| **Should** | Alternativas e transformações de texto; hashtags; verificações de qualidade; Kanban; métricas manuais; assistente; exportação/eliminação de dados; qualidade da IA (👍/👎). |
| **Could** | Logótipo e polimento visual; histórico de importações; scripts de instalação/arranque; streaming de respostas. |
| **Won't (MVP)** | Publicação/envio automático, API do LinkedIn, scraping, contas e autenticação, cloud, faturação. |

Resultado: todos os Must e Should foram implementados. Dos Could ficou por fazer o streaming (ver riscos).

## 6. Riscos e mitigação

| Risco | Mitigação |
|---|---|
| Modelo local lento ou indisponível na apresentação | Modo de demonstração identificado; pré-carregamento do modelo; plano B no guião. |
| Modelos pequenos escrevem em PT-BR ou inventam números | Regras no prompt + verificações determinísticas que mostram avisos. |
| JSON inválido do modelo | Saídas estruturadas por esquema, validação Pydantic, 1 nova tentativa, erro claro. |
| Instruções maliciosas em CSV | Blocos de dados delimitados, marcadores removidos, truncagem, IA sem permissões de escrita. |
| CSV do Excel português (`;`, Windows-1252) | Deteção automática de separador e codificação. |
| Aplicação sem autenticação exposta na rede | Servidor ligado apenas a `localhost`. |
| Âmbito demasiado grande | MoSCoW e ordem de implementação pelo percurso da demonstração. |
| Dados de demonstração datados no dia da apresentação | Datas relativas ao dia da reposição. |

## 7. Orçamento zero — licenças

Streamlit (Apache 2.0), Pandas (BSD-3), Plotly (MIT), SQLAlchemy (MIT), Pydantic (MIT), Requests (Apache 2.0),
tzdata (Apache 2.0), Pytest (MIT), Ruff (MIT), Ollama (MIT). Modelos: `qwen2.5:7b` (Apache 2.0, recomendado) e
`llama3.2:3b` (Llama 3.2 Community License). Nenhum serviço pago, conta ou cartão.

## 8. Hardware verificado

Python 3.13.12 (3.12 também disponível), 16 GB de RAM, AMD Ryzen 7 5700X, NVIDIA GeForce RTX 3060. O Ollama
**não está instalado**: recomendação `qwen2.5:7b` (cabe na GPU e na RAM disponíveis).

## 9. Cinco decisões técnicas

| # | Decisão | Opções | Escolha e razão |
|---|---|---|---|
| 1 | Acesso a dados | SQL direto vs. ORM | **SQLAlchemy 2** — 15 entidades com relações e cascatas; consultas parametrizadas por construção. Custo: mais uma abstração. |
| 2 | Separação demo/real | Coluna `is_demo` vs. ficheiros separados | **Dois ficheiros SQLite** — repor a demo nunca toca nos dados reais e não há risco de misturar dados nas métricas. |
| 3 | Evolução do esquema | Alembic vs. versão + scripts | **`PRAGMA user_version` + funções numeradas** — suficiente para uma BD local; Alembic é desproporcionado. |
| 4 | Arquitetura do assistente | Tool calling do modelo vs. encaminhador determinístico | **Encaminhador por palavras-chave + funções só de leitura** — previsível, testável e fiável com modelos pequenos. |
| 5 | Kanban e calendário | Componentes de terceiros vs. nativos | **Componentes nativos do Streamlit** — sem dependências extra, funcionam offline; sem arrastar e largar (botões de mover). |

Outras: leitura de CSV com o módulo `csv` (controlo de codificação e números de linha); configuração da aplicação
em JSON fora das BD (sobrevive à reposição da demo); Lead Scoring determinístico com a IA apenas a explicar.

## 10. Critérios de aceitação (resumo)

Os critérios por módulo, no formato Dado/Quando/Então, estão em [PRODUCT_REQUIREMENTS.md](PRODUCT_REQUIREMENTS.md).
A verificação de cada um está em [PROGRESS.md](PROGRESS.md).

## 11. Plano de implementação (executado)

| Ordem | Módulo | Esforço |
|---|---|---|
| 0 | Fundação: configuração, BD, modelos, migrações, camada de IA, dados de demo | L |
| 1 | Perfil e onboarding | S |
| 2 | Estratégia | M |
| 3 | Criador de conteúdos | M |
| 4 | Calendário editorial | M |
| 5 | Prospeção e Lead Scoring | L |
| 6 | Mensagens comerciais | M |
| 7 | CRM | M |
| 8 | Dashboard | M |
| 9 | Assistente | M |
| 10 | Definições, gestão de dados, qualidade da IA | M |
