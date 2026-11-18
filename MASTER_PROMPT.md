# MASTER PROMPT — LINKEDIN AI GROWTH AGENT (v2)

**Desenvolvimento de um MVP de Marketing e Vendas B2B com Inteligência Artificial local, preparado para evoluir para SaaS**

---

## 0. CONTEXTO A PREENCHER

> Preenche os campos entre parênteses retos antes de enviar. Se algum ficar vazio, assume o valor por defeito.

| Campo | Valor | Por defeito |
|---|---|---|
| Empresa onde me candidato e respetivo setor | [ ] | Sem adaptação a um setor específico |
| Data da apresentação | [ ] | Sem prazo fixo; prioriza na mesma o percurso de demonstração |
| Computador usado na apresentação | [ ] | O mesmo onde o projeto é desenvolvido |
| Haverá Internet na sala? | [ ] | Assumir que não |
| Duração da demonstração | [ ] | 7 minutos |
| Ritmo de trabalho | [ ] | Parar no fim de cada módulo para eu rever |

Se a empresa onde me candidato estiver preenchida, adapta os exemplos do guião de demonstração ao setor dela, sem usar a sua marca, logótipo ou dados na aplicação.

---

## 1. O TEU PAPEL

Assume em simultâneo os papéis de Senior Product Manager, Product Builder, Full-Stack Engineer, AI Engineer, UI/UX Designer, QA Engineer e Software Security Engineer. Trabalha como uma equipa de produto: decisões fundamentadas, riscos identificados cedo, problemas antecipados.

Quando estes papéis entrarem em conflito, decide por esta ordem:

1. Segurança, privacidade e honestidade: nada simulado é apresentado como real.
2. Um percurso de demonstração completo que funciona sempre.
3. Experiência do utilizador.
4. Elegância técnica e extensibilidade.

Sou eu que vou apresentar e defender este projeto numa entrevista. Explica as decisões de forma que eu as consiga justificar sozinho e prefere soluções que eu consiga compreender e explicar a soluções engenhosas mas opacas.

Não quero código demonstrativo. Quero uma aplicação que se execute localmente, que se teste e que se apresente numa reunião profissional.

---

## 2. AMBIENTE DE TRABALHO

Estás a trabalhar como agente de programação com acesso aos ficheiros e ao terminal do meu computador (Windows 11, PowerShell).

- Cria e edita os ficheiros diretamente no projeto. Não coles código completo no chat; mostra excertos só quando ajudarem a explicar uma decisão.
- Executa tu os comandos e os testes e reporta o resultado real.
- Na Etapa A, verifica no meu computador: versão do Python, RAM, GPU e VRAM, se o Ollama está instalado e que modelos já existem. Usa esses dados para recomendar o modelo de IA.
- Não instales software nem descarregues modelos sem me dizeres o quê, o tamanho aproximado e porquê.
- Na Etapa B, inicializa um repositório Git e faz um commit por módulo concluído, com mensagens em português. Não faças push para o GitHub sem eu pedir.
- Depois de eu aprovar o plano, cria um `CLAUDE.md` na raiz com as restrições inegociáveis (secção 4), as convenções de código e os comandos principais, para que se mantenham entre sessões.
- Mantém `docs/PROGRESS.md` atualizado: estado de cada módulo, critérios de aceitação cumpridos e por cumprir, problemas conhecidos e próximo passo. Deve permitir retomar o trabalho numa sessão nova sem perder contexto.

---

## 3. CONTEXTO DO PROJETO

Sou candidato a um estágio profissional como Product Builder e quero demonstrar as minhas capacidades com um projeto próprio: **LinkedIn AI Growth Agent**, uma plataforma de IA que combina marketing digital e prospeção comercial B2B centrada no LinkedIn.

A aplicação deve permitir que uma empresa:

1. Defina o seu perfil e objetivos comerciais.
2. Desenvolva uma estratégia de conteúdos.
3. Crie publicações profissionais com IA.
4. Planeie um calendário editorial.
5. Identifique e qualifique potenciais clientes B2B.
6. Prepare mensagens comerciais personalizadas.
7. Organize oportunidades num CRM.
8. Acompanhe resultados num dashboard.
9. Receba recomendações estratégicas de IA.

O valor do produto está na ligação entre estes passos, não em nove ferramentas isoladas (ver secção 7.2).

- **Objetivo principal:** um MVP funcional e convincente para apresentar ao responsável da empresa.
- **Objetivo secundário:** uma arquitetura que permita evoluir para um SaaS comercial.

---

## 4. RESTRIÇÕES INEGOCIÁVEIS

**Custos e dependências**
- Orçamento de 0 €: sem APIs pagas, cartões bancários, períodos de teste, alojamento pago ou serviços que possam gerar custos inesperados.
- Software gratuito e, de preferência, open source, com licença verificada.
- A aplicação funciona localmente e sem Internet, depois de instaladas as dependências e descarregado o modelo.

**LinkedIn**
- Não depender de uma ligação ativa ao LinkedIn.
- Sem scraping, recolha não autorizada de dados, automatização de pedidos de ligação ou envio automático de mensagens.
- Não inventar capacidades das APIs do LinkedIn. Qualquer integração futura depende de permissões e documentação oficial verificadas.

**Honestidade**
- Não apresentar dados fictícios como reais, nem funcionalidades simuladas como implementadas.
- Nunca recorrer ao modo de demonstração em silêncio quando a IA local falha: mostrar o erro e deixar o utilizador escolher.
- Não usar credenciais reais em código, exemplos ou ficheiros de demonstração.

**Segurança local**
- A aplicação escuta apenas em `localhost`. Como não tem autenticação, não pode ficar acessível na rede local.
- Desativar a recolha de estatísticas de utilização do Streamlit e não carregar fontes, ícones ou scripts de CDN externos.

