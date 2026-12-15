from flask_wtf import FlaskForm
from wtforms import (
    StringField, IntegerField, BooleanField, SubmitField, PasswordField,
    TextAreaField, DateField
)
from wtforms.validators import DataRequired, Email, Length, Optional


class LoginForm(FlaskForm):
    email = StringField('E-mail', validators=[DataRequired(), Email()])
    senha = PasswordField('Senha', validators=[DataRequired(), Length(min=6)])
    lembrar = BooleanField('Lembrar de mim')
    submit = SubmitField('Entrar')

class CadastroForm(FlaskForm):
    nome = StringField('Nome', validators=[DataRequired(), Length(min=2, max=100)])
    email = StringField('E-mail', validators=[DataRequired(), Email()])
    senha = PasswordField('Senha', validators=[DataRequired(), Length(min=6)])
    confirmar_senha = PasswordField('Confirmar Senha', validators=[DataRequired()])
    submit = SubmitField('Cadastrar')

class RecoveryPasswordForm(FlaskForm):
    email = StringField('E-mail', validators=[DataRequired(), Email()])
    submit = SubmitField('Enviar link de recuperação')
    
class ContatoForm(FlaskForm):
    nome = StringField('Nome', validators=[DataRequired(), Length(min=2, max=100)])
    email = StringField('E-mail', validators=[DataRequired(), Email()])
    mensagem = TextAreaField('Mensagem', validators=[DataRequired(), Length(min=10, max=500)])
    submit = SubmitField('Enviar')

# Exemplo de formulário para adicionar/editar livro (opcional)
class LivroForm(FlaskForm):
    titulo = StringField('Título', validators=[DataRequired(), Length(min=2, max=200)])
    preco = StringField('Preço', validators=[DataRequired()])
    categoria = StringField('Categoria', validators=[DataRequired()])
    tags = StringField('Tags (separadas por vírgula)', validators=[Optional()])
    autores = StringField('Autores (separados por vírgula)', validators=[Optional()])
    mais_recente_edicao = BooleanField('Edição mais recente', validators=[Optional()])
    numero_autores = IntegerField('Número de autores', validators=[Optional()])
    data_publicacao = DateField('Data de publicação', format='%Y-%m-%d', validators=[Optional()])
    editora = StringField('Editora', validators=[Optional()])
    descricao = TextAreaField('Descrição', validators=[DataRequired()])
    isbn = StringField('ISBN', validators=[Optional()])
    estoque = IntegerField('Estoque', validators=[Optional()])
    imagem_capa = StringField('Imagem da capa (URL)', validators=[Optional()])
    submit = SubmitField('Salvar')
