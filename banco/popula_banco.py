import json
import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from bson.decimal128 import Decimal128
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()


def parse_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d")
    except (TypeError, ValueError):
        return None


def carregar_livros():
    uri = os.environ.get("MONGO_URI", "").strip()
    if not uri or "<" in uri or ">" in uri:
        raise ValueError("Configure uma URI MongoDB válida em MONGO_URI.")

    database_name = os.environ.get("MONGO_DB_NAME", "livraria").strip()
    if not database_name:
        raise ValueError("MONGO_DB_NAME não pode ficar vazio.")

    json_path = Path(__file__).resolve().parent / "livros.json"
    with json_path.open("r", encoding="utf-8") as file:
        livros = json.load(file)

    with MongoClient(uri, serverSelectionTimeoutMS=5000) as client:
        client.admin.command("ping")
        collection = client[database_name].livros
        for livro in livros:
            documento = {
                "id": livro["id"],
                "titulo": livro["titulo"],
                "preco": Decimal128(Decimal(str(livro["preco"]))),
                "categoria": livro["categoria"],
                "tags": livro["tags"],
                "autores": livro["autores"],
                "data_publicacao": parse_date(livro.get("data_publicacao")),
                "editora": livro["editora"],
                "descricao": livro["descricao"],
                "isbn": livro["isbn"],
                "estoque": livro["estoque"],
            }
            if "mais_recente_edicao" in livro:
                documento["mais_recente_edicao"] = livro["mais_recente_edicao"]

            atualizacao = {"$set": documento}
            if "mais_recente_edicao" not in livro:
                atualizacao["$unset"] = {"mais_recente_edicao": ""}

            collection.update_one(
                {"id": livro["id"]},
                atualizacao,
                upsert=True,
            )

    print(f"{len(livros)} livros carregados sem apagar documentos existentes.")


if __name__ == "__main__":
    carregar_livros()
