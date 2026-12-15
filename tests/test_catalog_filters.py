import unittest
from decimal import Decimal
from unittest.mock import patch

from bson.decimal128 import Decimal128
from werkzeug.datastructures import MultiDict

from models import MongoConfigurationError
from routes import app, montar_filtros


CATEGORIAS = ["Ficção Científica", "Literatura Clássica", "Romance", "Terror"]
TAGS = ["aventura", "clássico universal", "fantasia", "romance"]


class CursorFalso:
    def sort(self, campo, direcao):
        return self

    def skip(self, quantidade):
        return self

    def limit(self, quantidade):
        return self

    def __iter__(self):
        return iter([])


class ColecaoFalsa:
    def __init__(self):
        self.filtro_busca = None
        self.filtro_contagem = None
        self.total = 0

    def distinct(self, campo):
        if campo == "categoria":
            return CATEGORIAS
        return TAGS

    def find(self, filtros):
        self.filtro_busca = filtros
        return CursorFalso()

    def count_documents(self, filtros):
        self.filtro_contagem = filtros
        return self.total


class MontarFiltrosTests(unittest.TestCase):
    def test_titulo_usa_igualdade_exata(self):
        filtros = montar_filtros(
            MultiDict([("nome", "Odisseia")]), CATEGORIAS, TAGS
        )
        self.assertEqual(filtros, {"titulo": {"$eq": "Odisseia"}})

    def test_preco_usa_comparador_selecionado(self):
        for comparador, operador in (
            ("gt", "$gt"),
            ("gte", "$gte"),
            ("lt", "$lt"),
            ("lte", "$lte"),
        ):
            with self.subTest(comparador=comparador):
                argumentos = MultiDict(
                    [
                        ("usar_preco", "1"),
                        ("preco", "79.90"),
                        ("comparacao", comparador),
                    ]
                )
                filtros = montar_filtros(argumentos, CATEGORIAS, TAGS)
                self.assertEqual(
                    filtros["preco"], {operador: Decimal128(Decimal("79.90"))}
                )

    def test_categoria_in_e_nin(self):
        for tipo, operador in (("in", "$in"), ("nin", "$nin")):
            with self.subTest(tipo=tipo):
                argumentos = MultiDict(
                    [
                        ("categorias", "Romance"),
                        ("categorias", "Terror"),
                        ("categoria_tipo", tipo),
                    ]
                )
                filtros = montar_filtros(argumentos, CATEGORIAS, TAGS)
                self.assertEqual(
                    filtros["categoria"],
                    {operador: ["Romance", "Terror"]},
                )

    def test_edicao_usa_exists_para_presente_e_ausente(self):
        for valor, existe in (("1", True), ("0", False)):
            with self.subTest(valor=valor):
                filtros = montar_filtros(
                    MultiDict([("mais_recente", valor)]), CATEGORIAS, TAGS
                )
                self.assertEqual(
                    filtros["mais_recente_edicao"], {"$exists": existe}
                )

    def test_tags_usam_all_e_autores_usam_size(self):
        argumentos = MultiDict(
            [
                ("tags", "aventura"),
                ("tags", "clássico universal"),
                ("num_autores", "2"),
            ]
        )
        filtros = montar_filtros(argumentos, CATEGORIAS, TAGS)
        self.assertEqual(
            filtros,
            {
                "tags": {"$all": ["aventura", "clássico universal"]},
                "autores": {"$size": 2},
            },
        )

    def test_filtros_podem_ser_combinados(self):
        argumentos = MultiDict(
            [
                ("nome", "Odisseia"),
                ("usar_preco", "1"),
                ("preco", "100"),
                ("comparacao", "lt"),
                ("categorias", "Romance"),
                ("categoria_tipo", "nin"),
                ("mais_recente", "0"),
                ("tags", "aventura"),
                ("num_autores", "3"),
            ]
        )
        filtros = montar_filtros(argumentos, CATEGORIAS, TAGS)
        self.assertEqual(
            filtros,
            {
                "titulo": {"$eq": "Odisseia"},
                "preco": {"$lt": Decimal128("100")},
                "categoria": {"$nin": ["Romance"]},
                "mais_recente_edicao": {"$exists": False},
                "tags": {"$all": ["aventura"]},
                "autores": {"$size": 3},
            },
        )

    def test_valores_sao_validados_sem_aceitar_consulta_arbitraria(self):
        literal = '{"$ne": ""}'
        filtros = montar_filtros(
            MultiDict([("nome", literal)]), CATEGORIAS, TAGS
        )
        self.assertEqual(filtros, {"titulo": {"$eq": literal}})

        with self.assertRaises(ValueError):
            montar_filtros(
                MultiDict([("categorias", '{"$ne": ""}')]), CATEGORIAS, TAGS
            )
        with self.assertRaises(ValueError):
            montar_filtros(
                MultiDict([("usar_preco", "1"), ("preco", "NaN")]),
                CATEGORIAS,
                TAGS,
            )
        with self.assertRaises(ValueError):
            montar_filtros(
                MultiDict([("usar_preco", "true")]), CATEGORIAS, TAGS
            )


class RotaCatalogoTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True, SECRET_KEY="test-secret")
        self.client = app.test_client()

    @patch("models._collection")
    def test_rota_envia_consulta_combinada_ao_mongodb(self, collection_factory):
        colecao = ColecaoFalsa()
        collection_factory.return_value = colecao
        resposta = self.client.get(
            "/buscar",
            query_string=[
                ("nome", "Odisseia"),
                ("usar_preco", "1"),
                ("preco", "100"),
                ("comparacao", "gte"),
                ("categorias", "Terror"),
                ("categoria_tipo", "in"),
                ("mais_recente", "1"),
                ("tags", "aventura"),
                ("num_autores", "2"),
            ],
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertIn(b"Nenhum livro encontrado", resposta.data)
        filtros_enviados = colecao.filtro_busca
        self.assertEqual(filtros_enviados["titulo"], {"$eq": "Odisseia"})
        self.assertEqual(filtros_enviados["preco"], {"$gte": Decimal128("100")})
        self.assertEqual(filtros_enviados["categoria"], {"$in": ["Terror"]})
        self.assertEqual(
            filtros_enviados["mais_recente_edicao"], {"$exists": True}
        )
        self.assertEqual(filtros_enviados["tags"], {"$all": ["aventura"]})
        self.assertEqual(filtros_enviados["autores"], {"$size": 2})
        self.assertEqual(colecao.filtro_contagem, filtros_enviados)

    @patch("models._collection")
    def test_paginacao_preserva_filtros_multivalorados(self, collection_factory):
        colecao = ColecaoFalsa()
        colecao.total = 13
        collection_factory.return_value = colecao
        resposta = self.client.get(
            "/buscar",
            query_string=[
                ("tags", "aventura"),
                ("tags", "romance"),
            ],
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertIn(b"pagina=2", resposta.data)
        self.assertIn(b"tags=aventura", resposta.data)
        self.assertIn(b"tags=romance", resposta.data)

    @patch(
        "routes.Livro.categorias_disponiveis",
        side_effect=MongoConfigurationError("missing configuration"),
    )
    def test_rota_exibe_erro_amigavel_quando_mongodb_nao_configurado(
        self, categorias_mock
    ):
        resposta = self.client.get("/buscar")
        self.assertEqual(resposta.status_code, 503)
        self.assertIn(b"Confira a configura", resposta.data)


if __name__ == "__main__":
    unittest.main()
