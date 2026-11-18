# Progresso

Última atualização: 18/11/2026.

## Estado por módulo

| Módulo | Estado | Notas |
|---|---|---|
| Fundação (config, BD, migrações, IA, demo) | ✅ Concluído | |
| Perfil e onboarding | ✅ Concluído | |
| Estratégia IA | ✅ Concluído | Versões e estratégia ativa |
| Criador de conteúdos | ✅ Concluído | Sem streaming (decisão documentada) |
| Calendário editorial | ✅ Concluído | Vista mensal nativa, sem arrastar e largar |
| Prospeção e Lead Scoring | ✅ Concluído | |
| Mensagens comerciais | ✅ Concluído | |
| CRM | ✅ Concluído | Kanban com botões de mover |
| Dashboard | ✅ Concluído | |
| Assistente IA | ✅ Concluído | Encaminhador determinístico |
| Definições e dados | ✅ Concluído | |

## Definição de concluído (secção 31 do master prompt)

| Critério | Estado |
|---|---|
| Inicia localmente seguindo o README em Windows | ✅ Verificado neste computador (não num clone limpo noutro computador) |
| Todas as páginas abrem e a navegação funciona | ✅ AppTest + browser |
| Perfil guardado e reutilizado | ✅ |
| Modo de demonstração funciona e está identificado | ✅ |
| IA local funciona quando disponível; falhas mostradas | ⚠️ Implementado e testado com HTTP simulado; **não verificado com o Ollama real** (não instalado) |
| Publicações criadas, editadas, planeadas, com estados | ✅ |
| Importação CSV valida, deteta duplicados, erros por linha | ✅ |
| Lead Scoring calculado, explicado e configurável | ✅ |
| Mensagens com aprovação humana obrigatória | ✅ |
| CRM gere oportunidades, estados, interações, histórico | ✅ |
| Dashboard coerente com as definições | ✅ `test_dashboard.py` |
| Dados persistem após reinício | ✅ `test_persistence.py` |
| Funciona com a rede desligada | ⚠️ Sem pedidos fora de `localhost` (verificado); rede não desligada fisicamente |
| Cenários de erro tratados | ✅ Ver ARCHITECTURE.md |
| Todos os testes passam e estão registados | ✅ 212 aprovados, 1 ignorado |
| Guião ensaiado dentro do tempo | ❌ Por fazer (ensaio humano) |
| Demonstração não depende do LinkedIn | ✅ |
| Limitações documentadas | ✅ |

## Próximos passos

1. Instalar o Ollama e o modelo `qwen2.5:7b`; executar `pytest -m ollama` e testar a geração real.
2. Comparar a qualidade em PT-PT de `qwen2.5:7b` e `llama3.2:3b` com 5 pedidos fixos.
3. Ensaiar o guião de 7 minutos (com e sem IA local) e cronometrar.
4. Aplicar o teste de usabilidade a 2–3 pessoas e registar os resultados no CHANGELOG.

## Should/Could por fazer

- Streaming das respostas da IA local.
- Arrastar e largar no Kanban (exigiria componente de terceiros).
- Tradução dos textos internos do Streamlit (não suportado nativamente).
