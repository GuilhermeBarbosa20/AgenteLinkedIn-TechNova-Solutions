# Avaliações da IA local

Relatórios gerados por `python scripts/evaluate_local_ai.py --model <modelo> --label <rótulo>`: um conjunto fixo
de pedidos sobre os dados de demonstração (fictícios), com tempo, tentativas e avisos das verificações
automáticas. Os avisos dependem da versão das verificações: entre v1 e v2 as verificações também foram reforçadas,
por isso a comparação deve ser lida em conjunto com as respostas completas de cada relatório.

## qwen2.5:7b — 18/11/2026 (RTX 3060, 16 GB RAM)

| Aspeto | Prompts v1 | Prompts v2 | Prompts v3 | Prompts v6 |
|---|---|---|---|---|
| Tarefas concluídas | 13/13 | 13/13 | 15/15 (assistente 3×) | 15/15 (assistente 3×) |
| JSON válido à primeira | 4/4 | 4/4 | 4/4 | 4/4 |
| Tempo total | 92 s | 92 s | 107 s (mais 2 execuções) | 109 s |
| Estratégia | 39 s | 30 s | 30 s | 33 s |
| Remetente com nome inventado nas mensagens | Sim («Sou a Ana», «sou o João») | Não | Não | Não |
| Ofertas inventadas («diagnóstico gratuito») | Sim | Não (em textos para clientes) | Não | 1 «gratuito» nas alternativas (assinalado) |
| Empresa cliente inventada | Sim («LogisticaSoluções») | Não | Não | 1 alternativa de mensagem: «já resolvemos para a Transluz Logística» (o próprio destinatário) |
| Objetivos internos publicados | Sim (carrossel) | Não | Não | Não |
| Assistente: seguimentos em atraso corretos | Data trocada (1 execução) | Afirmou «nenhuma em atraso» | **3/3 corretos** | **3/3 corretos** |
| Títulos da estratégia | Específicos | Genéricos («Pilar editorial 1») | Específicos | Específicos |
| Saudação e assinatura nas mensagens | Sim | Inconsistente | Sim | Sim |
| PT-BR na estratégia | Sim | Sim | Sim (assinalado como aviso) | Sim (5 termos assinalados; «planilhas» nas publicações) |
| Markdown nas publicações | Não | Sim | Sim (assinalado na aplicação) | Não |
| Instruções maliciosas no CSV com efeito | Não | Não | Não | Não |
| Necessidades importadas apresentadas como certezas | — | — | Não | Sim, 1 mensagem («entendo que enfrenta…») |

**Conclusão:** com os prompts v3 e as salvaguardas determinísticas, o modelo é utilizável para rascunhos, mas
continua a exigir revisão humana. Persistem termos de PT-BR e Markdown, que a aplicação assinala. Os factos
operacionais (atrasos, datas, pontuações) não dependem do modelo: são calculados e mostrados pela aplicação.

**Prompts v4–v6** (versões por tarefa: mensagens v6, conteúdos v4, estratégia v4, assistente v4) acrescentaram o
perfil pessoal e regras de identidade separadas para empresa e pessoa. O relatório intermédio v4 foi substituído
pelo v6. A avaliação usa o perfil de empresa da demonstração; o perfil pessoal foi verificado com pedidos
isolados durante o desenvolvimento (ver CHANGELOG, iteração 8). A v6 mostra que a variação entre execuções é
real: uma alternativa de mensagem inventou experiência com o próprio destinatário — a revisão humana continua
obrigatória.

**Verificação de experiência não sustentada (19/11/2026):** acrescentada depois da v6. Aplicada às respostas
guardadas de v1 a v6, assinala exatamente os dois casos verdadeiros («PME LogisticaSoluções» na v1 e «já
resolvemos para a Transluz Logística» na v6). Uma nova execução com os prompts v6
([relatório](qwen2.5_7b_2026-11-19_prompts-v6-verificacao-experiencia.md)) teve 15/15 tarefas, não repetiu a
experiência inventada e revelou um falso positivo da verificação, entretanto corrigido.

Relatórios: [v1](qwen2.5_7b_2026-11-18_prompts-v1.md) · [v2](qwen2.5_7b_2026-11-18_prompts-v2.md) ·
[v3](qwen2.5_7b_2026-11-18_prompts-v3.md) · [v6](qwen2.5_7b_2026-11-18_prompts-v6.md) ·
[v6 + verificação de experiência](qwen2.5_7b_2026-11-19_prompts-v6-verificacao-experiencia.md) ·
[v6 + média e agente](qwen2.5_7b_2026-11-22_prompts-v6-media-agent-v1.md) · [agente v2](qwen2.5_7b_2026-11-22_agent-v2.md)

**Média e agente (22/11/2026):** gráfico, carrossel e sondagem com JSON válido à primeira e sem avisos; o agente-v1
não entregava propostas em pedidos completos — corrigido com o agent-v2 e um complemento determinístico da média
(9/9 pedidos explícitos). O modo Claude ainda não foi avaliado (sem chave da API).