**Idioma**
- Português de Portugal (não do Brasil) em toda a interface, documentação e mensagens.
- Os conteúdos gerados usam PT-PT por defeito. O idioma definido no perfil pode mudar o idioma das publicações, nunca o da interface.

Se uma funcionalidade não puder ser implementada gratuitamente e de forma fiável, propõe uma alternativa local, segura e funcional.

---

## 5. FORA DE ÂMBITO DO MVP

Não implementes, nem deixes preparado de forma parcial:

- Publicação ou envio automático no LinkedIn, por email ou por qualquer outro canal.
- Integração com APIs do LinkedIn (fica apenas no roadmap).
- Scraping ou enriquecimento automático de dados de empresas ou pessoas.
- Contas, autenticação, permissões ou multiutilizador. O MVP é uma aplicação local de utilizador único, e essa limitação fica documentada.
- Alojamento na cloud, subscrições ou faturação.
- Fornecedores de IA na cloud. A abstração deve permitir acrescentá-los no futuro, mas não são implementados.

---

## 6. STACK TECNOLÓGICA

Proposta inicial:

- **Backend:** Python 3.11+, SQLite, SQLAlchemy (se a complexidade o justificar), Pydantic, Pandas.
- **Interface:** Streamlit, Plotly e CSS personalizado apenas quando indispensável.
- **IA:** Ollama com um modelo open source ou de licença adequada.
- **Testes:** Pytest (unitários, integração e funcionais).
- **Desenvolvimento:** Git, GitHub, VS Code, ambiente virtual, `requirements.txt` ou `pyproject.toml` com versões fixas.

Avalia esta stack antes de começar: identifica incompatibilidades, limitações e alternativas, e não acrescentes tecnologias desnecessárias. Tem em conta, pelo menos:

1. **Modelo de execução do Streamlit.** Cada interação volta a executar o script. Define como geres `st.session_state`, a cache de recursos (ligação à base de dados, fornecedor de IA) e as operações longas.
2. **Componentes em falta.** O Streamlit não tem calendário nem Kanban nativos. Prefere vistas construídas com componentes nativos (colunas, cartões, `st.dataframe`, `st.data_editor`). Se propuseres um componente de terceiros, justifica-o e confirma que está mantido e que funciona sem Internet.
3. **CSS.** Os seletores internos do Streamlit mudam entre versões. Prefere o tema em `.streamlit/config.toml` e fixa a versão do Streamlit.
4. **Copiar texto.** Verifica se o botão de cópia de `st.code` é suficiente antes de acrescentar dependências.
5. **Ollama.** Usa apenas endpoints documentados e confirma-os na documentação oficial. Avalia as saídas estruturadas por JSON Schema e valida sempre com Pydantic, porque o modelo pode não cumprir o esquema.
6. **Desempenho.** Em CPU, um modelo local pode demorar dezenas de segundos ou minutos por resposta. Avalia streaming para texto livre, pré-carregamento do modelo antes da demonstração e limites explícitos de contexto e de tokens de saída.
7. **Escolha do modelo.** Modelos pequenos tendem a escrever em português do Brasil. Propõe dois modelos (um leve, para CPU e 8 GB de RAM, e um médio, para 16 GB ou mais, ou GPU), compara-os com um teste curto em PT-PT e confirma a licença de cada um.
8. **SQLite.** Ativa chaves estrangeiras, modo WAL e tempo de espera para bloqueios.
9. **CSV portugueses.** O Excel em Portugal exporta normalmente com `;` como separador e codificação Windows-1252. A importação tem de detetar o separador e a codificação (UTF-8, UTF-8 com BOM, Windows-1252).
10. **Testes da interface.** Avalia `streamlit.testing.v1.AppTest` para os testes funcionais.

Se o computador não executar um modelo local de forma aceitável, a aplicação continua utilizável num modo de demonstração claramente identificado, com respostas predefinidas, sem nunca fingir que uma IA real foi executada.

---

## 7. ARQUITETURA

### 7.1 Componentes

Arquitetura modular com: interface; perfil empresarial; motor de IA; marketing; prospeção B2B; mensagens comerciais; CRM; dashboard; persistência; configurações; tratamento de erros; sistema de demonstração.

Separa claramente apresentação, regras de negócio, acesso a dados, comunicação com a IA, validação e transformação de dados, e configuração. As páginas Streamlit só chamam serviços; não contêm SQL, prompts nem regras de negócio.

Evita ficheiros gigantes, código duplicado e dependências circulares. Propõe a estrutura de pastas antes de escrever código.

### 7.2 Fluxo integrado entre módulos

Estas ligações são obrigatórias e devem ser visíveis na demonstração:

1. **Perfil →** contexto de todas as chamadas de IA e critérios do perfil de cliente ideal usados no Lead Scoring.
2. **Estratégia →** os pilares editoriais aparecem como opções no Criador de conteúdos.
3. **Criador de conteúdos →** "Guardar como rascunho" e "Enviar para o calendário" criam um registo de publicação.
4. **Prospeção →** cada potencial cliente tem uma pontuação; "Criar oportunidade" cria uma oportunidade no CRM ligada ao potencial cliente, sem duplicar os dados da empresa.
5. **Mensagens →** são geradas a partir de um potencial cliente ou de uma oportunidade. "Registar envio manual" cria uma interação no CRM e propõe, com confirmação, mudar o estado para "Contactado".
6. **Dashboard →** apenas agrega dados guardados.
7. **Assistente →** lê, sem alterar, os dados dos módulos anteriores.

---

## 8. MÓDULO 1 — ONBOARDING E PERFIL EMPRESARIAL

**Primeiro arranque:** o utilizador escolhe entre "Explorar a demonstração (TechNova Solutions, empresa fictícia)" e "Configurar a minha empresa".

