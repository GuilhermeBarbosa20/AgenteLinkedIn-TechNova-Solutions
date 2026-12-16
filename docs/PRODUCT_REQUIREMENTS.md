# Requisitos do produto — Growth Agent

## Visão

Dar a profissionais e PME B2B um "copiloto" de crescimento no LinkedIn que liga marketing e vendas num único percurso,
com IA que acelera o trabalho sem substituir o julgamento humano, regras transparentes e respeito pelos dados.

## Utilizadores-alvo

| Persona | Objetivo | Dor principal |
|---|---|---|
| Fundador / diretor comercial de PME | Mais reuniões qualificadas com pouco tempo | Não sabe a quem dar prioridade nem tem tempo para escrever |
| Marketeer generalista | Presença consistente no LinkedIn | Falta de estratégia e de tempo para produzir |
| Comercial júnior / SDR | Saber o que fazer a seguir | Listas desorganizadas e seguimentos esquecidos |
| Profissional (marca pessoal / procura de emprego) | Ser visto por quem contrata e manter a rede ativa | Não sabe o que publicar, quando, nem o que resultou |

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
| Contas locais | Must | Dados separados por conta; eliminação da conta |
| Perfil pessoal | Must | Mesmos módulos, voz em nome próprio |
| Importação do LinkedIn (ficheiros oficiais) | Must | Perfil, publicações, ligações, estatísticas |
| Análise LinkedIn | Should | Plano diário/semanal, desempenho, hashtags, rede |
| Entrar com LinkedIn / Publicar | Could | APIs oficiais gratuitas; opcionais; dependem da aplicação do utilizador |
| Agente IA | Should | Conversa e propostas; o utilizador decide guardar ou publicar |
| Média (gráfico, carrossel PDF, imagem, vídeo, sondagem) | Should | Gráficos desenhados localmente; sem fotografias nem vídeos gerados |
| Claude | Could | Opcional e pago, com a chave do utilizador; avisos de custo e de envio de dados |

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

### Contas e LinkedIn
- **Dado** um email errado ou uma palavra-passe errada, **então** a mensagem é a mesma (não revela se a conta existe).
- **Dado** 5 tentativas falhadas, **então** a conta fica bloqueada 5 minutos.
- **Dado** um primeiro acesso, **então** escolho perfil manual (pessoal/empresa), importação do LinkedIn ou demonstração.
- **Dado** o ZIP oficial do LinkedIn, **quando** importo, **então** emails, data de nascimento e moradas não são guardados.
- **Dado** menos de 2 publicações num dia da semana, **então** esse dia não é apresentado como «melhor dia».
- **Dado** um regresso do LinkedIn com `state` inválido ou reutilizado, **então** nenhuma sessão é iniciada.
- **Dado** um email do LinkedIn igual ao de uma conta existente, **então** a conta não é associada automaticamente.
- **Dado** uma publicação aprovada, **quando** carrego em «Publicar no LinkedIn», **então** tenho de confirmar antes do envio.

### Agente e média
- **Dado** um pedido com tema, **quando** falo com o agente, **então** recebo uma proposta editável (ou perguntas, se faltar o tema).
- **Dado** um pedido explícito de sondagem, carrossel ou gráfico, **então** a proposta traz essa média.
- **Dado** um gráfico «número-chave», **quando** o número não está no texto, **então** passa a «frase de destaque».
- **Dado** o modo Claude, **então** a interface indica que é pago e que os dados do pedido vão para a Anthropic.

### Transversais
- Sem Ollama, a aplicação continua utilizável no modo de demonstração identificado.
- Erros comuns mostram mensagens úteis, sem detalhes técnicos.
- Sem credenciais do LinkedIn, tudo funciona exceto Entrar com LinkedIn e Publicar.

## Métricas de sucesso do produto (a medir na fase de validação)

| Métrica | Objetivo inicial (hipótese) |
|---|---|
| Tempo até à primeira publicação aprovada | < 10 minutos desde o primeiro arranque |
| Avaliações positivas das gerações (👍) | > 70% |
| Publicações planeadas por semana | ≥ 2 por empresa ativa |
| Seguimentos em atraso | Tendência decrescente |
| Taxa de importação CSV sem erros bloqueantes | > 90% dos ficheiros |

Estes objetivos são hipóteses a validar com utilizadores reais, não resultados medidos.
