# Guião da demonstração (7 minutos)

**História:** «A TechNova Solutions, uma consultora tecnológica (fictícia), quer conquistar PME industriais das
regiões Norte e Centro este trimestre. Vou mostrar como o produto a leva do perfil à oportunidade ganha.»

## Antes de começar (lista de verificação)

- [ ] `python scripts/check_environment.py` → «pronto para apresentar».
- [ ] Entrar com uma conta de apresentação (ou criar uma e escolher «Explorar a demonstração» no arranque).
- [ ] Repor a demonstração (Definições → Dados → Repor dados de demonstração).
- [ ] **Não recarregar a página** durante a apresentação: termina a sessão (é preciso entrar de novo).
- [ ] Se usares IA local: confirmar que o Ollama está a correr (ícone na barra de tarefas) e, 2 minutos antes,
      Definições → IA → **Pré-carregar o modelo** e **Testar ligação** (sem isto, a primeira resposta demora ~1 min).
- [ ] Com IA local, evitar gerar a estratégia ao vivo (~30 s): mostrar a versão já guardada e gerar uma publicação
      (5–10 s) ou uma mensagem (2–5 s).
- [ ] Testar com a rede desligada (a aplicação não precisa de Internet).
- [ ] Desligar notificações; zoom do browser a 100%; janela em ecrã inteiro.
- [ ] Ter capturas de ecrã ou um vídeo de 2 minutos do percurso, como último recurso.

## Blocos e tempos

| Tempo | Bloco | O que mostrar | Frase-chave | Competência |
|---|---|---|---|---|
| 0:00–0:45 | Problema | Slide/fala | «As PME sabem que o LinkedIn importa, mas publicam sem estratégia, prospetam sem critério e perdem seguimentos.» | Product Thinking |
| 0:45–1:15 | Solução | Página de entrada (já com sessão) → Dashboard | «Um percurso único, do perfil à oportunidade, com IA local e regras transparentes. Tudo o que vêem é calculado a partir de dados guardados.» | Product Thinking |
| 1:15–1:45 | Perfil | Perfil empresarial | «O perfil é preenchido uma vez e alimenta tudo: os prompts da IA e os critérios do cliente ideal.» | UX Thinking |
| 1:45–2:30 | Estratégia | Estratégia IA | «Repararem nas etiquetas: separo factos do perfil de recomendações da IA, e a IA declara o que não sabe.» | Technical Execution |
| 2:30–3:30 | Publicação | Criador → tema sugerido → Gerar → Aplicar «Melhorar CTA» → Enviar para o calendário | «A IA escreve, mas há verificações automáticas: números não fornecidos, termos do Brasil, hashtags a mais. E a publicação entra "Em revisão": é sempre um humano que aprova.» | UX + Technical |
| 3:30–4:30 | Prospeção | Importar CSV → ficheiro com erros → pré-visualização → importar; abrir uma empresa | «Ficheiro do Excel português, com erros propositados. Vejo-os por linha antes de gravar. A pontuação é determinística e explicada critério a critério — e este texto malicioso a pedir 100 pontos ficou com 45.» | Technical + Business |
| 4:30–5:30 | Mensagem | Preparar mensagem → Gerar → Guardar → Aprovar (confirmação) → Registar envio manual | «A aplicação nunca envia nada. Só depois de aprovar posso copiar; ao registar o envio, o CRM atualiza-se sozinho.» | Business Thinking |
| 5:30–6:00 | CRM e dashboard | Kanban (mover fase), seguimentos em atraso; Dashboard | «O comercial sabe o que fazer a seguir. As métricas têm definições formais e testadas.» | Business Thinking |
| 6:00–6:40 | Análise LinkedIn | Desempenho (melhores publicações, dia da semana) → Plano → Gerar plano → Rede | «Os dados vêm do ficheiro oficial que o próprio utilizador exporta. A aplicação calcula os melhores dias e hashtags — com pelo menos duas publicações, senão diz que não sabe — e a IA só propõe temas. Na rede, ordeno as ligações que já existem; não recolho perfis de ninguém.» | Product + Technical |
| 6:40–7:00 | Limitações e roadmap | Definições → Privacidade; ROADMAP.md | «IA local, contas locais e LinkedIn só por vias oficiais. Próximo passo: validar com 5 a 8 utilizadores e testar a publicação com uma aplicação LinkedIn real.» | Iteration |

