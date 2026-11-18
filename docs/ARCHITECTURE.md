# Arquitetura — LinkedIn AI Growth Agent

## Visão geral

Aplicação monolítica local em camadas, com uma única dependência externa opcional (o serviço Ollama, também
local).

```
┌──────────────────────────── Interface (Streamlit) ────────────────────────────┐
│ app.py · ui/navigation · ui/components · ui/pages/* (uma página por módulo)    │
└──────────────┬──────────────────────────────────────────────┬─────────────────┘
               │ chama serviços                               │ contexto (config, BD, motor IA)
┌──────────────▼────────────── Regras de negócio ─────────────▼─────────────────┐
│ services/: profile · strategy · content · prospect · csv_import · scoring ·    │
│ message · crm · dashboard · assistant · settings · generation_log · data_mgmt │
└───────┬─────────────────────────────┬─────────────────────────────┬──────────┘
        │ SQLAlchemy (ORM)            │ AIRequest                    │ Pydantic
┌───────▼────────┐        ┌───────────▼────────────┐        ┌──────▼──────────┐
│ db/ (SQLite)   │        │ ai/engine → provider   │        │ schemas/        │
│ demo.db        │        │  LocalAIProvider ──HTTP──► Ollama (localhost)     │
│ workspace.db   │        │  DemoAIProvider (predef.)│       │ entradas e IA   │
└────────────────┘        └────────────────────────┘        └─────────────────┘
```

Regras: as páginas não contêm SQL, prompts nem regras de negócio; os serviços não importam Streamlit; a IA
nunca escreve na base de dados — só o utilizador grava, aprova ou altera registos.

## Componentes

| Pasta / ficheiro | Responsabilidade |
|---|---|
| `config.py` | Configuração da aplicação (JSON + `.env`), validação (URL do Ollama só local). |
| `constants.py` | Enumerações de domínio, etiquetas PT-PT e transições de estado. |
| `db/` | Modelos, ligação SQLite (WAL, chaves estrangeiras, tempo de espera), migrações. |
| `schemas/` | Validação de entradas (perfil, potenciais clientes, pedidos) e das respostas da IA. |
| `ai/base.py` | Contrato `AIProvider`, erros (`AIError` com códigos) e pedidos. |
| `ai/local_provider.py` | Ollama: `/api/tags`, `/api/chat`, `/api/generate`; timeouts e erros. |
| `ai/demo_provider.py`, `demo_responses.py` | Respostas predefinidas por tarefa, sempre identificadas. |
| `ai/engine.py` | Limite de tamanho, saídas estruturadas por esquema, 1 nova tentativa, registo. |
| `ai/guard.py` | Blocos de dados delimitados, remoção de marcadores, truncagem. |
| `ai/prompts/` | Prompts por tarefa, com identificador de versão. |
| `services/` | Um serviço por módulo; `container.py` compõe-nos. |
| `demo/seed.py` | Dados fictícios com datas relativas. |
| `workspace.py` | Abrir/semear espaços e repor a demonstração. |
| `ui/` | Contexto partilhado, componentes, navegação e páginas. |

## Estrutura de pastas

Ver README.md (secção «Estrutura»).

## Modelo de dados