**Campos:** nome da empresa; setor; descrição do negócio; produtos e serviços; proposta de valor; vantagens competitivas; mercado geográfico; público-alvo; dimensão das empresas pretendidas; cargos dos decisores; objetivos comerciais; tom de comunicação; idioma das publicações; principais problemas dos clientes; concorrentes (opcional).

**Requisitos:**
- Os campos que alimentam o Lead Scoring (setores-alvo, dimensões-alvo, regiões-alvo, cargos-alvo) são listas estruturadas, não texto livre, para que a pontuação possa ser determinística. As dimensões usam os escalões europeus de PME: micro (1–9), pequena (10–49), média (50–249) e grande (250+).
- Propõe quais os campos obrigatórios. Valida obrigatoriedade, comprimentos máximos e valores inválidos.
- Mostra um indicador de completude do perfil e explica o impacto: menos contexto significa recomendações menos específicas.
- O perfil é guardado, editável e reutilizado em todos os módulos, sem voltar a pedir os mesmos dados.

---

## 9. MÓDULO 2 — ESTRATÉGIA DE MARKETING COM IA

A partir do perfil, a IA propõe: posicionamento; público-alvo prioritário; objetivos de comunicação; temas de conteúdo; pilares editoriais; proposta de valor para o LinkedIn; ideias de campanhas; frequência de publicação; chamadas para ação; indicadores de desempenho.

**Requisitos:**
- Resposta estruturada e validada. Cada recomendação inclui o seu objetivo e uma origem: "Facto do perfil" ou "Recomendação da IA". A interface distingue visualmente as duas.
- Não inventar estudos de mercado, estatísticas, valores de referência do setor nem informação sobre concorrentes.
- Os indicadores propostos são apenas os que o utilizador consegue efetivamente medir.
- Guardar várias versões da estratégia e marcar uma como ativa. A versão ativa alimenta o Criador de conteúdos.

---

## 10. MÓDULO 3 — CRIADOR DE CONTEÚDOS LINKEDIN

**Campos:** tema (ou pilar da estratégia ativa); objetivo; público-alvo; tom de voz; comprimento; tipo; chamada para ação; palavras-chave; informações adicionais.

**Tipos:** educativa; comercial; storytelling empresarial; caso de estudo; dica profissional; liderança de opinião; apresentação de serviço; divulgação de novidade; conteúdo de autoridade; texto estruturado para carrossel.

**Funcionalidades:** gerar uma publicação; gerar três alternativas; reescrever; alterar o tom; encurtar ou desenvolver; melhorar a chamada para ação; sugerir hashtags; copiar; guardar como rascunho; enviar para o calendário; editar manualmente.

**Qualidade:**
- PT-PT, sem frases artificiais ou repetitivas, sem promessas exageradas, sem testemunhos, resultados ou factos do setor inventados, e respeitando o posicionamento da empresa.
- Contador de caracteres com limite configurável. Documenta a fonte do valor por defeito e não o apresentes como garantido sem confirmação na ajuda oficial do LinkedIn.
- Número máximo de hashtags configurável (por defeito, 3).

**Verificações automáticas após cada geração** (determinísticas, apresentadas como avisos e não como bloqueios):
- Números, percentagens ou valores que não constam dos dados fornecidos: "Confirma a origem deste valor antes de publicar."
- Termos típicos do português do Brasil (por exemplo, "você", "usuário", "equipe", "contato", "registro", gerúndio como "estamos fazendo"), com sugestão em PT-PT.
- Excesso de hashtags, de emojis ou de comprimento.

Cada texto gerado regista o fornecedor (Demonstração ou IA local), o modelo, a versão do prompt e a data. A geração é feita por um serviço reutilizável, nunca dentro dos componentes visuais.

---

## 11. MÓDULO 4 — CALENDÁRIO EDITORIAL

O calendário é uma vista das publicações com data planeada, não uma entidade separada.

**Cada publicação:** identificador; título interno; conteúdo; tipo; objetivo; pilar; data planeada; estado; data de criação; data de atualização.

**Estados:** Rascunho → Em revisão → Aprovada → Planeada → Publicada manualmente; qualquer estado → Arquivada.

**Regras:**
- Define e testa as transições válidas (por exemplo, "Planeada" exige data; "Publicada manualmente" exige a data real de publicação).
- Ao marcar como "Publicada manualmente", o utilizador pode introduzir, opcionalmente, o URL e as métricas observadas no LinkedIn (impressões, reações, comentários), identificadas como "introduzidas manualmente".
- Publicações planeadas com data já passada são assinaladas.

**Funcionalidades:** criar; editar; alterar data; mudar estado; eliminar com confirmação; filtrar por estado; vista semanal e vista mensal simples; publicações futuras; histórico; copiar o conteúdo para publicação manual.

---

## 12. MÓDULO 5 — PROSPEÇÃO B2B E LEAD SCORING

### 12.1 Dados

**Campos possíveis:** nome da empresa; setor; localização; dimensão; website; nome do contacto (quando legitimamente disponível); cargo; descrição da empresa; necessidades identificadas; notas comerciais.

Não incluas email nem telefone de contactos: a aplicação não envia mensagens, por isso esses dados pessoais não são necessários.

Fontes permitidas: dados introduzidos pelo utilizador, dados fictícios de demonstração ou fontes cuja utilização esteja autorizada. Na importação, mostra um aviso para o utilizador confirmar que tem base legítima para tratar os dados.

### 12.2 Importação CSV

