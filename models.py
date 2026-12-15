import os
from datetime import datetime
from decimal import Decimal

import bcrypt
from bson import ObjectId
from bson.decimal128 import Decimal128
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

_client = None
_client_uri = None


class MongoConfigurationError(RuntimeError):
    pass


def get_database():
    global _client, _client_uri

    uri = os.environ.get("MONGO_URI", "").strip()
    if not uri or "<" in uri or ">" in uri:
        raise MongoConfigurationError(
            "Configure uma URI MongoDB válida na variável MONGO_URI."
        )

    if _client is None or _client_uri != uri:
        if _client is not None:
            _client.close()
        _client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        _client_uri = uri

    database_name = os.environ.get("MONGO_DB_NAME", "livraria").strip()
    if not database_name:
        raise MongoConfigurationError("MONGO_DB_NAME não pode ficar vazio.")
    return _client[database_name]


def _collection(name):
    return get_database()[name]


def _to_object_id(value):
    if isinstance(value, ObjectId):
        return value
    if not ObjectId.is_valid(value):
        return None
    return ObjectId(value)


def _to_decimal128(value):
    if isinstance(value, Decimal128):
        return value
    return Decimal128(Decimal(str(value)))


class Livro:
    def __init__(
        self,
        titulo,
        preco,
        categoria,
        tags,
        autores,
        mais_recente_edicao,
        numero_autores,
        data_publicacao,
        editora,
        descricao,
        isbn,
        estoque,
        imagem_capa,
    ):
        self.titulo = titulo
        self.preco = preco
        self.categoria = categoria
        self.tags = tags
        self.autores = autores
        self.mais_recente_edicao = mais_recente_edicao
        self.numero_autores = numero_autores
        self.data_publicacao = data_publicacao
        self.editora = editora
        self.descricao = descricao
        self.isbn = isbn
        self.estoque = estoque
        self.imagem_capa = imagem_capa

    def salvar(self):
        documento = {
            "titulo": self.titulo,
            "preco": _to_decimal128(self.preco),
            "categoria": self.categoria,
            "tags": self.tags,
            "autores": self.autores,
            "mais_recente_edicao": self.mais_recente_edicao,
            "data_publicacao": self.data_publicacao,
            "editora": self.editora,
            "descricao": self.descricao,
            "isbn": self.isbn,
            "estoque": self.estoque,
            "imagem_capa": self.imagem_capa,
        }
        return _collection("livros").insert_one(documento).inserted_id

    @staticmethod
    def buscar_por_id(id_livro):
        object_id = _to_object_id(id_livro)
        if object_id is None:
            return None
        return _collection("livros").find_one({"_id": object_id})

    @staticmethod
    def buscar_todos():
        return list(_collection("livros").find({}).sort("titulo", 1))

    @staticmethod
    def buscar_livros(filtros=None, pagina=1, por_pagina=12):
        if not isinstance(pagina, int) or pagina < 1:
            raise ValueError("A página deve ser um inteiro maior ou igual a 1.")
        if not isinstance(por_pagina, int) or not 1 <= por_pagina <= 100:
            raise ValueError("por_pagina deve ser um inteiro entre 1 e 100.")

        consulta = filtros or {}
        colecao = _collection("livros")
        inicio = (pagina - 1) * por_pagina
        resultado = list(
            colecao.find(consulta)
            .sort("titulo", 1)
            .skip(inicio)
            .limit(por_pagina)
        )
        return resultado, colecao.count_documents(consulta)

    @staticmethod
    def categorias_disponiveis():
        return sorted(
            categoria
            for categoria in _collection("livros").distinct("categoria")
            if isinstance(categoria, str) and categoria
        )

    @staticmethod
    def tags_disponiveis():
        return sorted(
            tag
            for tag in _collection("livros").distinct("tags")
            if isinstance(tag, str) and tag
        )


class Usuario:
    def __init__(self, nome, email, senha):
        self.nome = nome
        self.email = email
        self.senha = senha

    def salvar(self):
        hashed_password = bcrypt.hashpw(
            self.senha.encode("utf-8"), bcrypt.gensalt()
        ).decode("utf-8")
        return _collection("usuarios").insert_one(
            {
                "nome": self.nome,
                "email": self.email.strip().lower(),
                "senha": hashed_password,
            }
        ).inserted_id

    @staticmethod
    def buscar_por_email(email):
        return _collection("usuarios").find_one(
            {"email": {"$eq": email.strip().lower()}}
        )

    @staticmethod
    def buscar_por_id(id_usuario):
        object_id = _to_object_id(id_usuario)
        if object_id is None:
            return None
        return _collection("usuarios").find_one({"_id": object_id})


class Pedido:
    def __init__(self, id_usuario, livros, data, total, status="pendente"):
        self.id_usuario = id_usuario
        self.livros = livros
        self.data = data
        self.total = total
        self.status = status

    def salvar(self):
        usuario_id = _to_object_id(self.id_usuario)
        if usuario_id is None:
            raise ValueError("O ID do usuário não é válido.")
        return _collection("pedidos").insert_one(
            {
                "id_usuario": usuario_id,
                "livros": self.livros,
                "data": self.data or datetime.utcnow(),
                "total": _to_decimal128(self.total),
                "status": self.status,
            }
        ).inserted_id

    @staticmethod
    def buscar_por_usuario(id_usuario):
        usuario_id = _to_object_id(id_usuario)
        if usuario_id is None:
            return []
        return list(_collection("pedidos").find({"id_usuario": usuario_id}))

    @staticmethod
    def buscar_por_id(id_pedido):
        pedido_id = _to_object_id(id_pedido)
        if pedido_id is None:
            return None
        return _collection("pedidos").find_one({"_id": pedido_id})
