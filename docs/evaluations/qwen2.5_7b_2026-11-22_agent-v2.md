# Avaliação do agente de conversa — qwen2.5:7b

Data: 22/11/2026 · Dados: demonstração fictícia (TechNova Solutions) · 4 pedidos × 3 execuções, sem histórico.

Executado com um script ad hoc (`sv.agent.turn` com o Ollama real); a avaliação completa com os restantes prompts
está em [qwen2.5_7b_2026-11-22_prompts-v6-media-agent-v1.md](qwen2.5_7b_2026-11-22_prompts-v6-media-agent-v1.md).

| Pedido | agent-v1 | agent-v2 | agent-v2 + complemento de média |
|---|---|---|---|
| «Quero um carrossel com 5 passos… Objetivo: mostrar experiência a diretores financeiros.» | 0/1 com proposta («posso mostrar-lhe?») | 2/3 com proposta; 1/3 com carrossel | **3/3 com carrossel** |
| «Escreve uma publicação sobre os erros mais comuns ao digitalizar o armazém.» | — | 3/3 (gráfico) | 3/3 (gráfico) |
| «Faz uma sondagem para saber que processo… automatizar primeiro.» | — | 2/3 com proposta, 0/3 com sondagem (opções no texto) | **3/3 com sondagem** |
| «Quero publicar qualquer coisa esta semana» (vago) | pergunta | 1/3 propõe, 2/3 perguntam | 1/3 propõe, 2/3 perguntam (esperado: perguntar) |

**Aprendido:** o modelo local raramente preenche objetos opcionais aninhados (carrossel, sondagem) e prometia
propostas sem as entregar. **Mudou:** prompt `agent-v2` (proposta obrigatória quando o tema é conhecido; proibido
«vou criar» sem proposta) e complemento determinístico: quando o utilizador pede explicitamente sondagem, carrossel
ou gráfico e a proposta não o traz, o serviço gera-o com os prompts dedicados (`card-v1`, `carousel-v1`, `poll-v1`).

**Persistem:** Markdown (`**negrito**`) e listas numeradas em alguns textos (assinalado como aviso na proposta) e
uma grafia pré-Acordo («correctamente»). Tempos: 1–7 s por mensagem.
