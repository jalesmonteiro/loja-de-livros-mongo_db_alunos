import os
import secrets
from decimal import Decimal, InvalidOperation

import bcrypt
from bson.decimal128 import Decimal128
from flask import Flask, flash, redirect, render_template, request, session, url_for
from pymongo.errors import PyMongoError

from forms import CadastroForm, ContatoForm, LoginForm, RecoveryPasswordForm
from models import Livro, MongoConfigurationError, Pedido, Usuario

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024

COMPARADORES_PRECO = {
    "gt": "$gt",
    "gte": "$gte",
    "lt": "$lt",
    "lte": "$lte",
}
MENSAGEM_ERRO_MONGODB = (
    "Não foi possível acessar o catálogo agora. Confira a configuração do "
    "MongoDB e tente novamente."
)


class ErroDeFiltro(ValueError):
    pass


def montar_filtros(args, categorias_disponiveis, tags_disponiveis):
    filtros = {}

    nome = args.get("nome", "").strip()
    if len(nome) > 200:
        raise ErroDeFiltro("O nome do livro deve ter no máximo 200 caracteres.")
    if nome:
        filtros["titulo"] = {"$eq": nome}

    comparador = args.get("comparacao", "gte")
    if comparador not in COMPARADORES_PRECO:
        raise ErroDeFiltro("Selecione uma comparação de preço válida.")
    usar_preco = args.get("usar_preco", "")
    if usar_preco not in ("", "1"):
        raise ErroDeFiltro("Selecione uma opção válida para o filtro de preço.")
    if usar_preco == "1":
        try:
            preco = Decimal(args.get("preco", ""))
        except (InvalidOperation, TypeError):
            raise ErroDeFiltro("Informe um preço válido.")
        if not preco.is_finite() or preco < 0 or preco > Decimal("500"):
            raise ErroDeFiltro("O preço deve estar entre R$ 0,00 e R$ 500,00.")
        filtros["preco"] = {
            COMPARADORES_PRECO[comparador]: Decimal128(preco)
        }

    categorias = args.getlist("categorias")
    if len(categorias) > 20 or any(
        categoria not in categorias_disponiveis for categoria in categorias
    ):
        raise ErroDeFiltro("Selecione somente categorias disponíveis.")
    categoria_tipo = args.get("categoria_tipo", "in")
    if categoria_tipo not in ("in", "nin"):
        raise ErroDeFiltro("Selecione incluir ou excluir categorias.")
    if categorias:
        filtros["categoria"] = {"$" + categoria_tipo: categorias}

    edicao_recente = args.get("mais_recente", "")
    if edicao_recente not in ("", "1", "0"):
        raise ErroDeFiltro("Selecione uma opção válida para edição mais recente.")
    if edicao_recente:
        filtros["mais_recente_edicao"] = {"$exists": edicao_recente == "1"}

    tags = args.getlist("tags")
    if len(tags) > 20 or any(tag not in tags_disponiveis for tag in tags):
        raise ErroDeFiltro("Selecione somente tags disponíveis.")
    if tags:
        filtros["tags"] = {"$all": tags}

    quantidade_autores = args.get("num_autores", "")
    if quantidade_autores not in ("", "1", "2", "3"):
        raise ErroDeFiltro("Selecione de 1 a 3 autores.")
    if quantidade_autores:
        filtros["autores"] = {"$size": int(quantidade_autores)}

    return filtros


def _erro_mongodb():
    app.logger.error("Falha ao consultar o MongoDB.")
    return MENSAGEM_ERRO_MONGODB


@app.route("/")
def index():
    try:
        livros_destaque = Livro.buscar_todos()[:4]
        return render_template("index.html", livros=livros_destaque)
    except (MongoConfigurationError, PyMongoError):
        return render_template(
            "index.html", livros=[], erro=_erro_mongodb()
        ), 503


