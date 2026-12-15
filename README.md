# Livraria Online com MongoDB

Aplicação de catálogo de livros feita com Flask, Jinja e PyMongo. Os filtros são
montados no servidor e executados na coleção `livros` do MongoDB; não há dados de
catálogo mantidos em arrays no frontend.

## Requisitos

- Python 3.10 ou superior
- MongoDB local ou uma instância MongoDB Atlas

## Instalação no Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Se `.env` já existir, não o sobrescreva: edite nele a URI e a chave secreta.
Exemplo para MongoDB local:

```dotenv
MONGO_URI=mongodb://localhost:27017
MONGO_DB_NAME=livraria
SECRET_KEY=gere-uma-chave-secreta-unica
```

Gere uma chave de sessão com:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Para Atlas, use a URI fornecida em **Connect > Connect your application** e
substitua usuário, senha e host. Se a senha tiver caracteres especiais, use a
codificação URL adequada. Nunca compartilhe ou versione o arquivo `.env`.

## Carregar dados e iniciar

O script atualiza os livros de exemplo por `id` usando `update_one` com
`upsert=True`. Ele não apaga coleções nem documentos de outros IDs.

```powershell
python banco/teste_conexao.py
python banco/popula_banco.py
python app.py
```

Abra <http://127.0.0.1:5000>. A base de exemplo cobre diferentes categorias,
preços, tags, documentos com e sem `mais_recente_edicao` e arrays `autores` com
um, dois e três elementos.

## Filtros do catálogo

Os parâmetros recebidos são validados e convertidos para uma consulta permitida;
o cliente não pode enviar objetos MongoDB arbitrários.

| Filtro | Campo | Operador MongoDB |
| --- | --- | --- |
| Título exato | `titulo` | `$eq` |
| Comparação de preço | `preco` | `$gt`, `$gte`, `$lt` ou `$lte` |
| Incluir/excluir categorias | `categoria` | `$in` ou `$nin` |
| Campo de edição presente/ausente | `mais_recente_edicao` | `$exists` |
| Todas as tags selecionadas | `tags` | `$all` |
| Quantidade exata de autores | `autores` | `$size` |

O campo `mais_recente_edicao` já existe no conjunto de dados original. O script
de carga deixa esse campo ausente em alguns livros de exemplo para permitir
testar os dois casos de `$exists`. O campo `autores` é armazenado como array.

## Testes

```powershell
python -m unittest discover -s tests -v
```

Os testes verificam os operadores gerados para cada filtro, sua combinação e a
passagem da consulta pela rota do catálogo. Para testar com o MongoDB real,
configure `.env`, execute `python banco/teste_conexao.py` e carregue os exemplos.
