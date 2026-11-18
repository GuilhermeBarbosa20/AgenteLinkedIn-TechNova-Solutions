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
| Definições e dados | ✅ Concluído | Inclui separador Conta |
| Contas e sessão | ✅ Concluído | Locais; a sessão termina ao recarregar a página |
| Perfil pessoal | ✅ Concluído | Prompts e verificações para os dois tipos |
| Importação do LinkedIn (ficheiros oficiais) | ✅ Concluído | Testado com ficheiros sintéticos |
| Análise LinkedIn (plano, desempenho, hashtags, rede) | ✅ Concluído | |
| Entrar com LinkedIn / Publicar | ⚠️ Implementado | Testado só com HTTP simulado; requer aplicação do utilizador no LinkedIn |

## Definição de concluído (secção 31 do master prompt)

| Critério | Estado |
|---|---|
| Inicia localmente seguindo o README em Windows | ✅ Verificado neste computador (não num clone limpo noutro computador) |
| Todas as páginas abrem e a navegação funciona | ✅ AppTest + browser |
| Perfil guardado e reutilizado | ✅ |
| Modo de demonstração funciona e está identificado | ✅ |
| IA local funciona quando disponível; falhas mostradas | ✅ Verificado com Ollama 0.40.16 + `qwen2.5:7b` (teste real, avaliação de 15 tarefas e browser); falhas testadas com HTTP simulado |
| Publicações criadas, editadas, planeadas, com estados | ✅ |
| Importação CSV valida, deteta duplicados, erros por linha | ✅ |
| Lead Scoring calculado, explicado e configurável | ✅ |
| Mensagens com aprovação humana obrigatória | ✅ |
| CRM gere oportunidades, estados, interações, histórico | ✅ |
| Dashboard coerente com as definições | ✅ `test_dashboard.py` |
| Dados persistem após reinício | ✅ `test_persistence.py` |
| Funciona com a rede desligada | ⚠️ Sem pedidos fora de `localhost` (verificado); rede não desligada fisicamente |
| Cenários de erro tratados | ✅ Ver ARCHITECTURE.md |
| Todos os testes passam e estão registados | ✅ 286 aprovados (incluindo o teste com o Ollama real) |
| Guião ensaiado dentro do tempo | ❌ Por fazer (ensaio humano) |
| Demonstração não depende do LinkedIn | ✅ (a ligação é opcional; a demonstração usa dados fictícios) |
| Limitações documentadas | ✅ |

## Próximos passos

1. ~~Instalar o Ollama e o modelo `qwen2.5:7b`; testar a geração real.~~ Feito a 18/11/2026 (3 iterações de prompts).
2. Criar uma aplicação no LinkedIn Developer Portal (utilizador) e testar Entrar com LinkedIn e Publicar
   (docs/LINKEDIN_SETUP.md); confirmar se `http://localhost` é aceite.
3. Testar a importação com o ZIP e o XLSX reais do utilizador.
4. Avaliar um modelo leve (`llama3.2:3b`) com `scripts/evaluate_local_ai.py` para computadores sem GPU.
5. Ensaiar o guião de 7 minutos (com e sem IA local) e cronometrar.
6. Aplicar o teste de usabilidade a 2–3 pessoas e registar os resultados no CHANGELOG.
7. Reduzir o PT-BR residual do modelo (glossário no prompt ou modelo maior) e voltar a avaliar.

## Should/Could por fazer

- Streaming das respostas da IA local.
- Arrastar e largar no Kanban (exigiria componente de terceiros).
- Tradução dos textos internos do Streamlit (não suportado nativamente).
- Sessão persistente entre recarregamentos (cookie de sessão) e recuperação de palavra-passe.
- Publicação com imagens; guardar o token do LinkedIn cifrado para não ter de voltar a ligar.
