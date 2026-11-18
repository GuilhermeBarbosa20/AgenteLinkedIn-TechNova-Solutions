# Dados de demonstração

Todos os ficheiros desta pasta contêm **dados fictícios**, criados para demonstrar a aplicação.
Empresas, contactos e websites não existem: os websites usam o domínio reservado `.example`.

| Ficheiro | Para que serve |
|---|---|
| `potenciais_clientes_demo.csv` | 8 empresas válidas para importar ao vivo (UTF-8 com BOM, separador `;`). |
| `potenciais_clientes_com_erros.csv` | Erros propositados para demonstrar a validação (Windows-1252, separador `;`): nome em falta, website inválido, duplicados, linha vazia, coluna de email ignorada por privacidade, coluna desconhecida e um texto com instruções maliciosas tratado como dados. |

Para voltar a gerar os ficheiros: `python scripts/build_demo_csv.py`.