@app.route("/buscar")
def buscar():
    pagina = 1
    categorias = []
    tags = []
    livros = []
    total = 0
    erro = None
    status = 200

    try:
        categorias = Livro.categorias_disponiveis()
        tags = Livro.tags_disponiveis()
        filtros = montar_filtros(request.args, categorias, tags)

        try:
            pagina = int(request.args.get("pagina", "1"))
        except ValueError:
            raise ErroDeFiltro("O número da página é inválido.")
        if not 1 <= pagina <= 10000:
            raise ErroDeFiltro("O número da página deve estar entre 1 e 10000.")

        livros, total = Livro.buscar_livros(filtros, pagina, 12)
    except ErroDeFiltro as exc:
        erro = str(exc)
        status = 400
    except (MongoConfigurationError, PyMongoError):
        erro = _erro_mongodb()
        status = 503

    por_pagina = 12
    total_paginas = (total + por_pagina - 1) // por_pagina
    chaves_filtro = (
        "nome",
        "usar_preco",
        "preco",
        "comparacao",
        "categorias",
        "categoria_tipo",
        "mais_recente",
        "tags",
        "num_autores",
    )
    pagination_args = {
        chave: request.args.getlist(chave)
        for chave in chaves_filtro
        if chave in request.args
    }

    return render_template(
        "catalogo.html",
        livros=livros,
        pagina=pagina,
        total=total,
        total_paginas=total_paginas,
        categorias=categorias,
        tags=tags,
        erro=erro,
        pagination_args=pagination_args,
    ), status


@app.route("/livro/<id_livro>")
def livro(id_livro):
    try:
        livro_encontrado = Livro.buscar_por_id(id_livro)
    except (MongoConfigurationError, PyMongoError):
        flash(_erro_mongodb(), "error")
        return redirect(url_for("buscar"))
    if not livro_encontrado:
        flash("Livro não encontrado.", "error")
        return redirect(url_for("buscar"))
    return render_template("livro.html", livro=livro_encontrado)


@app.route("/sobre")
def sobre():
    return render_template("about.html")


@app.route("/contato", methods=["GET", "POST"])
def contato():
    form = ContatoForm()
    if request.method == "POST" and form.validate_on_submit():
        flash("Mensagem enviada com sucesso!", "success")
        return redirect(url_for("contato"))
    return render_template("contato.html", form=form)


@app.route("/faq")
def faq():
    return render_template("faq.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if request.method == "POST" and form.validate_on_submit():
        usuario = Usuario.buscar_por_email(form.email.data)
        senha_hash = usuario.get("senha", "").encode("utf-8") if usuario else b""
        try:
            senha_valida = bool(senha_hash) and bcrypt.checkpw(
                form.senha.data.encode("utf-8"), senha_hash
            )
        except ValueError:
            senha_valida = False
        if senha_valida:
            session["user_id"] = str(usuario["_id"])
            flash("Login realizado com sucesso!", "success")
            return redirect(url_for("index"))
        flash("E-mail ou senha inválidos.", "error")
    return render_template("login.html", form=form)


@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    form = CadastroForm()
    if request.method == "POST" and form.validate_on_submit():
        if form.senha.data != form.confirmar_senha.data:
            flash("As senhas não coincidem.", "error")
        else:
            usuario = Usuario(
                nome=form.nome.data, email=form.email.data, senha=form.senha.data
            )
            usuario.salvar()
            flash("Cadastro realizado com sucesso!", "success")
            return redirect(url_for("login"))
    return render_template("register.html", form=form)


@app.route("/logout")
def logout():
    session.pop("user_id", None)
    flash("Você saiu da sua conta.", "info")
    return redirect(url_for("index"))


@app.route("/minha-conta")
def minha_conta():
    if "user_id" not in session:
        flash("Faça login para acessar sua conta.", "warning")
        return redirect(url_for("login"))
    try:
        usuario = Usuario.buscar_por_id(session["user_id"])
        pedidos = Pedido.buscar_por_usuario(session["user_id"])
    except (MongoConfigurationError, PyMongoError):
        flash(_erro_mongodb(), "error")
        return redirect(url_for("index"))
    if not usuario:
        session.pop("user_id", None)
        flash("Sua sessão expirou. Entre novamente.", "warning")
        return redirect(url_for("login"))
    return render_template("conta.html", usuario=usuario, pedidos=pedidos)


@app.route("/recuperar-senha", methods=["GET", "POST"])
def recuperar_senha():
    form = RecoveryPasswordForm()
    if form.validate_on_submit():
        flash(
            "Se o e-mail estiver cadastrado, você receberá um link para redefinir sua senha.",
            "success",
        )
        return redirect(url_for("login"))
    return render_template("recovery_password.html", form=form)


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
