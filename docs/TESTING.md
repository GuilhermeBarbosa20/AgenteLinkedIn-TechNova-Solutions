# Testes

## Estratégia

- **Unitários:** regras puras (Lead Scoring, verificações de qualidade, normalização, CSV, configuração, proteção
  de prompts).
- **Integração:** serviços com uma base de dados SQLite temporária por teste (perfil, conteúdos, prospeção,
  mensagens, CRM, dashboard, assistente, demonstração, exportação/eliminação).
- **IA:** o fornecedor local é testado com respostas HTTP simuladas (sem Ollama): indisponibilidade, modelo em
  falta, timeout, resposta vazia, JSON inválido com nova tentativa, erros HTTP. O fornecedor de demonstração é
  usado nos testes de fluxo.
- **Funcionais (interface):** `streamlit.testing.v1.AppTest` — página de entrada, criação de conta, arranque
  (manual pessoal/empresa e demonstração), todas as páginas sem exceções, gerar e guardar uma publicação,
  validação do perfil, pergunta ao assistente, plano e rede na Análise LinkedIn, separador Conta.
- **LinkedIn:** ZIP e XLSX sintéticos criados nos testes (nenhum dado real); OAuth, `userinfo` e publicação com
  uma sessão HTTP simulada (`FakeSession`): sucesso, cancelamento, `state` inválido/expirado/reutilizado, token
  expirado, sem permissão, 401/403/429, texto vazio ou longo demais. **Não há testes contra a API real.**
- **Opcional com Ollama real:** `pytest -m ollama` (ignorado automaticamente se o Ollama não estiver disponível).
- **Avaliação de qualidade do modelo:** `scripts/evaluate_local_ai.py` corre um conjunto fixo de pedidos e gera um
  relatório em `docs/evaluations/` (tempo, falhas de formato e avisos de PT-BR, números, ofertas, remetentes
  inventados, experiência não sustentada, falsa familiaridade e contradições do assistente).

## Comandos

```powershell
.\.venv\Scripts\python.exe -m pytest              # todos os testes
.\.venv\Scripts\python.exe -m pytest -m ollama    # só o teste com o Ollama real
.\.venv\Scripts\ruff.exe check .                  # qualidade de código
.\.venv\Scripts\python.exe scripts\check_environment.py
```

## Cobertura implementada

| Ficheiro | Testes | Âmbito |
|---|---|---|
| test_profile.py | 13 | Criação, atualização, validação (mensagens PT-PT), completude, ICP |
| test_persistence.py | 8 | Persistência após reinício, criação da BD, migrações, PRAGMAs, cascatas, BD bloqueada, rollback |
| test_content.py | 18 | Publicações, edição, transições, datas, métricas manuais, geração em modo demo |
| test_csv_import.py | 26 | Separadores, codificações, BOM, sinónimos, vazio, limites, erros por linha, duplicados, colunas sensíveis, injeção, exportação |
| test_scoring.py | 30 | Dimensões, critérios, dados em falta, pesos, limiares, explicação, histórico de pesos |
| test_quality_checks.py | 21 | Números não fornecidos, PT-BR, falsa familiaridade, remetente inventado, ofertas, inglês, Markdown, experiência não sustentada (frases reais das avaliações), contradições do assistente |
| test_ai_local.py | 18 | Ollama simulado: indisponível, modelo, timeout, HTTP, vazio, JSON inválido e nova tentativa, registo; 1 teste com o Ollama real |
| test_ai_engine.py | 19 | Fornecedor demo, estratégia e versões, títulos genéricos, limites, esquema, regras dos prompts (empresa e pessoal), correção da origem do plano, proteção de prompts |
| test_messages.py | 14 | Geração, tipos que exigem histórico, aprovação obrigatória, envio manual atómico, experiência com o destinatário |
| test_crm.py | 14 | Oportunidades, fases, motivo de perda, histórico, interações, filtros, eliminação |
| test_dashboard.py | 5 | Todas as métricas contra as definições, evolução semanal, métricas manuais |
| test_assistant.py | 11 | Encaminhamento, fontes, só leitura, validação |
| test_demo_and_data.py | 7 | Sementes, domínios `.example`, datas relativas, separação demo/real, reposição, exportação, eliminação |
| test_config.py | 13 | Valores por defeito, URL só local, ficheiro danificado, variáveis de ambiente, `.env` |
| test_ui.py | 26 | AppTest: entrada, criar conta, arranque manual/demonstração, perfil pessoal, 12 páginas, gerar/guardar publicação (com gráfico), validação, assistente, agente (proposta guardada com média), Análise LinkedIn, Conta |
| test_accounts.py | 17 | Registo, palavras-passe, login genérico, bloqueio, `state` OAuth (uso único, validade), Entrar com LinkedIn (criar, reencontrar, associar, sem associação por email), eliminação |
| test_media_agent.py | 38 | Claude simulado (pedido, esquema, recusa, erros), gráficos e PDF, serviço de média, publicação com imagem/vídeo/documento/sondagem (HTTP simulado), serviço de publicação, agente |
| test_linkedin.py | 38 | ZIP oficial (perfil, ligações, publicações, limites), estatísticas XLSX/CSV, associação por URL/data, desempenho, hashtags, dias, rede, plano, OAuth e publicação simulados |
| **Total** | **336** | |

## Resultados realmente verificados

