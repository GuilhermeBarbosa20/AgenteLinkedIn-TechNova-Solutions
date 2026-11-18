"""Integração com o LinkedIn apenas por vias oficiais e autorizadas.

* ``export_import``: leitura dos ficheiros que o próprio utilizador descarrega do LinkedIn
  («Obter uma cópia dos seus dados» e a exportação das estatísticas das suas publicações).
* ``oauth``: «Entrar com LinkedIn» (OpenID Connect) — produto de acesso livre do LinkedIn.
* ``publisher``: publicação de um texto no perfil do utilizador, com a permissão ``w_member_social``
  (produto «Share on LinkedIn»), sempre por ação explícita do utilizador.

Não há scraping, pesquisa automática de pessoas, pedidos de ligação nem envio de mensagens.
"""
