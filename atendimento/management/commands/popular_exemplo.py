"""Cria dados fictícios para demonstração: famílias, estoque, voluntários e um usuário.

Uso: python manage.py popular_exemplo
As datas são relativas ao dia de hoje, para o painel sempre ter algo a mostrar.

Em produção, a senha do usuário de demonstração vem da variável DEMO_SENHA, e
--se-vazio faz o comando não fazer nada se já houver famílias cadastradas.
"""

import os
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from atendimento import services
from atendimento.models import Entrega, Familia, MovimentacaoEstoque, Plantao, Produto, Voluntario
from atendimento.validators import _digito_verificador

USUARIO_DEMO = "voluntario"
SENHA_DEMO = "maos-solidarias-demo"


def cpf_ficticio(base):
    primeiro = _digito_verificador(base)
    segundo = _digito_verificador(base + str(primeiro))
    return f"{base}{primeiro}{segundo}"


FAMILIAS = [
    ("Maria Aparecida Lima", "123456789", "(11) 98888-1001", 5),
    ("José Carlos Pereira", "234567891", "(11) 98888-1002", 3),
    ("Cláudia Regina Santos", "345678912", "(11) 98888-1003", 4),
    ("Ana Beatriz Rocha", "456789123", "", 2),
    ("Francisca Oliveira", "567891234", "(11) 98888-1005", 6),
    ("Antônio Ferreira", "678912345", "(11) 98888-1006", 1),
]

# nome, unidade, quantidade, dias até a validade, quantidade por cesta
PRODUTOS = [
    ("Arroz 5kg", "pct", 40, 180, 1),
    ("Feijão 1kg", "pct", 60, 150, 2),
    ("Óleo de soja 900ml", "un", 35, 240, 1),
    ("Açúcar 1kg", "pct", 30, 300, 1),
    ("Café 500g", "pct", 25, 120, 1),
    ("Leite integral 1L", "un", 24, -3, 0),
    ("Macarrão 500g", "pct", 50, 9, 0),
]

VOLUNTARIOS = ["Marlene Souza", "Paulo Henrique", "Rita de Cássia"]

# dias a partir de hoje, turno, voluntário
PLANTOES = [
    (3, Plantao.MANHA, "Marlene Souza"),
    (3, Plantao.MANHA, "Paulo Henrique"),
    (3, Plantao.TARDE, "Rita de Cássia"),
    (10, Plantao.MANHA, "Paulo Henrique"),
]


class Command(BaseCommand):
    help = "Apaga os dados de atendimento e cria dados fictícios para demonstração."

    def add_arguments(self, parser):
        parser.add_argument(
            "--forcar", action="store_true",
            help="Permite rodar com DEBUG desligado (apaga os dados existentes!).",
        )
        parser.add_argument(
            "--se-vazio", action="store_true",
            help="Só cria os dados se ainda não houver nenhuma família cadastrada.",
        )

    @transaction.atomic
    def handle(self, *args, forcar=False, se_vazio=False, **options):
        if se_vazio and Familia.objects.exists():
            self.stdout.write("Já existem famílias cadastradas; nada foi alterado.")
            return
        if not settings.DEBUG and not (forcar or se_vazio):
            raise CommandError("DEBUG está desligado. Use --forcar se tiver certeza.")

        senha = os.environ.get("DEMO_SENHA") or (SENHA_DEMO if settings.DEBUG else "")
        if not senha:
            raise CommandError("Defina a variável DEMO_SENHA para criar o usuário de demonstração.")

        hoje = timezone.localdate()

        MovimentacaoEstoque.objects.all().delete()
        Entrega.objects.all().delete()
        Familia.objects.all().delete()
        Produto.objects.all().delete()
        Plantao.objects.all().delete()
        Voluntario.objects.all().delete()

        User = get_user_model()
        usuario, _ = User.objects.get_or_create(
            username=USUARIO_DEMO, defaults={"first_name": "Voluntário", "last_name": "Demo"}
        )
        usuario.set_password(senha)
        usuario.save()

        familias = [
            Familia.objects.create(
                nome_responsavel=nome, cpf=cpf_ficticio(base), telefone=telefone, pessoas=pessoas
            )
            for nome, base, telefone, pessoas in FAMILIAS
        ]

        for nome, unidade, quantidade, dias, por_cesta in PRODUTOS:
            produto = Produto.objects.create(
                nome=nome, unidade=unidade, validade=hoje + timedelta(days=dias),
                quantidade_por_cesta=por_cesta,
            )
            services.movimentar_estoque(
                produto, MovimentacaoEstoque.ENTRADA, quantidade, "Doação inicial", usuario
            )

        # Duas famílias já retiraram a cesta neste mês.
        dia_entrega = hoje.replace(day=1) if hoje.day > 1 else hoje
        for familia in familias[:2]:
            services.registrar_entrega(familia, usuario, data=dia_entrega)

        voluntarios = {nome: Voluntario.objects.create(nome=nome) for nome in VOLUNTARIOS}
        for dias, turno, nome in PLANTOES:
            Plantao.objects.create(
                voluntario=voluntarios[nome], data=hoje + timedelta(days=dias), turno=turno
            )

        self.stdout.write(self.style.SUCCESS(
            f"Dados de exemplo criados. Entre com o usuário '{USUARIO_DEMO}' "
            "e a senha de demonstração (README ou variável DEMO_SENHA)."
        ))