| Data | Comando | Resultado |
|---|---|---|
| 18/11/2026 | `pytest` (Python 3.13.12, Windows 11), antes de instalar o Ollama | **212 aprovados, 1 ignorado** (Ollama indisponível), 14,4 s |
| 18/11/2026 | `ruff check .` | Sem problemas |
| 18/11/2026 | `scripts/check_environment.py` | Pronto para apresentar (Ollama indisponível → aviso) |
| 18/11/2026 | Verificação manual no browser (1366×850) | Onboarding, dashboard, estratégia, criador (gerar), prospeção (importar CSV com erros), CRM (mover fase), mensagens; nenhum pedido de rede fora de `localhost` |
| 18/11/2026 | `pytest -m ollama` (Ollama 0.40.16, `qwen2.5:7b`, RTX 3060) | **1 aprovado** (75 s, incluindo o carregamento inicial do modelo) |
| 18/11/2026 | `pytest` com o Ollama em execução | **223 aprovados**, 14,6 s |
| 18/11/2026 | `scripts/evaluate_local_ai.py` (prompts v1, v2, v3) | 13/13, 13/13 e 15/15 tarefas concluídas; JSON válido à primeira em todas; ver [evaluations/](evaluations/README.md) |
| 18/11/2026 | Browser com IA local | Indicador «IA local — qwen2.5:7b»; publicação gerada em 6,4 s sem avisos; assistente com os 2 seguimentos em atraso corretos e dados exatos visíveis |
| 18/11/2026 | `scripts/evaluate_local_ai.py` (prompts v6, perfil pessoal incluído nos testes) | 15/15; assistente 3/3 correto; ver [evaluations/](evaluations/README.md) |
| 18/11/2026 | Browser (contas e LinkedIn sem credenciais) | Criar conta, arranque com perfil pessoal, Definições → Conta, mudança de espaço sem perder a sessão, Análise LinkedIn (plano, desempenho, rede) com os dados fictícios |
| 18/11/2026 | `pytest` com o Ollama em execução | **286 aprovados** |
| 19/11/2026 | `pytest` com o Ollama em execução (verificação de experiência) | **293 aprovados** |
| 19/11/2026 | `scripts/evaluate_local_ai.py` (prompts v6 + verificação de experiência) | 15/15; 1 falso positivo encontrado e corrigido |
| 19/11/2026 | «Entrar com LinkedIn» com a aplicação LinkedIn real do utilizador (`http://localhost:8501/`) | Sucesso: conta criada e associada ao LinkedIn, `state` consumido uma vez, sem erros no log, nenhum token em disco |
| 19/11/2026 | `pytest` | **294 aprovados** |
| 22/11/2026 | `scripts/evaluate_local_ai.py` (com média e agente-v1) | 20/20; agente-v1 sem proposta num pedido completo |
| 22/11/2026 | Agente v2 + complemento de média, 4 pedidos × 3 (qwen2.5:7b) | 9/9 pedidos explícitos com a média certa |
| 22/11/2026 | `pytest` | **336 aprovados** |

## Tempos medidos com a IA local (qwen2.5:7b, RTX 3060)

| Tarefa | Tempo típico |
|---|---|
| Primeira resposta depois de arrancar o Ollama (carregamento do modelo) | ~60–75 s → usar «Pré-carregar o modelo» antes de apresentar |
| Estratégia completa (JSON) | ~30 s |
| Publicação / 3 alternativas | 5–11 s |
| Mensagem / transformação / hashtags | 1–6 s |
| Assistente | 4–8 s |

## O que não foi verificado

- **Claude real:** o modo Claude só foi testado com um cliente simulado (não há chave da API neste computador).
- **Publicação com média no LinkedIn real** (imagem, vídeo, documento, sondagem) — só com respostas simuladas.
- **Novos ecrãs no browser:** o agente e o seletor de média foram verificados com AppTest e os gráficos como imagens
  geradas; não houve verificação visual no browser nesta iteração.
- **Publicação no LinkedIn real:** o login foi verificado com uma aplicação real (ver acima), mas a publicação
  (`ugcPosts`) só foi testada com respostas simuladas.
- **Ficheiros reais do LinkedIn:** o leitor segue o formato documentado e foi testado com ficheiros sintéticos; um
  ZIP ou XLSX real pode ter colunas diferentes (os erros são mostrados sem gravar nada).
- **Outros modelos** (por exemplo, `llama3.2:3b` para computadores sem GPU): o script de avaliação está pronto,
  mas só foi executado com `qwen2.5:7b`.
- **Instalação num clone limpo** a partir de outro computador: a instalação foi feita neste computador seguindo os
  mesmos passos do README.
- **Teste com a rede física desligada**: verificou-se que não há pedidos fora de `localhost`, mas não se desligou
  a rede.
- **macOS/Linux**: comandos documentados, não executados.
- **Ensaio cronometrado do guião** de 7 minutos.

## Problemas conhecidos

- Textos internos do Streamlit em inglês (carregamento de ficheiros, seletor de datas, menus das tabelas).
- Ao abrir diretamente um endereço de página (ex.: `/prospecao`), o browser regista dois pedidos 404 internos do
  Streamlit (`/_stcore/health`), sem impacto.
- A heurística de palavras-chave das necessidades é simples (radicais de 5 letras): pode haver falsos positivos.
- O `qwen2.5:7b` ainda produz termos de PT-BR (sobretudo na estratégia) e Markdown nas publicações; a aplicação
  assinala-os como avisos, mas há construções de PT-BR que as verificações não apanham (ex.: «Nossas soluções»,
  «seu feedback»).
- Com o Ollama em execução, o teste marcado `ollama` corre na bateria normal (acrescenta alguns segundos).
- A verificação de experiência não sustentada é heurística (padrões de verbos no pretérito e nomes com
  maiúscula): não apanha todas as formulações, e um cliente real que não esteja no perfil é assinalado (basta
  acrescentá-lo ao perfil). Necessidades importadas apresentadas como certezas ainda não são assinaladas.
- Recarregar a página termina a sessão; o token do LinkedIn perde-se com ela.