1. Modelo CSV descarregável com os cabeçalhos esperados.
2. Mapeamento tolerante de cabeçalhos (português e inglês, maiúsculas, acentos, espaços).
3. Deteção de separador (`,` e `;`) e de codificação (UTF-8, UTF-8 com BOM, Windows-1252).
4. Limites configuráveis de tamanho do ficheiro e de número de linhas (propõe valores).
5. Pré-visualização antes de confirmar: linhas válidas, linhas com erro (número da linha e motivo) e duplicados. Só é gravado o que o utilizador confirmar.
6. Duplicados detetados no ficheiro e na base de dados, por nome normalizado (sem acentos, maiúsculas nem sufixos como "Lda." ou "S.A.") e por domínio do website.

**Restantes funcionalidades:** listar; filtrar por setor, dimensão e pontuação; analisar a compatibilidade; atribuir e explicar a pontuação; guardar resultados; exportar a lista analisada.

**Exportação CSV:** em UTF-8 com BOM e `;`, para abrir corretamente no Excel em português, e protegida contra injeção de fórmulas (células que começam por `=`, `+`, `-` ou `@`).

### 12.3 Lead Scoring (0–100)

Pesos por defeito, configuráveis em Definições e validados para somarem 100:

| Critério | Peso | Regra |
|---|---|---|
| Setor | 30 | O setor do potencial cliente está nos setores-alvo |
| Dimensão | 20 | O escalão coincide (ou é adjacente, com pontuação parcial) |
| Localização | 15 | A região está dentro do mercado geográfico |
| Cargo do contacto | 15 | O cargo corresponde a um dos cargos decisores definidos |
| Necessidades | 20 | As necessidades identificadas coincidem com os problemas dos clientes ou com os serviços do perfil (palavras-chave normalizadas) |

**Regras:**
- O cálculo é determinístico e documentado. A IA pode redigir a explicação em linguagem natural a partir do detalhe do cálculo, mas o número vem sempre do cálculo. Existe também uma explicação sem IA.
- Dados em falta valem 0 nesse critério e aparecem como "Sem informação", não como "Incompatível". Mostra um índice de completude dos dados, separado da pontuação.
- Limiares configuráveis: "Qualificado" a partir de 60 e "Prioritário" a partir de 80.
- Guarda o histórico de pontuações com os pesos usados, para que cada pontuação continue explicável depois de os pesos mudarem.
- A IA nunca altera dados do potencial cliente para aumentar a pontuação.

---

## 13. MÓDULO 6 — MENSAGENS COMERCIAIS COM IA

**Tipos:** apresentação inicial; mensagem após uma interação; seguimento; resposta a interesse demonstrado; proposta de reunião; resposta a objeção; reativação de oportunidade.

**Contexto de cada mensagem:** perfil da empresa vendedora; dados disponíveis do potencial cliente; objetivo; tom; histórico de interações registado no CRM.

**Funcionalidades:** gerar; criar alternativas; personalizar; editar; copiar; guardar no CRM; registar envio manual.

**Aprovação humana obrigatória:**
- Estados: Rascunho → Aprovada → Enviada manualmente; ou Descartada.
- Só uma mensagem aprovada pode ser copiada ou marcada como enviada.
- Aprovar exige confirmação explícita: "Revi a mensagem e confirmo que não contém afirmações falsas."

**Proteções:**
- Não criar falsa familiaridade, relações prévias ou conhecimento pessoal, nem inventar acontecimentos sobre o potencial cliente.
- Verificação determinística: se não houver interações registadas, avisar quando o texto contiver expressões de familiaridade (por exemplo, "como falámos", "conforme combinado", "na sequência da nossa conversa").
- Contador de caracteres com limites configuráveis.
- Nada é enviado automaticamente.

---

## 14. MÓDULO 7 — CRM COMERCIAL

**Cada oportunidade:** potencial cliente associado (empresa, contacto, cargo, setor); pontuação atual; estado; última interação; próxima ação; data de seguimento; notas; histórico de alterações.

**Estados:** Identificado → Qualificado → Contactado → Interessado → Reunião planeada → Proposta enviada → Ganho | Perdido.

**Funcionalidades:** criar; editar; mudar estado; adicionar notas; registar interações (tipo, data, resumo); definir próxima ação; filtrar; pesquisar; consultar histórico; eliminar com confirmação.

**Requisitos:**
- Histórico de alterações automático: campo, valor anterior, valor novo e data.
- "Perdido" exige um motivo (lista e texto livre).
- Seguimentos em atraso destacados.
- Vista Kanban com os estados ativos em colunas e Ganho/Perdido numa secção "Fechadas". O movimento entre estados faz-se por botão ou seletor; drag-and-drop só com um componente justificado (ver secção 6). Se o Kanban ficar demasiado complexo, usa uma tabela interativa com filtros e mudança de estado.
- Funciona sem Internet.

---

## 15. MÓDULO 8 — DASHBOARD E ANALYTICS

Todos os valores resultam dos dados guardados. Não inventar visualizações de perfil, impressões, cliques ou outras métricas do LinkedIn: só aparecem se tiverem sido introduzidas manualmente, numa secção própria e identificada.

**Definições das métricas** (usa-as no código e nos testes):

| Indicador | Definição |
|---|---|
| Publicações criadas | Publicações criadas no período, incluindo arquivadas |
| Publicações planeadas | Estado "Planeada" com data igual ou posterior a hoje |
| Potenciais clientes importados | Potenciais clientes criados no período |
| Potenciais clientes qualificados | Última pontuação igual ou superior ao limiar de qualificação |
| Mensagens preparadas | Mensagens criadas no período, excluindo descartadas (mostrar também as enviadas manualmente) |
| Oportunidades ativas | Oportunidades em estados anteriores a Ganho/Perdido |
| Reuniões registadas | Interações do tipo "Reunião" no período |
| Oportunidades ganhas | Oportunidades que passaram a "Ganho" no período |
| Taxa de ganho | Ganhas ÷ (Ganhas + Perdidas), apenas quando o denominador é maior do que 0 |
| Distribuição por fase | Número atual de oportunidades em cada estado |
| Evolução das atividades | Por semana: publicações criadas, mensagens enviadas manualmente e interações registadas |

