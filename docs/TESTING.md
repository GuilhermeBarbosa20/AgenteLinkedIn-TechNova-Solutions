# Testes

## Estratégia

- **Unitários:** regras puras (Lead Scoring, verificações de qualidade, normalização, CSV, configuração, proteção
  de prompts).
- **Integração:** serviços com uma base de dados SQLite temporária por teste (perfil, conteúdos, prospeção,
  mensagens, CRM, dashboard, assistente, demonstração, exportação/eliminação).
- **IA:** o fornecedor local é testado com respostas HTTP simuladas (sem Ollama): indisponibilidade, modelo em
  falta, timeout, resposta vazia, JSON inválido com nova tentativa, erros HTTP. O fornecedor de demonstração é
  usado nos testes de fluxo.
- **Funcionais (interface):** `streamlit.testing.v1.AppTest` — arranque, escolha do espaço, todas as páginas sem
  exceções, gerar e guardar uma publicação, validação do perfil, pergunta ao assistente.
- **Opcional com Ollama real:** `pytest -m ollama` (ignorado automaticamente se o Ollama não estiver disponível).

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
| test_quality_checks.py | 8 | Números não fornecidos, PT-BR, falsa familiaridade, limites |
| test_ai_local.py | 18 | Ollama simulado: indisponível, modelo, timeout, HTTP, vazio, JSON inválido e nova tentativa, registo |
| test_ai_engine.py | 14 | Fornecedor demo, estratégia e versões, limites, esquema, proteção de prompts |
| test_messages.py | 13 | Geração, tipos que exigem histórico, aprovação obrigatória, envio manual atómico |
| test_crm.py | 14 | Oportunidades, fases, motivo de perda, histórico, interações, filtros, eliminação |
| test_dashboard.py | 5 | Todas as métricas contra as definições, evolução semanal, métricas manuais |
| test_assistant.py | 11 | Encaminhamento, fontes, só leitura, validação |
| test_demo_and_data.py | 7 | Sementes, domínios `.example`, datas relativas, separação demo/real, reposição, exportação, eliminação |
| test_config.py | 13 | Valores por defeito, URL só local, ficheiro danificado, variáveis de ambiente, `.env` |
| test_ui.py | 15 | AppTest: onboarding, espaço real sem perfil, 10 páginas, gerar/guardar publicação, validação, assistente |

## Resultados realmente verificados

| Data | Comando | Resultado |
|---|---|---|
| 18/11/2026 | `pytest` (Python 3.13.12, Windows 11) | **212 aprovados, 1 ignorado** (Ollama real indisponível), 14,4 s |
| 18/11/2026 | `ruff check .` | Sem problemas |
| 18/11/2026 | `scripts/check_environment.py` | Pronto para apresentar (Ollama indisponível → aviso) |
| 18/11/2026 | Verificação manual no browser (1366×850) | Onboarding, dashboard, estratégia, criador (gerar), prospeção (importar CSV com erros), CRM (mover fase), mensagens; nenhum pedido de rede fora de `localhost` |

## O que não foi verificado

- **Geração com o Ollama real**: o Ollama não está instalado neste computador. O código do `LocalAIProvider` foi
  escrito segundo a API documentada e testado com respostas simuladas; o teste real está preparado
  (`pytest -m ollama`) mas não foi executado.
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