| Entidade | Campos principais | Relações |
|---|---|---|
| CompanyProfile | nome, setor, descrição, serviços, ICP (setores, dimensões, regiões, cargos), dores, tom | 1—N MarketingStrategy |
| MarketingStrategy | versão, ativa, conteúdo (JSON validado), fornecedor, modelo, versão do prompt | N—1 perfil (cascata) |
| ContentPost | título, conteúdo, tipo, objetivo, pilar, estado, data planeada/publicada, origem | 1—N PostMetric |
| PostMetric | data, impressões, reações, comentários (manuais, ≥ 0) | N—1 publicação (cascata) |
| ImportBatch | ficheiro, codificação, separador, totais | 1—N Prospect (SET NULL) |
| Prospect | empresa, nome normalizado, domínio, setor, localização, dimensão, contacto, cargo, necessidades, origem | 1—N LeadScore, Opportunity, Message, Interaction (cascata) |
| LeadScore | total 0–100, completude, detalhe por critério, pesos usados | N—1 Prospect |
| Opportunity | fase, próxima ação, seguimento, notas, valor, motivo de perda, datas de fase/fecho | 1—N OpportunityHistory |
| OpportunityHistory | campo, valor anterior, valor novo, data | N—1 Opportunity (cascata) |
| Interaction | tipo, data, resumo, oportunidade/mensagem (opcionais) | N—1 Prospect |
| CommercialMessage | tipo, objetivo, tom, conteúdo, estado, aprovada em, enviada em, origem | N—1 Prospect |
| AIConversation / AIMessage | título; papel, conteúdo, fontes, fornecedor | 1—N (cascata) |
| AIGeneration | tarefa, fornecedor, modelo, versão do prompt, duração, sucesso, erro, tentativas, avaliação | — |
| ApplicationSettings | chave → valor JSON (pesos e limiares do Lead Scoring) | — |

Restrições na base de dados: estados válidos (`CHECK`), «Planeada» exige data, «Publicada» exige data de
publicação, «Perdido» exige motivo, mensagem aprovada/enviada exige data de aprovação, pontuações entre 0 e 100,
métricas não negativas. Datas/hora em UTC; datas de calendário em hora local (Europe/Lisbon).

**Evolução do esquema:** `PRAGMA user_version` + funções numeradas em `db/migrations.py`; uma BD criada por uma
versão mais recente é recusada com mensagem clara.

## Fluxos principais

1. **Perfil → contexto**: `ProfileService.as_context()` alimenta todos os prompts; `icp()` alimenta o scoring.
2. **Geração**: página → serviço → `prompts.*.build_*()` → `AIEngine.text/structured()` → fornecedor →
   validação → resultado com `Origin` (fornecedor, modelo, versão do prompt, id da geração) → utilizador revê →
   só então grava.
3. **Importação**: bytes → deteção de codificação/separador → mapeamento de cabeçalhos → validação por linha →
   duplicados (ficheiro + BD) → pré-visualização → confirmação → `ImportBatch` + `Prospect` + `LeadScore`.
4. **Mensagem**: gerar → rascunho → aprovar (confirmação explícita) → copiar → registar envio (transação única:
   interação + oportunidade/fase + estado da mensagem).
5. **Assistente**: pergunta → `route()` escolhe funções só de leitura → contexto delimitado (com a data de hoje e
   itens «EM ATRASO» explícitos) → resposta da IA → a aplicação guarda e mostra os **dados exatos** usados e
   `consistency_warnings()` avisa se a resposta os contradiz. Os factos operacionais nunca dependem só do modelo.
6. **Estratégia**: resposta validada por esquema; títulos genéricos («Pilar editorial 1») são substituídos de forma
   determinística por um título derivado da descrição; avisos de PT-BR, inglês e números na pré-visualização.

## Lead Scoring

| Critério | Peso | Compatível | Parcial (50%) |
|---|---|---|---|
| Setor | 30 | setor coincide (ou contém) um setor-alvo | — |
| Dimensão | 20 | escalão-alvo (micro 1–9, pequena 10–49, média 50–249, grande 250+) | escalão adjacente |
| Localização | 15 | região-alvo (distrito → região simplificado; «Portugal» cobre todo o país) | — |
| Cargo | 15 | todas as palavras de um cargo-alvo (aceita diretor/diretora) | cargo de direção/gestão |
| Necessidades | 20 | ≥ 2 radicais em comum com dores + serviços | 1 radical em comum |

Dados em falta valem 0 e são «Sem informação»; a completude é mostrada à parte. Limiares: Qualificado ≥ 60,
Prioritário ≥ 80 (configuráveis). Cada pontuação guarda os pesos usados.

Correspondência distrito → região usada: Norte (Braga, Bragança, Porto, Viana do Castelo, Vila Real), Centro
(Aveiro, Castelo Branco, Coimbra, Guarda, Leiria, Viseu), Lisboa e Vale do Tejo (Lisboa, Santarém, Setúbal),
Alentejo (Beja, Évora, Portalegre), Algarve (Faro), Açores, Madeira. É uma simplificação (não segue exatamente
as NUTS II).