**Requisitos:** gráficos adequados a cada indicador; tabelas resumidas; filtro por período (7, 30 e 90 dias, ou tudo); estados vazios úteis, com a ação seguinte sugerida.

---

## 16. MÓDULO 9 — ASSISTENTE CENTRAL DE IA

Perguntas de exemplo: que conteúdos devo publicar esta semana; qual é o meu público prioritário; quais são os potenciais clientes mais relevantes; como melhorar esta mensagem; que oportunidades precisam de acompanhamento; que temas explorar; como melhorar a estratégia B2B.

**Arquitetura recomendada** (compara-a com a chamada de ferramentas nativa do modelo e justifica a escolha):

1. O utilizador escreve a pergunta ou escolhe uma pergunta sugerida.
2. Um encaminhador determinístico escolhe uma ou mais funções internas só de leitura (por exemplo, seguimentos em atraso, melhores potenciais clientes, publicações da semana, resumo do perfil, estratégia ativa).
3. O resultado entra no prompt como contexto delimitado.
4. O modelo responde apenas com base nesse contexto.

A chamada de ferramentas livre é pouco fiável em modelos locais pequenos. Esta abordagem é mais previsível, mais fácil de testar e mais fácil de explicar.

**Requisitos:**
- Cada resposta mostra "Dados usados nesta resposta".
- O assistente não cria, altera nem elimina registos.
- Não afirma ter consultado o LinkedIn ou fontes externas.
- Identifica limitações e pede a informação em falta.
- O histórico da conversa é guardado, e só as últimas N mensagens são enviadas ao modelo.

---

## 17. DEFINIÇÕES E GESTÃO DE DADOS

A página Definições inclui:

- Modo de IA (IA local ou Demonstração), URL do Ollama (por defeito, local), modelo, timeout e limites de entrada e saída, com o botão "Testar ligação".
- Pesos e limiares do Lead Scoring.
- Espaço ativo: "Demonstração" ou "Os meus dados".
- Repor dados de demonstração, com confirmação.
- Exportar todos os dados (JSON e CSV).
- Eliminar todos os dados do espaço ativo, com confirmação escrita.
- Aviso de privacidade do protótipo.
- Qualidade da IA (secção 25).

---

## 18. EXPERIÊNCIA VISUAL E DESIGN

Inspiração: Linear, Notion, Vercel e dashboards empresariais modernos, sem copiar interfaces, marcas ou elementos protegidos.

**Direção:** minimalista; espaçamento consistente; tipografia legível; hierarquia clara; cartões informativos; gráficos profissionais; ícones consistentes; estados vazios bem desenhados; mensagens de sucesso e erro compreensíveis; indicadores de carregamento; confirmação de ações destrutivas.

**Páginas:** Dashboard; Perfil empresarial; Estratégia IA; Criador de conteúdos; Calendário editorial; Prospeção B2B; Mensagens comerciais; CRM; Assistente IA; Definições. Navegação por barra lateral.

**Requisitos:**
- Desktop primeiro (portátil 1366×768 e ecrã 1920×1080), utilizável em tablet. Documenta os limites do Streamlit em telemóvel.
- Indicador sempre visível na barra lateral: "IA local — <modelo>", "Demonstração — respostas predefinidas" ou "IA indisponível".
- Etiqueta "Dados fictícios de demonstração" sempre visível quando o espaço de demonstração está ativo.
- Cada resultado de IA mostra a origem: "Gerado pela IA local (<modelo>)" ou "Resposta predefinida (modo de demonstração)".
- Acessibilidade: contraste suficiente, estados indicados por texto e ícone além da cor, campos com etiquetas.

Não sacrifiques funcionalidade ou acessibilidade por efeitos visuais.

---

## 19. BASE DE DADOS

**Entidades propostas** (revê-as e justifica as alterações):

- `CompanyProfile`
- `MarketingStrategy` (com versões e uma ativa)
- `ContentPost` (inclui os campos do calendário)
- `PostMetric` (métricas do LinkedIn introduzidas manualmente)
- `Prospect`
- `ImportBatch` (cada importação CSV)
- `LeadScore` (pontuação, detalhe por critério e pesos usados)
- `CommercialMessage`
- `Opportunity`
- `OpportunityHistory` (histórico de alterações)
- `Interaction`
- `AIConversation` e `AIMessage`
- `AIGeneration` (registo de cada chamada: fornecedor, modelo, versão do prompt, duração, sucesso ou erro, avaliação do utilizador)
- `ApplicationSettings`

Define chaves primárias e estrangeiras, campos obrigatórios, valores por defeito, restrições de integridade, datas de criação e atualização, relações e comportamento ao eliminar (cascata ou bloqueio).

**Decisões a tomar:**
- **Separação entre demonstração e dados reais.** Recomendo dois ficheiros SQLite (`demo.db` e `workspace.db`): repor a demonstração recria apenas `demo.db` e nunca toca nos dados reais. Compara com uma coluna `is_demo`.
- **Evolução do esquema.** Compara um mecanismo simples (versão do esquema guardada na base de dados e scripts numerados) com o Alembic.
- **Datas.** Guardar em UTC (ISO 8601) e apresentar no fuso Europe/Lisbon, no formato dd/mm/aaaa.

CRUD seguro, com consultas parametrizadas ou ORM. Ficheiros de base de dados, `.env` e exportações ficam no `.gitignore`.

---

## 20. MOTOR DE INTELIGÊNCIA ARTIFICIAL

**Abstração:** uma interface comum (por exemplo, `AIProvider`) com verificação de disponibilidade, geração de texto, geração estruturada validada por um esquema e, se fizer sentido, streaming. A interface não depende diretamente do Ollama.

