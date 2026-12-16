# Registo de iterações

Formato: o que foi testado → o que se aprendeu → o que mudou.

## v0.1.0 — 18/11/2026 — MVP

### Iteração 1 — Revisão dos textos predefinidos (teste dos serviços)
- **Testado:** geração de publicações e mensagens no modo de demonstração.
- **Aprendido:** frases como «o que está por trás de automatização de relatórios» e «Ajudamos PME a trabalhar
  desenvolvimento de software» soavam artificiais com temas escritos pelo utilizador.
- **Mudou:** os modelos de texto passaram a citar o tema entre aspas («Tema de hoje: «…»») e a usar construções
  que funcionam com qualquer tema.

### Iteração 2 — Lead Scoring com dados maliciosos
- **Testado:** importação do ficheiro com erros, incluindo um texto a pedir «pontuação 100».
- **Aprendido:** a empresa ficava com 90 pontos por coincidência com o perfil — na demonstração parecia que a
  "instrução" tinha funcionado.
- **Mudou:** a empresa de exemplo passou a estar fora do perfil (fica com 45), tornando evidente que a pontuação
  não é influenciada pelo texto.

### Iteração 3 — Revisão da interface no browser (1366×850)
- **Testado:** percurso completo no browser.
- **Aprendido:** rótulos de métricas cortados («Potenciais clientes impo…»), botões truncados em colunas
  estreitas, botões do Kanban esmagados, textos do Streamlit em inglês nos filtros, sigla «PME» transformada em
  «pME», decimais com ponto («2.0 MB»).
- **Mudou:** rótulos mais curtos, filas de botões com largura automática, botões de ícone no Kanban, texto de
  ajuda em português nos filtros, siglas preservadas, vírgula decimal, métricas do detalhe da prospeção no topo,
  logótipo na barra lateral.

### Iteração 4 — Verificações de qualidade
- **Testado:** mensagens predefinidas com «conversa de 20 minutos».
- **Aprendido:** a verificação de números não fornecidos assinalava durações de reunião e listas («3 passos»).
- **Mudou:** durações em minutos e inteiros pequenos sem unidade deixam de ser assinalados; frases de familiaridade
  equivalentes deixam de aparecer em duplicado.

## v0.2.0 — 18/11/2026 — IA local verificada com o modelo real

Instalação do Ollama 0.40.16 e do `qwen2.5:7b`. Avaliação com 13–15 pedidos fixos através de
`scripts/evaluate_local_ai.py` (relatórios em [evaluations/](evaluations/README.md)).

### Iteração 5 — Prompts v1 com o modelo real
- **Testado:** todas as tarefas de IA sobre os dados de demonstração.
- **Aprendido:** tecnicamente tudo funcionou (13/13, JSON válido à primeira), mas as respostas inventavam o nome
  do remetente («Sou a Ana»), ofertas («diagnóstico gratuito») e um cliente («LogisticaSoluções»), publicavam
  objetivos comerciais internos, usavam «que mencionou» sem histórico e misturavam PT-BR e inglês. O assistente
  trocou a data de um seguimento.
- **Mudou (prompts v2):** regras de não inventar nomes nem ofertas em textos para clientes, informação interna
  nunca publicada, registo formal sem «tu/vós/você», necessidades tratadas como hipóteses, «Escrevo-lhe da
  <empresa>», data de hoje e itens «EM ATRASO» explícitos no assistente. Verificações novas: remetente inventado,
  ofertas não previstas, frases em inglês, mais expressões de falsa familiaridade e de PT-BR.

### Iteração 6 — Prompts v2
- **Aprendido:** mensagens e publicações ficaram honestas, mas o assistente afirmou «Nenhuma oportunidade está em
  atraso» (havia duas) e a estratégia passou a ter títulos genéricos («Pilar editorial 1»). Lição de produto:
  **factos operacionais não devem depender do modelo**.
- **Mudou (prompts v3 + salvaguardas):** o assistente guarda e mostra os dados exatos calculados pela aplicação
  junto da resposta e avisa quando a resposta os contradiz; temperatura 0,1. Títulos genéricos da estratégia são
  substituídos de forma determinística por um título derivado da descrição. Regras de saudação/assinatura,
  perspetiva do vendedor e proibição de Markdown; aviso de Markdown nas publicações. A verificação de ofertas deixou
  de se aplicar à estratégia (recomendar uma iniciativa gratuita é legítimo num documento interno).

