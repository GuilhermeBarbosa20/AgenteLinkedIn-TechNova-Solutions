# Ligar o LinkedIn (Entrar com LinkedIn e Publicar)

Esta configuração é **opcional**. Sem ela, a aplicação funciona com contas por email e importa os dados do
LinkedIn por ficheiro. Com ela, passas a poder:

- **Entrar com LinkedIn** (login oficial: nome, email e foto);
- **Publicar no LinkedIn** com um clique as publicações que aprovaste no calendário.

Tudo usa apenas produtos de acesso livre do LinkedIn, sem custos: «Sign In with LinkedIn using OpenID Connect»
e «Share on LinkedIn». Verificado na documentação oficial a 18/11/2026.

## Passos (cerca de 10 minutos)

1. Entra em <https://www.linkedin.com/developers/apps> com a tua conta LinkedIn e carrega em **Create app**.
2. Preenche:
   - **App name:** um nome **sem a palavra "LinkedIn"** (o LinkedIn não aceita o nome nem o logótipo dele em
     aplicações de terceiros). Exemplo: «Growth Agent (protótipo)».
   - **LinkedIn Page:** o portal pede uma Página LinkedIn associada. Podes criar uma página gratuita para o
     projeto, se ainda não tiveres.
   - Logótipo e aceitação dos termos de API.
3. No separador **Products**, acrescenta:
   - **Sign In with LinkedIn using OpenID Connect** (dá as permissões `openid`, `profile`, `email`);
   - **Share on LinkedIn** (dá a permissão `w_member_social`, para publicar).
4. No separador **Auth**:
   - Em **Authorized redirect URLs**, acrescenta exatamente `http://localhost:8501/` (com a barra final).
   - Copia o **Client ID** e o **Client Secret** (guarda o segredo só para ti: nunca o partilhes nem o coloques
     no Git).
5. Na pasta do projeto, copia `.env.example` para `.env` e preenche:
   ```
   LINKEDIN_CLIENT_ID=<o teu Client ID>
   LINKEDIN_CLIENT_SECRET=<o teu Client Secret>
   LINKEDIN_REDIRECT_URI=http://localhost:8501/
   ```
6. Reinicia a aplicação e confirma com `python scripts/check_environment.py` (deve dizer «LinkedIn: configurado»).
7. Na aplicação: **Entrar com LinkedIn** na página inicial, ou, numa conta já existente,
   **Definições → Conta → Ligar o LinkedIn**.

## Se o portal não aceitar `http://localhost`

A documentação do LinkedIn mostra endereços de retorno em HTTPS. Se o portal recusar `http://localhost:8501/`:

1. Gera um certificado local (por exemplo, com `mkcert localhost`).
2. Arranca o Streamlit com HTTPS:
   `streamlit run app.py --server.sslCertFile localhost.pem --server.sslKeyFile localhost-key.pem`
3. Usa `https://localhost:8501/` no portal e em `LINKEDIN_REDIRECT_URI`.

Este passo não foi testado neste projeto: a integração foi verificada com respostas simuladas (ver
docs/TESTING.md), porque requer credenciais reais do LinkedIn.

## O que a aplicação faz com o LinkedIn — e o que não faz

| Faz | Não faz |
|---|---|
| Login com o teu nome, email e foto | Ver ou recolher perfis de outras pessoas |
| Publicar texto no teu perfil, só quando carregas em «Publicar» e confirmas | Publicar automaticamente ou agendado sem ti |
| Associar o login à tua conta da aplicação | Pesquisar pessoas, enviar pedidos de ligação ou mensagens |
| Guardar o token **apenas na memória da sessão** (nunca em disco) | Ler as estatísticas das tuas publicações por API* |

\* A permissão de estatísticas (`r_member_postAnalytics`) só é concedida pelo LinkedIn a organizações registadas
com uso comercial. Por isso, as estatísticas entram por ficheiro (Perfil → Análises → Exportar).

## Limitações conhecidas

- O token do LinkedIn dura 60 dias, mas a aplicação só o guarda durante a sessão: ao entrares de novo, liga outra
  vez o LinkedIn para publicar (a autorização é imediata se já a tiveres dado).
- Limite do LinkedIn: 150 pedidos de publicação por membro por dia.
- Publicação apenas de texto (sem imagens nem vídeos nesta versão).