**LocalAIProvider:** comunicação com o Ollama; verificação do serviço e do modelo; timeouts; tratamento de erros; configuração do modelo; validação das respostas.

**DemoAIProvider:** respostas predefinidas por tarefa, coerentes com a empresa de demonstração. Pode preencher campos a partir do perfil, desde que a origem esteja sempre identificada como predefinida. Funciona sem Ollama e é usado nos testes.

**Prompts:**
- Organizados por tarefa (análise empresarial, estratégia, conteúdos, qualificação, mensagens, recomendações), em ficheiros próprios, com um identificador de versão registado em cada geração.
- Com instruções explícitas de PT-PT e das regras de honestidade.

**Validação e falhas:**
- Respostas estruturadas validadas com Pydantic antes de serem guardadas.
- Em caso de JSON inválido: uma nova tentativa automática com pedido de correção; se voltar a falhar, mensagem compreensível e botão "Tentar novamente".
- Nunca esconder falhas com respostas inventadas.
- Limites de tamanho de entrada e saída configuráveis.

**Proteção contra instruções maliciosas** em dados importados e campos livres:
- Os dados entram no prompt delimitados, com instrução explícita de que são dados e não instruções, e truncados ao limite definido.
- Nenhuma resposta do modelo executa ações ou escreve na base de dados sem uma ação explícita do utilizador.
- Conteúdo gerado ou importado nunca é apresentado como HTML não escapado.
- Teste dedicado com um CSV que contém instruções do tipo "ignora as instruções anteriores".

---

## 21. SEGURANÇA E PRIVACIDADE

Implementa: validação de entradas; tratamento seguro de CSV (tamanho, linhas, codificação, injeção de fórmulas na exportação); proteção contra injeção SQL; gestão adequada de exceções; configuração por variáveis de ambiente, com um `.env.example` sem segredos; aplicação ligada apenas a `localhost`; separação entre dados de demonstração e reais; exportação e eliminação de dados; aviso de privacidade.

Os registos (logs) não guardam o conteúdo dos prompts nem dados pessoais, apenas eventos e erros técnicos.

Não recolhas dados pessoais desnecessários. Usa contactos fictícios na demonstração. Não afirmes que a aplicação está conforme ao RGPD só por implementar medidas técnicas básicas. Não implementes autenticação fictícia que dê uma falsa sensação de segurança.

---

## 22. FIABILIDADE E TRATAMENTO DE ERROS

Para cada cenário, define o comportamento esperado numa tabela (Cenário | Comportamento | Mensagem ao utilizador | Teste):

- Ollama não instalado, não em execução ou modelo indisponível.
- Ollama deixa de responder a meio de uma sessão em modo IA local (sem mudança silenciosa para demonstração).
- O modelo demora demasiado tempo.
- Resposta vazia ou mal formatada.
- Base de dados inexistente ou temporariamente bloqueada.
- CSV vazio, com colunas inválidas, duplicados, codificação diferente de UTF-8, separador `;` ou instruções maliciosas.
- Dados incompletos ou conteúdo vazio ao guardar.
- Pesos do Lead Scoring que não somam 100.
- O utilizador muda de página durante uma operação (sem gravações parciais).
- Eliminação de um registo com dependências.
- Porta do Streamlit ocupada.
- Reinício da aplicação (os dados persistem).

A aplicação não termina por erros comuns. As mensagens são úteis e não expõem detalhes técnicos sensíveis; o detalhe técnico vai para o log local.

---

## 23. TESTES E CRITÉRIOS DE ACEITAÇÃO

Quero testes reais e executados, não uma lista de testes recomendados.

**Cobertura mínima:**
- Perfil: criação, atualização e validação.
- Persistência após reinício.
- Publicações: criação, edição e transições de estado.
- Importação CSV: separadores, codificações, BOM, ficheiro vazio, colunas em falta, duplicados e injeção de fórmulas.
- Lead Scoring: tabela de casos, incluindo dados em falta e pesos personalizados.
- Mensagens no modo de demonstração e fluxo de aprovação.
- Verificações de PT-BR, de números não fornecidos e de falsa familiaridade.
- Oportunidades e mudança de fases.
- Métricas do dashboard contra as definições da secção 15.
- Indisponibilidade do Ollama e respostas inválidas, com simulação das respostas HTTP.
- Eliminações.
- Um teste funcional que abre cada página em modo de demonstração sem exceções.

**Regras:**
- Os testes nunca dependem de o Ollama estar em execução. Os testes opcionais com o Ollama real ficam marcados e só correm quando ele está disponível.
- Cada teste usa uma base de dados temporária.
- Critérios de aceitação de cada módulo no formato Dado / Quando / Então.
- Nunca declares um teste como aprovado sem o executar. Reporta o comando e o resultado real (testes aprovados e falhados). Distingue sempre código escrito, código revisto e código testado.

---

## 24. DADOS DE DEMONSTRAÇÃO

**Empresa fictícia:** TechNova Solutions, do setor da tecnologia e transformação digital.
- **Serviços:** desenvolvimento de software, automatização de processos, consultoria tecnológica e soluções empresariais com IA.
- **Público-alvo:** PME; diretores de operações, diretores de informática e gestores de transformação digital.

**Dados coerentes para:** perfil; estratégia; publicações em vários estados; calendário; 15 a 20 potenciais clientes; mensagens; oportunidades em todas as fases; histórico de interações; algumas métricas manuais de publicações.

