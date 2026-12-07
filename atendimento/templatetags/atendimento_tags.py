from datetime import timedelta

from django import template
from django.utils import timezone

from ..services import DIAS_ALERTA_VALIDADE

register = template.Library()


@register.inclusion_tag("atendimento/_selo_validade.html")
def selo_validade(produto, hoje=None):
    hoje = hoje or timezone.localdate()
    validade = produto.validade
    if validade is None:
        return {"classe": "", "texto": "Sem validade"}
    if validade < hoje:
        return {"classe": "selo--perigo", "texto": f"Vencido em {validade:%d/%m/%Y}"}
    if validade == hoje:
        return {"classe": "selo--perigo", "texto": "Vence hoje"}
    if validade <= hoje + timedelta(days=DIAS_ALERTA_VALIDADE):
        return {"classe": "selo--atencao", "texto": f"Vence em {validade:%d/%m/%Y}"}
    return {"classe": "selo--neutro", "texto": f"Validade {validade:%d/%m/%Y}"}


@register.inclusion_tag("atendimento/_campo.html")
def campo(field):
    return {"field": field}
