# Ligar o LinkedIn (Entrar com LinkedIn e Publicar)

Esta configuração é **opcional**. Sem ela, a aplicação funciona com contas por email e importa os dados do
LinkedIn por ficheiro. Com ela, passas a poder:

- **Entrar com LinkedIn** (login oficial: nome, email e foto);
- **Publicar no LinkedIn** com um clique a partir do criador de conteúdos, do calendário ou do agente, com texto,
  imagem (gráfico gerado ou tua), vídeo teu, documento PDF (carrossel) ou sondagem.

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

**Verificado a 19/11/2026:** o portal aceitou `http://localhost:8501/` e «Entrar com LinkedIn» funcionou com uma
aplicação real (conta criada, `state` usado uma única vez, nenhum token gravado em disco). A publicação ainda não
foi testada com o LinkedIn real.

## Se o portal não aceitar `http://localhost`

A documentação do LinkedIn mostra endereços de retorno em HTTPS. Se o portal recusar `http://localhost:8501/`:

1. Gera um certificado local (por exemplo, com `mkcert localhost`).
2. Arranca o Streamlit com HTTPS:
   `streamlit run app.py --server.sslCertFile localhost.pem --server.sslKeyFile localhost-key.pem`
3. Usa `https://localhost:8501/` no portal e em `LINKEDIN_REDIRECT_URI`.

Este passo (HTTPS) não foi necessário nem testado neste projeto.

## Tipos de publicação e API usada

| Tipo | API | Estado |
|---|---|---|
| Texto | `POST /v2/ugcPosts` (Share on LinkedIn) | Documentado para o produto que tens |
| Imagem (gráfico gerado ou tua) | `POST /v2/assets?action=registerUpload` + envio + `ugcPosts` (`IMAGE`) | Documentado para o produto que tens |
| Vídeo (MP4 teu, até 200 MB na aplicação) | Igual, com a receita `feedshare-video` (`VIDEO`) | Documentado para o produto que tens |
| Documento PDF (carrossel) | `POST /rest/documents?action=initializeUpload` + envio + `POST /rest/posts` | A documentação lista `w_member_social`, mas não diz se o produto self-serve basta |
| Sondagem | `POST /rest/posts` com `content.poll` (2–4 opções, até 30 caracteres; pergunta até 140) | Idem |

As chamadas `/rest` usam o cabeçalho `Linkedin-Version` (por defeito `202611`; muda-o em `LINKEDIN_API_VERSION` no
`.env` — cada versão é suportada pelo LinkedIn durante pelo menos um ano). Se o LinkedIn recusar documentos ou
sondagens (403), publica como imagem ou só texto; o carrossel em PDF também pode ser descarregado e publicado à mão.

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
- Documentos e sondagens ainda não foram testados com o LinkedIn real (só com respostas simuladas).
- Os vídeos são enviados num único pedido; ficheiros muito grandes podem falhar (limite de 200 MB na aplicação).
