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

## Próximas iterações (planeadas)

- Teste de usabilidade com 2–3 pessoas (USABILITY_TEST.md) e registo dos resultados aqui.
- Comparação de modelos locais em PT-PT.