## Definições das métricas do dashboard

| Indicador | Definição |
|---|---|
| Publicações criadas | Criadas no período, incluindo arquivadas |
| Publicações planeadas | Estado «Planeada» com data ≥ hoje |
| Empresas importadas | Potenciais clientes criados no período |
| Empresas qualificadas | Última pontuação ≥ limiar de qualificação |
| Mensagens preparadas | Criadas no período, excluindo descartadas (enviadas: estado «Enviada» com data de envio no período) |
| Oportunidades ativas | Fases anteriores a Ganho/Perdido (situação atual) |
| Reuniões registadas | Interações do tipo «Reunião» no período |
| Oportunidades ganhas | Passaram a «Ganho» no período (data de fecho) |
| Taxa de ganho | Ganhas ÷ (ganhas + perdidas) no período, se o denominador > 0 |
| Distribuição por fase | Número atual de oportunidades por fase |
| Evolução das atividades | Por semana: publicações criadas, mensagens enviadas, interações (sem notas) |
| Métricas do LinkedIn | Soma do registo manual mais recente de cada publicação |

## Segurança e privacidade

- Servidor ligado a `localhost`; sem estatísticas de utilização; sem recursos de CDN externos (verificado no browser).
- Endereço do Ollama restrito a `localhost`/`127.0.0.1`/`::1`.
- SQL só via ORM (parametrizado). Validação Pydantic em todas as entradas.
- CSV: limites de tamanho e linhas, deteção de binários, colunas pessoais ignoradas, exportação protegida contra
  injeção de fórmulas.
- Conteúdo do utilizador/IA apresentado como texto ou Markdown sem HTML, sem imagens remotas e sem ligações ativas.
- Logs sem conteúdo de prompts nem dados pessoais (`data/runtime/app.log`, rotativo).
- Sem autenticação fictícia: a limitação de utilizador único está documentada.

## Tratamento de erros

| Cenário | Comportamento |
|---|---|
| Ollama não instalado / parado | Indicador «IA local indisponível»; erro com instruções; nada é gravado; sem mudança silenciosa para demo |
| Modelo em falta | Mensagem com o comando `ollama pull <modelo>` |
| Modelo demora demasiado | Timeout configurável; mensagem e sugestão de aumentar o limite |
| Resposta vazia / mal formatada | Erro claro; no JSON, 1 nova tentativa automática |
| BD inexistente | Criada automaticamente (com migrações) |
| BD bloqueada | `busy_timeout`; se persistir, mensagem «base de dados ocupada» e transação anulada |
| BD de versão mais recente | Arranque recusado com mensagem |
| CSV vazio / sem cabeçalhos / colunas inválidas / binário / grande | Erro claro antes da pré-visualização |
| CSV com duplicados / codificação Windows-1252 / `;` | Detetados e tratados automaticamente |
| Dados incompletos / conteúdo vazio | Validação com mensagens por campo |
| Pesos que não somam 100 | Recusado com a soma atual |
| Mudança de página durante uma operação | A execução é interrompida; como as gravações são transacionais, não há gravações parciais |
| Eliminação | Diálogo de confirmação; cascatas documentadas |
| Porta ocupada | Detetado por `check_environment.py`; instrução para usar outra porta |
| Reinício | Dados persistem (SQLite); configuração persiste (`app_state.json`) |
| Erro inesperado numa página | Mensagem genérica; detalhe no log |

## Decisões técnicas

Ver [PLAN.md](PLAN.md#9-cinco-decisões-técnicas). Decisões adicionais:

- **Streamlit** em vez de React/FastAPI: velocidade de desenvolvimento e uma só linguagem; custo: menos controlo
  de layout e alguns textos internos em inglês.
- **Sem streaming** na geração: simplifica validação e registo; com GPU a latência é aceitável. Pode ser
  acrescentado no `LocalAIProvider` sem alterar as páginas.
- **Botões de mover** no Kanban em vez de arrastar: sem componentes de terceiros.

## Limitações

Ver README.md (secção «Limitações»).