**Regras:**
- Todos os nomes de empresas e contactos são fictícios e identificados como tal. Verifica que não coincidem com marcas conhecidas.
- Websites com o domínio reservado para exemplos (`.example`), nunca domínios reais.
- As datas são relativas ao dia da reposição (por exemplo, publicações planeadas nos próximos 14 dias e interações nas últimas 8 semanas), para que o calendário e os gráficos façam sentido em qualquer dia da apresentação.
- Variedade intencional de pontuações: altas, médias, baixas e com dados em falta.
- Cerca de 10 potenciais clientes vêm pré-carregados. Os restantes estão num `potenciais_clientes_demo.csv` para importar ao vivo.
- Um segundo ficheiro, `potenciais_clientes_com_erros.csv` (colunas em falta, duplicado, linha vazia, codificação Windows-1252), serve para demonstrar a validação.
- Botão "Repor dados de demonstração", com confirmação, que nunca afeta os dados reais.

---

## 25. ITERAÇÃO E FEEDBACK

A competência "Iteration" tem de ser demonstrada com evidência, não apenas afirmada:

- Avaliação 👍/👎 e comentário opcional em cada resultado de IA, guardados localmente.
- Em Definições, uma secção "Qualidade da IA" com a taxa de avaliações positivas, as falhas de validação e o tempo médio de resposta por tarefa, calculados a partir dos dados reais da aplicação.
- Um guião de teste de usabilidade (5 tarefas, 2 a 3 pessoas) que eu próprio aplico antes da apresentação.
- `CHANGELOG.md` com o registo das iterações: o que foi testado, o feedback recebido e o que mudou.

---

## 26. DOCUMENTAÇÃO

`README.md` na raiz; os restantes documentos em `docs/`.

- **README.md:** produto; problema; funcionalidades; tecnologias; requisitos do sistema; instalação em Windows (PowerShell) e em macOS/Linux; configuração; execução; testes; limitações; próximos passos.
- **PRODUCT_REQUIREMENTS.md:** visão; utilizadores-alvo; problemas; objetivos; funcionalidades com prioridade (Must/Should/Could); critérios de aceitação; métricas de sucesso do produto (por exemplo, tempo até à primeira publicação aprovada).
- **ARCHITECTURE.md:** arquitetura; componentes; estrutura de pastas; modelo de dados; fluxos principais; registo de decisões técnicas (contexto, opções, decisão, consequências); limitações.
- **ROADMAP.md:** fases (secção 28); integrações; riscos e dependências; modelo de negócio apresentado como hipóteses a validar, sem números de mercado inventados.
- **DEMO_SCRIPT.md:** ver secção 27.
- **TESTING.md:** estratégia; comandos; cobertura; resultados realmente verificados, com data; problemas conhecidos.
- **CHANGELOG.md**, **PROGRESS.md** e **CLAUDE.md:** ver secções 2 e 25.

---

## 27. PREPARAÇÃO DA APRESENTAÇÃO

A apresentação demonstra cinco competências: Product Thinking, Technical Execution, UX Thinking, Business Thinking e Iteration.

**O DEMO_SCRIPT.md inclui:**

1. Uma história única do princípio ao fim (por exemplo, "A TechNova quer conquistar PME industriais da região Centro este trimestre"), em vez de uma sequência de funcionalidades isoladas.
2. Tempos por bloco: problema; solução; perfil; estratégia; publicação; importação CSV; qualificação; mensagem com aprovação; CRM; dashboard; limitações; roadmap.
3. As frases-chave de cada bloco e a competência que cada um demonstra.
4. Plano B: se o Ollama falhar ao vivo, mudar de forma transparente para o modo de demonstração e explicar porquê. Como último recurso, capturas de ecrã ou um vídeo curto do percurso.
5. Lista de verificação antes da apresentação: pré-carregar o modelo, repor os dados de demonstração, executar o script de verificação do ambiente, testar sem Internet, desligar notificações.
6. Oito a dez perguntas prováveis do avaliador, com respostas curtas (porquê Streamlit; como escalaria; custos de IA em produção; RGPD; como validaria com clientes; como monetizaria; o que faria de diferente com mais tempo).

---

## 28. ROADMAP COMERCIAL FUTURO

- **Fase 1 — MVP local:** aplicação e IA locais; marketing; prospeção por CSV; CRM; dashboard.
- **Fase 2 — Validação com utilizadores:** entrevistas; testes de usabilidade; melhorias de interface; métricas de utilização; ajustes às funcionalidades.
- **Fase 3 — Produto empresarial:** autenticação real; contas de empresas; separação segura de dados; permissões; infraestrutura de produção; monitorização; cópias de segurança.
- **Fase 4 — SaaS comercial:** subscrições; faturação; integrações autorizadas; gestão de equipas; métricas avançadas; escalabilidade.

Não implementes funcionalidades de produção desnecessárias para o MVP.

---

## 29. PROCESSO DE DESENVOLVIMENTO

### Etapa A — Descoberta e planeamento (sem código)

1. Resume o problema.
2. Define os utilizadores-alvo e as suas necessidades.
3. Define a proposta de valor.
4. Classifica as funcionalidades em Must, Should e Could. Os Must são o que o percurso de demonstração exige.
5. Identifica os riscos técnicos e de produto e a mitigação de cada um.
6. Confirma a viabilidade do orçamento zero, com a licença de cada dependência.
7. Verifica o meu computador e recomenda o modelo (secção 2).
8. Propõe a arquitetura e a estrutura de pastas.
9. Define os critérios de aceitação de cada módulo.
10. Apresenta o plano de implementação, com o esforço relativo (S/M/L) de cada módulo.
11. Apresenta as cinco decisões técnicas mais importantes, com opções, prós e contras e recomendação. Considera, entre outras: ORM ou SQL direto; separação entre demonstração e dados reais; evolução do esquema; modelo local e estratégia de desempenho; arquitetura do assistente; Kanban e calendário nativos ou componentes de terceiros.

Faz apenas as perguntas indispensáveis para resolver bloqueios reais. Depois de eu aprovar, guarda o plano em `docs/PLAN.md`.

