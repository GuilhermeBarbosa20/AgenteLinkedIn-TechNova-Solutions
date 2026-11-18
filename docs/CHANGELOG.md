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

## Próximas iterações (planeadas)

- Teste de usabilidade com 2–3 pessoas (USABILITY_TEST.md) e registo dos resultados aqui.
- Comparação de modelos locais em PT-PT.