### Iteração 7 — Prompts v3
- **Resultado:** assistente correto em 3/3 execuções; títulos específicos; mensagens com saudação, assinatura e
  necessidades como hipóteses; sem nomes ou ofertas inventados. Persistem termos de PT-BR na estratégia e Markdown
  nas publicações, assinalados pela aplicação.
- **Pormenores corrigidos no browser:** vírgula decimal no tempo de geração; próximos seguimentos ordenados por data.

## v0.3.0 — 18/11/2026 — Contas, perfil pessoal e LinkedIn

Pedido: página de entrada com contas; no primeiro acesso, perfil pessoal/empresa manual ou ligação ao LinkedIn;
a IA analisa o perfil e as publicações, sugere hashtags, cria publicações diárias/semanais e ajuda a encontrar
pessoas. Antes de implementar, verificou-se a documentação oficial do LinkedIn:

- **Possível e gratuito:** «Sign In with LinkedIn using OpenID Connect» (nome, email, foto) e «Share on LinkedIn»
  (publicar em nome do membro); exportação oficial dos dados e das estatísticas pelo próprio utilizador.
- **Não disponível:** estatísticas das publicações por API (só organizações aprovadas), pesquisa de pessoas e
  pedidos de ligação por API. Automatizar o LinkedIn viola o Contrato de Utilizador.
- **Decisão:** fase A (contas, perfil pessoal, importação dos ficheiros oficiais, análises) e fase B (login e
  publicação oficiais, opcionais). A rede é ordenada a partir das ligações exportadas; as pesquisas são apenas
  ligações para o utilizador abrir. O nome passou a «Growth Agent», porque o LinkedIn não permite o nome dele em
  aplicações de terceiros.

### Iteração 8 — Perfil pessoal com o modelo real
- **Testado:** mensagens e publicações com um perfil pessoal (profissional à procura de oportunidades).
- **Aprendido:** as regras escritas para empresas levavam o modelo a inventar uma empresa para a pessoa
  («Análise e Automatização», «empresa XYZ») e a deixar marcadores por preencher.
- **Mudou (prompts v4–v6):** regras de identidade separadas para empresa («Escrevo-lhe da <empresa>») e pessoa
  (primeira pessoa, sem empresa inventada), voz do perfil em todos os prompts e nova verificação de marcadores
  por preencher («[nome]», «XYZ»).

### Iteração 9 — Plano de publicações e estatísticas
- **Testado:** plano com a IA real sem estatísticas importadas e com poucas publicações.
- **Aprendido:** o modelo marcava temas com origem «dados» sem haver dados; um único post numa terça-feira
  bastava para a terça ser «o melhor dia».
- **Mudou:** a origem «dados» passa a «perfil» de forma determinística quando não há estatísticas; os melhores
  dias e hashtags exigem pelo menos 2 publicações, senão usa-se terça a quinta-feira e isso é dito na interface.

### Iteração 10 — Revisão no browser
- **Aprendido:** limpar o estado ao mudar de espaço ou repor dados terminava a sessão; cartões do arranque com
  altura fixa cortavam texto; o setor vinha preenchido com o primeiro da lista; rótulos e botões cortados.
- **Mudou:** `reset_page_state()` preserva a sessão; cartões com altura automática; setor vazio com indicação;
  rótulos mais curtos («Melhor publicação»).

### Iteração 11 — Avaliação v6 (perfil de empresa)
- **Resultado:** 15/15 tarefas, assistente 3/3 correto, sem remetentes inventados nem Markdown nas publicações.
  Persistem termos de PT-BR («planilhas», «engajamento») e uma oferta «gratuito» nas alternativas (assinalados).
- **Aprendido:** uma alternativa de mensagem afirma «algo que já resolvemos para a Transluz Logística» —
  experiência inventada com o próprio destinatário — e as verificações não a detetavam; outra mensagem apresenta
  necessidades importadas como certezas («entendo que enfrenta…»). Corrigido na iteração 12.

### Iteração 12 — Verificação de experiência não sustentada (19/11/2026)
- **Mudou:** nova verificação determinística em mensagens e publicações (não na estratégia, que pode recomendar
  «casos de sucesso»). Assinala trabalho anterior com o próprio destinatário («já resolvemos para a <empresa>»,
  «já trabalhámos juntos»), experiência com clientes nomeados que não constam dos dados («ajudámos a X»,
  «trabalhei na X» num perfil pessoal), empresas citadas como casos reais («a equipa da PME X…») e afirmações
  genéricas sem apoio nos dados («já ajudámos», «casos de sucesso», «clientes como»). O presente («Ajudamos PME
  a…», «Desenvolvemos software…») não é assinalado.