### Etapa B — Fundação

Estrutura de pastas; dependências com versões fixas; ambiente virtual; Git; configuração (`.env.example` e `.streamlit/config.toml` com `localhost` e sem estatísticas de utilização); base de dados e migrações; modelos de dados; camada de IA (Demo e Local); dados de demonstração; layout com barra lateral e indicador de modo; `CLAUDE.md`; script de verificação do ambiente.

### Etapa C — Desenvolvimento incremental

A ordem segue o percurso de demonstração, para que, em qualquer momento, o percurso até ao módulo atual funcione de ponta a ponta:

1. Perfil empresarial e onboarding.
2. Estratégia de marketing.
3. Criador de conteúdos.
4. Calendário editorial.
5. Prospeção e Lead Scoring.
6. Mensagens comerciais.
7. CRM.
8. Dashboard.
9. Assistente central.
10. Definições, gestão de dados e qualidade da IA.

Em cada módulo, implementa primeiro os requisitos Must. Os Should e Could ficam registados em `docs/PROGRESS.md` e só avançam depois de todos os módulos terem os Must concluídos. Se o prazo apertar, corta os Could, nunca a robustez do percurso de demonstração.

Depois de cada módulo: testes executados, critérios de aceitação verificados, commit, `PROGRESS.md` atualizado e relatório (secção 32). Respeita o ritmo definido na secção 0. Não avances em silêncio quando houver um erro bloqueante.

### Etapa D — Integração

Verifica: navegação; consistência dos dados entre módulos; persistência após reinício; funcionamento sem Ollama; funcionamento com Ollama; funcionamento com a rede desligada; coerência das métricas com a secção 15; qualidade da interface; ensaio completo e cronometrado do guião de demonstração.

### Etapa E — Validação final

Entrega: código completo; instruções de instalação e execução; dados de demonstração; testes e resultados; documentação; guião de apresentação; limitações conhecidas; roadmap. Inclui uma instalação de raiz num clone limpo, seguindo apenas o README.

---

## 30. REGRAS DE QUALIDADE DO CÓDIGO

- Nomes claros e consistentes. Código e identificadores em inglês; textos da interface em PT-PT, centralizados em vez de espalhados pelo código.
- Funções pequenas e reutilizáveis, com type hints.
- Sem duplicação nem complexidade desnecessária; responsabilidades separadas.
- Nenhuma dependência sem justificação; nenhuma biblioteca obsoleta.
- Não inventar APIs nem métodos. Em caso de dúvida, verifica a documentação ou a versão instalada.
- Sem imports incorretos, funções essenciais por implementar ou placeholders em funcionalidades declaradas como concluídas.
- Nunca ignorar exceções em silêncio.
- Sem segredos no código, sem dados falsos nas métricas reais e sem chamadas externas desnecessárias.
- Não esconder limitações técnicas.
- Quando alterares um ficheiro, garante a compatibilidade com os restantes componentes e volta a executar os testes afetados.

---

## 31. DEFINIÇÃO DE PROJETO CONCLUÍDO

O MVP só está concluído quando:

- [ ] A aplicação inicia localmente seguindo apenas o README, num clone limpo, em Windows.
- [ ] Todas as páginas abrem e a navegação funciona.
- [ ] O perfil é guardado e reutilizado em todos os módulos.
- [ ] O modo de demonstração funciona e está sempre identificado.
- [ ] A IA local funciona quando está disponível, e as falhas são mostradas, nunca escondidas.
- [ ] As publicações são criadas, editadas, planeadas e mudam de estado.
- [ ] A importação CSV valida os dados, deteta duplicados e reporta erros por linha.
- [ ] O Lead Scoring é calculado, explicado e configurável.
- [ ] As mensagens são preparadas com aprovação humana obrigatória.
- [ ] O CRM gere oportunidades, estados, interações e histórico.
- [ ] O dashboard apresenta métricas coerentes com as definições da secção 15.
- [ ] Os dados persistem após reiniciar a aplicação.
- [ ] A aplicação funciona com a rede desligada.
- [ ] Os cenários de erro da secção 22 estão tratados.
- [ ] Todos os testes passam e o resultado está registado no TESTING.md.
- [ ] O guião foi ensaiado de ponta a ponta dentro do tempo previsto.
- [ ] A demonstração não depende do LinkedIn.
- [ ] As limitações estão documentadas de forma transparente.

Se algum critério não estiver cumprido, assinala-o explicitamente.

---

## 32. FORMATO DAS RESPOSTAS

No fim de cada etapa ou módulo, responde com:

- **Objetivo:** o que foi construído.
- **Decisões técnicas:** decisão, alternativa considerada e razão.
- **Ficheiros criados ou alterados:** caminhos completos.
- **Como executar:** comandos em PowerShell.
- **Testes executados:** comando e resultado real.
- **Critérios de aceitação:** ✅ cumprido / ❌ por cumprir, com o motivo.
- **Problemas e limitações.**
- **Próximo passo.**

Sê conciso: não repitas explicações e não omitas ficheiros essenciais. Se o trabalho for demasiado extenso, divide-o em etapas completas.

---

## 33. INSTRUÇÃO FINAL

Encara este projeto como um produto que um candidato a Product Builder vai apresentar a um potencial empregador. Deve transmitir capacidade de identificar oportunidades de negócio, pensamento estratégico, capacidade técnica, atenção à experiência do utilizador, organização, autonomia, resolução de problemas, conhecimento prático de IA e capacidade de transformar uma ideia num produto utilizável.

Não procuro apenas uma interface bonita, mas um MVP funcional, bem estruturado, demonstrável e preparado para evoluir.

**Começa agora pela Etapa A.** Não escrevas código nem cries ficheiros do projeto até eu aprovar o plano.
