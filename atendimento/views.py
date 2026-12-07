import logging
import os
from datetime import date
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import connection
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from . import services
from .forms import FamiliaForm, MovimentacaoForm, PlantaoForm, ProdutoForm, VoluntarioForm
from .models import Entrega, Familia, MovimentacaoEstoque, Plantao, Produto, Voluntario
from .validators import normalizar_texto, somente_digitos

logger = logging.getLogger(__name__)


@never_cache
@require_GET
def saude(request):
    """Verificação de saúde usada pelo Render e pelo monitoramento externo.

    Responde 200 quando a aplicação e o banco de dados estão funcionando, e 503 caso contrário.
    """
    resposta = {
        "status": "ok",
        "banco": "ok",
        "versao": os.environ.get("RENDER_GIT_COMMIT", "local")[:7],
        "horario": timezone.now().isoformat(timespec="seconds"),
    }
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception("Verificação de saúde falhou: banco de dados indisponível")
        resposta.update(status="erro", banco="indisponivel")
        return JsonResponse(resposta, status=503)
    return JsonResponse(resposta)


def _anotar_entrega_do_mes(familias, hoje):
    entregas = {
        e.familia_id: e
        for e in Entrega.objects.filter(
            familia__in=familias, ano=hoje.year, mes=hoje.month
        )
    }
    for familia in familias:
        familia.entrega_mes = entregas.get(familia.pk)
    return familias


@login_required
def painel(request):
    hoje = timezone.localdate()
    return render(request, "atendimento/painel.html", {
        "aba": "painel",
        "hoje": hoje,
        "resumo": services.resumo_do_mes(hoje.year, hoje.month),
        "alertas_validade": services.produtos_com_alerta_de_validade(hoje),
        "plantoes": services.proximos_plantoes(hoje),
    })


@login_required
def familias(request):
    hoje = timezone.localdate()
    busca = request.GET.get("q", "").strip()
    form = FamiliaForm()

    if request.method == "POST":
        form = FamiliaForm(request.POST)
        if form.is_valid():
            familia = form.save()
            messages.success(request, f"Família de {familia} cadastrada com sucesso.")
            return redirect(f"{reverse('familias')}?{urlencode({'q': familia.nome_responsavel})}")
        messages.error(request, "Não foi possível salvar o cadastro. Confira os campos indicados.")

    lista = Familia.objects.all()
    if busca:
        filtro = Q(nome_busca__contains=normalizar_texto(busca))
        digitos = somente_digitos(busca)
        if digitos:
            filtro |= Q(cpf__contains=digitos)
        lista = lista.filter(filtro)
    lista = _anotar_entrega_do_mes(list(lista), hoje)

    return render(request, "atendimento/familias.html", {
        "aba": "familias",
        "busca": busca,
        "familias": lista,
        "form": form,
    })


@login_required
@require_POST
def registrar_entrega(request, pk):
    familia = get_object_or_404(Familia, pk=pk)
    try:
        services.registrar_entrega(familia, usuario=request.user)
    except services.RegraNegocioError as erro:
        messages.error(request, str(erro))
    else:
        messages.success(request, f"Entrega registrada para {familia}.")
    busca = request.POST.get("q", "")
    destino = reverse("familias")
    if busca:
        destino += "?" + urlencode({"q": busca})
    return redirect(destino)


@login_required
def estoque(request):
    hoje = timezone.localdate()
    produto_form = ProdutoForm(prefix="produto")
    mov_form = MovimentacaoForm(prefix="mov")

    if request.method == "POST":
        acao = request.POST.get("acao")
        erro_de_regra = False
        if acao == "produto":
            produto_form = ProdutoForm(request.POST, prefix="produto")
            if produto_form.is_valid():
                produto = produto_form.save(commit=False)
                inicial = produto.quantidade
                produto.quantidade = 0
                produto.save()
                if inicial:
                    services.movimentar_estoque(
                        produto, MovimentacaoEstoque.ENTRADA, inicial,
                        "Cadastro do produto", request.user,
                    )
                messages.success(request, f"Produto {produto} cadastrado.")
                return redirect("estoque")
        elif acao == "movimentacao":
            mov_form = MovimentacaoForm(request.POST, prefix="mov")
            if mov_form.is_valid():
                dados = mov_form.cleaned_data
                try:
                    mov = services.movimentar_estoque(
                        dados["produto"], dados["tipo"], dados["quantidade"],
                        dados["motivo"], request.user,
                    )
                except services.RegraNegocioError as erro:
                    erro_de_regra = True
                    messages.error(request, str(erro))
                else:
                    messages.success(
                        request,
                        f"{mov.get_tipo_display()} de {mov.quantidade} {mov.produto.unidade} "
                        f"de {mov.produto} registrada.",
                    )
                    return redirect("estoque")
        if not erro_de_regra:
            messages.error(request, "Não foi possível salvar. Confira os campos indicados.")

    return render(request, "atendimento/estoque.html", {
        "aba": "estoque",
        "hoje": hoje,
        "produtos": Produto.objects.all(),
        "produto_form": produto_form,
        "mov_form": mov_form,
        "movimentacoes": MovimentacaoEstoque.objects.select_related("produto")[:10],
    })


@login_required
def voluntarios(request):
    hoje = timezone.localdate()
    voluntario_form = VoluntarioForm(prefix="vol")
    plantao_form = PlantaoForm(prefix="plantao")

    if request.method == "POST":
        acao = request.POST.get("acao")
        if acao == "voluntario":
            voluntario_form = VoluntarioForm(request.POST, prefix="vol")
            if voluntario_form.is_valid():
                voluntario = voluntario_form.save()
                messages.success(request, f"{voluntario} cadastrado(a) como voluntário(a).")
                return redirect("voluntarios")
        elif acao == "plantao":
            plantao_form = PlantaoForm(request.POST, prefix="plantao")
            if plantao_form.is_valid():
                plantao = plantao_form.save()
                messages.success(request, f"Plantão agendado: {plantao}.")
                return redirect("voluntarios")
        messages.error(request, "Não foi possível salvar. Confira os campos indicados.")

    return render(request, "atendimento/voluntarios.html", {
        "aba": "voluntarios",
        "plantoes": Plantao.objects.filter(data__gte=hoje).select_related("voluntario"),
        "voluntarios": Voluntario.objects.all(),
        "voluntario_form": voluntario_form,
        "plantao_form": plantao_form,
    })


@login_required
@require_POST
def remover_plantao(request, pk):
    plantao = get_object_or_404(Plantao, pk=pk)
    descricao = str(plantao)
    plantao.delete()
    messages.success(request, f"Plantão removido: {descricao}.")
    return redirect("voluntarios")


@login_required
def relatorios(request):
    hoje = timezone.localdate()
    try:
        ano, mes = (int(p) for p in request.GET.get("mes", "").split("-"))
        referencia = date(ano, mes, 1)
    except ValueError:
        referencia = hoje.replace(day=1)

    return render(request, "atendimento/relatorios.html", {
        "aba": "relatorios",
        "referencia": referencia,
        "resumo": services.resumo_do_mes(referencia.year, referencia.month),
        "entregas": Entrega.objects.filter(ano=referencia.year, mes=referencia.month)
        .select_related("familia", "registrado_por"),
        "sem_retirar": services.familias_sem_retirar(referencia.year, referencia.month),
    })
