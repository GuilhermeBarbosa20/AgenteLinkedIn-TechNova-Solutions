# Requisitos do produto — LinkedIn AI Growth Agent

## Visão

Dar a qualquer PME B2B um "copiloto" de crescimento no LinkedIn que liga marketing e vendas num único percurso,
com IA que acelera o trabalho sem substituir o julgamento humano, regras transparentes e respeito pelos dados.

## Utilizadores-alvo

| Persona | Objetivo | Dor principal |
|---|---|---|
| Fundador / diretor comercial de PME | Mais reuniões qualificadas com pouco tempo | Não sabe a quem dar prioridade nem tem tempo para escrever |
| Marketeer generalista | Presença consistente no LinkedIn | Falta de estratégia e de tempo para produzir |
| Comercial júnior / SDR | Saber o que fazer a seguir | Listas desorganizadas e seguimentos esquecidos |

## Problemas que o produto resolve

1. Conteúdos irregulares e desalinhados com o posicionamento.
2. Prospeção sem critério de prioridade.
3. Mensagens genéricas ou com falsas promessas.
4. Oportunidades perdidas por falta de acompanhamento.
5. Decisões sem dados, ou com métricas inventadas.

## Objetivos do MVP

- Demonstrar o percurso completo perfil → estratégia → conteúdo → prospeção → mensagem → CRM → dashboard.
- Funcionar localmente, sem custos e sem Internet.
- Ser honesto: identificar sempre o que é IA, o que é predefinido e o que é fictício.

## Funcionalidades e prioridades

| Módulo | Prioridade | Notas |
|---|---|---|
| Onboarding e perfil | Must | ICP estruturado para pontuação determinística |
| Estratégia IA | Must | Versões; factos vs. recomendações |
| Criador de conteúdos | Must / Should | Geração Must; alternativas, transformações e verificações Should |
| Calendário editorial | Must | Estados e transições validadas; métricas manuais Should |
| Prospeção e Lead Scoring | Must | Importação CSV, pontuação explicada, exportação |
| Mensagens comerciais | Must | Aprovação humana obrigatória |
| CRM | Must / Should | Fases e interações Must; Kanban Should |
| Dashboard | Must | Métricas com definições formais |
| Assistente IA | Should | Só leitura, com fontes |
| Definições e dados | Should | Exportar, eliminar, repor demo, qualidade da IA |

## Critérios de aceitação

### Perfil
- **Dado** um perfil sem nome, **quando** guardo, **então** vejo «Nome da empresa» com o motivo e nada é gravado.
- **Dado** um perfil válido, **quando** guardo e reinicio a aplicação, **então** os dados mantêm-se.
- **Dado** um perfil alterado, **quando** guardo, **então** as pontuações dos potenciais clientes são recalculadas.

### Estratégia
- **Dado** um perfil, **quando** gero a estratégia, **então** cada recomendação tem objetivo e origem (perfil/IA).
- **Quando** guardo, **então** fica uma nova versão ativa e os pilares aparecem no criador de conteúdos.

### Conteúdos e calendário
- **Quando** gero uma publicação, **então** o texto é editável e a origem (IA local/predefinida) é indicada.
- **Dado** um texto com números não fornecidos ou termos de PT-BR, **então** vejo avisos.
- **Dado** um rascunho, **quando** tento marcá-lo como publicado, **então** a transição é recusada.
- **Dado** uma publicação aprovada, **quando** altero o texto, **então** volta a «Em revisão».
- **Quando** marco como planeada sem data, **então** a ação é recusada com uma mensagem clara.

### Prospeção
- **Dado** um CSV do Excel português (`;`, Windows-1252), **quando** importo, **então** é lido corretamente.
- **Dado** um CSV com erros, **então** vejo os erros por número de linha, os duplicados e as colunas ignoradas antes de confirmar.
- **Dado** um potencial cliente, **então** a pontuação 0–100 tem detalhe por critério, pesos usados e dados em falta assinalados.
- **Dado** um texto com instruções maliciosas no CSV, **então** é guardado como dado e não altera a pontuação.

### Mensagens
- **Dado** um rascunho, **então** não o posso copiar nem marcar como enviado antes de o aprovar com confirmação.
- **Dado** um potencial cliente sem histórico, **quando** escolho «Seguimento», **então** a geração é bloqueada.
- **Quando** registo o envio, **então** é criada a interação no CRM e a oportunidade passa a «Contactado».

### CRM
- **Quando** mudo de fase, **então** a alteração fica no histórico; «Perdido» exige motivo.
- **Dado** um seguimento com data passada, **então** aparece como em atraso no CRM e no dashboard.

### Dashboard
- Todos os valores coincidem com as definições em ARCHITECTURE.md (verificado em `tests/test_dashboard.py`).
- Sem dados, mostra um estado vazio com a ação seguinte.

### Assistente
- Responde apenas com dados internos, mostra as fontes e não altera registos.

### Transversais
- Sem Ollama, a aplicação continua utilizável no modo de demonstração identificado.
- Erros comuns mostram mensagens úteis, sem detalhes técnicos.

## Métricas de sucesso do produto (a medir na fase de validação)

| Métrica | Objetivo inicial (hipótese) |
|---|---|
| Tempo até à primeira publicação aprovada | < 10 minutos desde o primeiro arranque |
| Avaliações positivas das gerações (👍) | > 70% |
| Publicações planeadas por semana | ≥ 2 por empresa ativa |
| Seguimentos em atraso | Tendência decrescente |
| Taxa de importação CSV sem erros bloqueantes | > 90% dos ficheiros |

Estes objetivos são hipóteses a validar com utilizadores reais, não resultados medidos.