## Plano B

- **Ollama falha ao vivo:** «Vou mudar para o modo de demonstração — as respostas passam a ser predefinidas e a
  interface identifica-as como tal.» (Definições → IA → Demonstração.) Isto mostra o tratamento de erros.
- **A aplicação não arranca:** usar o vídeo/capturas; explicar a arquitetura com o ARCHITECTURE.md.
- **Algo correu mal nos dados:** Definições → Dados → Repor dados de demonstração (5 segundos).

## Perguntas prováveis e respostas curtas

1. **Porquê Streamlit?** Velocidade para validar o produto numa só linguagem. A lógica está em serviços
   independentes da interface, por isso migrar para API + frontend não obriga a reescrever as regras.
2. **Como escalaria?** As contas já existem localmente (dados separados por conta). Fase 3: autenticação de
   servidor, PostgreSQL, Alembic e infraestrutura gerida; a interface
   `AIProvider` permite trocar de modelo sem mexer nas páginas.
3. **Quanto custaria a IA em produção?** Depende do modelo e do volume; por isso o produto regista cada
   geração (tarefa, duração, sucesso) — é a base para estimar custos e definir limites por plano.
4. **E o RGPD?** Minimização (colunas pessoais ignoradas), dados locais, exportação e eliminação, aprovação
   humana. Mas não afirmo conformidade: isso exige base legal e avaliação jurídica.
5. **Porque não automatizar o envio no LinkedIn?** Violaria o Contrato de Utilizador e põe em risco a conta do
   cliente. O valor está em preparar melhor, não em enviar mais. A única escrita no LinkedIn é publicar no
   próprio perfil, pela API oficial, quando o utilizador carrega em «Publicar» e confirma.
6. **Como garantes que a IA não inventa?** Regras nos prompts, dados delimitados, validação por esquema,
   verificações determinísticas e aprovação humana. A pontuação nem passa pela IA.
7. **Como validarias com clientes?** Guião de usabilidade com 5 tarefas, entrevistas e métricas de uso
   (USABILITY_TEST.md e ROADMAP.md, fase 2).
8. **Como monetizarias?** Hipóteses a validar: plano por utilizador com limite de gerações e serviço de
   configuração inicial; a versão local é um diferenciador para setores sensíveis.
9. **O que farias diferente com mais tempo?** Streaming de respostas, avaliação sistemática de modelos em PT-PT e
   testes com utilizadores reais antes de qualquer nova funcionalidade.
10. **Como testaste?** 286 testes automáticos (unitários, integração e interface) que não dependem do Ollama, um
    teste com o modelo real e um script de avaliação com pedidos fixos. A avaliação revelou que o modelo inventava
    nomes de remetentes e ofertas e que o assistente chegou a negar seguimentos em atraso; corrigi em três
    iterações de prompts e passei os factos para a aplicação (docs/evaluations/).
11. **Porque não confiar na IA para dizer o que está em atraso?** Porque um modelo pequeno pode errar factos.
    O assistente mostra sempre os dados exatos calculados pela aplicação e avisa se a resposta os contradiz.
12. **Porque é que as estatísticas vêm por ficheiro e não pela API?** Verifiquei a documentação oficial: a
    permissão de estatísticas das publicações só é dada a organizações aprovadas pelo LinkedIn. A exportação
    oficial dá os mesmos números ao próprio utilizador, sem custos nem riscos para a conta.
13. **O login com LinkedIn funciona?** Está implementado segundo a documentação (OpenID Connect) e testado com
    respostas simuladas; para o usar é preciso criar uma aplicação gratuita no LinkedIn Developer Portal. Não o
    apresento como testado com o LinkedIn real.
