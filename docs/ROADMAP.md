# Roadmap — Growth Agent

## Fase 1 — MVP local (concluída)

Aplicação e IA locais; perfil, estratégia, conteúdos, calendário; prospeção por CSV com Lead Scoring explicável;
mensagens com aprovação humana; CRM; dashboard; assistente; modo de demonstração; IA local verificada com
`qwen2.5:7b` em três iterações de prompts.

## Fase 1b — Contas, perfil pessoal e LinkedIn oficial (concluída localmente)

Contas locais com dados separados; perfil pessoal ou de empresa; importação dos ficheiros oficiais do LinkedIn;
plano de publicações, desempenho, hashtags e rede; Entrar com LinkedIn e Publicar (APIs oficiais gratuitas,
opcionais; login verificado com o LinkedIn real, publicação por testar); 294 testes automáticos.

## Fase 1c — Agente, média e Claude opcional (concluída localmente)

Agente de conversa que propõe publicações; gráficos e carrosséis desenhados pela aplicação; imagem e vídeo próprios;
sondagens; publicação com média a partir do criador, do calendário e do agente; Claude como fornecedor opcional e
pago; 336 testes automáticos.

## Fase 2 — Validação com utilizadores (próximos 1–2 meses)

- 5 a 8 entrevistas com responsáveis comerciais de PME B2B (guião em [USABILITY_TEST.md](USABILITY_TEST.md)).
- Testes de usabilidade das 5 tarefas principais; medir tempo e erros por tarefa.
- Métricas de utilização locais e anónimas (com consentimento): tarefas concluídas, avaliações 👍/👎, falhas da IA.
- Ajustes prováveis: pesos do Lead Scoring por setor, novos tipos de publicação, modelos de mensagem da empresa.
- Comparar modelos locais em PT-PT com um conjunto fixo de pedidos (qualidade, velocidade, licença).

## Fase 3 — Produto empresarial

- Autenticação de servidor (sessões persistentes, recuperação de palavra-passe, 2FA) e contas de empresa com
  vários utilizadores; separação de dados por organização.
- Perfis e permissões (comercial, marketing, gestor).
- Base de dados de servidor (PostgreSQL) e migrações com Alembic.
- Infraestrutura de produção, monitorização, cópias de segurança e registo de auditoria.
- Fornecedor de IA configurável (local ou cloud, com acordo de tratamento de dados), sem mudar as páginas
  graças à interface `AIProvider`.
- Avaliação de conformidade RGPD com apoio jurídico (base legal, retenção, direitos dos titulares).

## Fase 4 — SaaS comercial

- Subscrições e faturação.
- Integrações **autorizadas**: estatísticas e páginas de empresa do LinkedIn só através dos programas oficiais
  (Community Management API, sujeita a aprovação), CRM existentes (HubSpot, Pipedrive), calendários, email.
- Gestão de equipas, metas e relatórios avançados.
- Escalabilidade e multi-região.

## Hipóteses de modelo de negócio (a validar, sem números de mercado)

| Hipótese | Como validar |
|---|---|
| PME pagam por poupar tempo na criação de conteúdos e na prospeção | Entrevistas + teste de disposição a pagar |
| Plano por utilizador com limite de gerações de IA | Protótipo de página de preços; observação de uso |
| Serviço de configuração inicial (perfil, ICP, modelos) como fonte de receita | Pilotos pagos com 2–3 empresas |
| Versão local/privada é um diferenciador para setores sensíveis | Entrevistas em saúde, finanças e indústria |

## Riscos e dependências

| Risco | Impacto | Mitigação |
|---|---|---|
| Alterações nos termos/APIs do LinkedIn | Integrações futuras | Produto útil sem integração; só APIs oficiais |
| Qualidade dos modelos locais em PT-PT | Experiência | Avaliação contínua; fornecedor configurável |
| Custos de IA na cloud | Margem | Limites por plano; modelos locais como opção |
| Regulamentação (RGPD, IA) | Conformidade | Minimização de dados, aprovação humana, registo |
| Dependência do Streamlit para um SaaS | Escala/UX | Serviços já separados da interface: migração para API + frontend possível |
