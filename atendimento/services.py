"""Regras de negócio do atendimento: entregas, estoque e indicadores do mês."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from .models import Entrega, Familia, MovimentacaoEstoque, Plantao, Produto

DIAS_ALERTA_VALIDADE = 30


class RegraNegocioError(Exception):
    """Erro com mensagem pronta para mostrar a quem está usando o sistema."""


def entrega_do_mes(familia, ano, mes):
    return familia.entregas.filter(ano=ano, mes=mes).first()


@transaction.atomic
def registrar_entrega(familia, usuario=None, data=None):
    """Registra uma cesta para a família e dá baixa nos produtos da cesta.

    Impede uma segunda cesta no mesmo mês e entregas sem estoque suficiente.
    """
    data = data or timezone.localdate()

    # Trava a família para evitar duas entregas simultâneas.
    familia = Familia.objects.select_for_update().get(pk=familia.pk)
    anterior = entrega_do_mes(familia, data.year, data.month)
    if anterior:
        raise RegraNegocioError(
            f"{familia} já retirou a cesta deste mês, em {anterior.data:%d/%m/%Y}."
        )

    itens = list(
        Produto.objects.select_for_update().filter(quantidade_por_cesta__gt=0).order_by("nome")
    )
    faltando = []
    for produto in itens:
        if produto.vencido(data):
            faltando.append(f"{produto.nome} (vencido)")
        elif produto.quantidade < produto.quantidade_por_cesta:
            faltando.append(f"{produto.nome} (há {produto.quantidade} {produto.unidade})")
    if faltando:
        raise RegraNegocioError(
            "Estoque insuficiente para montar a cesta: " + ", ".join(faltando) + "."
        )

    try:
        with transaction.atomic():
            entrega = Entrega.objects.create(familia=familia, data=data, registrado_por=usuario)
    except IntegrityError:
        raise RegraNegocioError(f"{familia} já retirou a cesta deste mês.")

    for produto in itens:
        produto.quantidade -= produto.quantidade_por_cesta
        produto.save(update_fields=["quantidade"])
        MovimentacaoEstoque.objects.create(
            produto=produto,
            tipo=MovimentacaoEstoque.SAIDA,
            quantidade=produto.quantidade_por_cesta,
            motivo=f"Cesta para {familia}",
            entrega=entrega,
            registrado_por=usuario,
        )
    return entrega


@transaction.atomic
def movimentar_estoque(produto, tipo, quantidade, motivo="", usuario=None):
    produto = Produto.objects.select_for_update().get(pk=produto.pk)
    if quantidade < 1:
        raise RegraNegocioError("A quantidade deve ser maior que zero.")
    if tipo == MovimentacaoEstoque.SAIDA:
        if quantidade > produto.quantidade:
            raise RegraNegocioError(
                f"Só há {produto.quantidade} {produto.unidade} de {produto.nome} em estoque."
            )
        produto.quantidade -= quantidade
    elif tipo == MovimentacaoEstoque.ENTRADA:
        produto.quantidade += quantidade
    else:
        raise RegraNegocioError("Tipo de movimentação inválido.")
    produto.save(update_fields=["quantidade"])
    return MovimentacaoEstoque.objects.create(
        produto=produto, tipo=tipo, quantidade=quantidade, motivo=motivo, registrado_por=usuario
    )


def resumo_do_mes(ano, mes):
    entregas = Entrega.objects.filter(ano=ano, mes=mes)
    atendidas = entregas.values("familia").distinct().count()
    return {
        "familias_atendidas": atendidas,
        "cestas_distribuidas": entregas.count(),
        "familias_sem_retirar": max(Familia.objects.count() - atendidas, 0),
        "pessoas_beneficiadas": entregas.aggregate(total=Sum("familia__pessoas"))["total"] or 0,
    }


def familias_sem_retirar(ano, mes):
    return Familia.objects.exclude(entregas__ano=ano, entregas__mes=mes)


def produtos_com_alerta_de_validade(hoje=None, dias=DIAS_ALERTA_VALIDADE):
    hoje = hoje or timezone.localdate()
    return Produto.objects.filter(
        quantidade__gt=0, validade__isnull=False, validade__lte=hoje + timedelta(days=dias)
    ).order_by("validade")


def proximos_plantoes(hoje=None, limite=6):
    hoje = hoje or timezone.localdate()
    return Plantao.objects.filter(data__gte=hoje).select_related("voluntario")[:limite]