- **Testado:** as respostas reais dos relatórios v1–v6 com o contexto da demonstração: apanha exatamente os dois
  casos verdadeiros (v1 «PME LogisticaSoluções» e v6 «já resolvemos para a Transluz Logística») e nenhum outro.
  Nova avaliação com o modelo real (prompts v6): 15/15; revelou um falso positivo («apoiar a Empresa Teste de
  Injeção», o próprio destinatário), corrigido e coberto por teste.
- **Por fazer:** necessidades importadas apresentadas como certezas continuam sem verificação automática.

### Iteração 13 — Configuração da app LinkedIn real (19/11/2026)
- **Testado:** credenciais reais da aplicação LinkedIn no `.env`.
- **Aprendido:** a página de entrada não mostrava «Entrar com LinkedIn», porque o `.env` só era lido depois de
  iniciar sessão; os testes de interface liam o `.env` real (e, com ele, as credenciais do utilizador).
- **Mudou:** `LinkedInSettings.from_env()` lê o `.env`; `GROWTH_AGENT_ENV_FILE` permite indicar outro ficheiro e
  os testes apontam sempre para um ficheiro inexistente, sem variáveis do LinkedIn.
- **Resultado:** o portal aceitou `http://localhost:8501/` e «Entrar com LinkedIn» funcionou à primeira com o
  LinkedIn real. Publicar ainda por testar.

## v0.4.0 — 22/11/2026 — Claude opcional, média, publicação a partir de tudo e agente

Pedido: publicar no LinkedIn depois de gerar uma estratégia, plano, publicação ou análise; análise e geração com base
no LinkedIn do utilizador; o Claude como «cérebro» que conversa com a pessoa; publicações com imagem, vídeo e
sondagens. Decisões tomadas com o utilizador: **Claude opcional** (pago, com a chave dele; Ollama e demonstração
continuam), **gráficos desenhados pela aplicação** (sem IA de imagem pesada) e **vídeo carregado pelo utilizador**.
Verificado na documentação do LinkedIn: imagem e vídeo pelo Share on LinkedIn; documentos e sondagens pela Posts API
(`/rest`, versão 202611), sem garantia de acesso self-serve; ler as publicações do membro exige `r_member_social`
(restrita), por isso a análise continua a usar a exportação oficial.

### Iteração 14 — Esquema do Claude
- **Testado:** adaptação dos esquemas Pydantic ao subconjunto aceite pelas saídas estruturadas do Claude.
- **Aprendido:** o filtro que retira `title` (palavra-chave de esquema) apagava também os **campos** chamados
  «title» — o Claude nunca os devolveria e a validação falharia.
- **Mudou:** os nomes em `properties`/`$defs` deixaram de ser filtrados; teste com o esquema aninhado do agente.

### Iteração 15 — Agente com o modelo local (ver evaluations/qwen2.5_7b_2026-11-22_agent-v2.md)
- **Aprendido (agent-v1):** com um pedido completo, o qwen2.5:7b respondia «posso mostrar-lhe?» sem proposta; com
  agent-v2 passou a propor, mas raramente preenchia carrosséis e sondagens (opções escritas no texto).
- **Mudou:** prompt agent-v2 e complemento determinístico da média pedida com os prompts dedicados: 9/9 pedidos
  explícitos com a média certa. Persistem Markdown e listas numeradas em alguns textos (assinalados).

### Iteração 16 — Verificação no modelo real
- **Resultado:** avaliação completa 20/20 (incluindo gráfico, carrossel, sondagem e agente); a verificação de
  experiência não sustentada apanhou um «já resolvemos» real numa alternativa de mensagem.

## Próximas iterações (planeadas)

- Testar publicação com imagem, vídeo, documento e sondagem no LinkedIn real.
- Testar o modo Claude com uma chave real e comparar a qualidade com o qwen2.5:7b (mesmo conjunto de pedidos).

- Testar o login e a publicação com uma aplicação real no LinkedIn Developer Portal.
- Testar a importação com um ZIP e um XLSX reais do LinkedIn.
- Teste de usabilidade com 2–3 pessoas (USABILITY_TEST.md) e registo dos resultados aqui.
- Comparação de modelos locais em PT-PT.
