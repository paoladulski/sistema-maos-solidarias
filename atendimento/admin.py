from django.contrib import admin

from .models import Entrega, Familia, MovimentacaoEstoque, Plantao, Produto, Voluntario


@admin.register(Familia)
class FamiliaAdmin(admin.ModelAdmin):
    list_display = ["nome_responsavel", "cpf_formatado", "telefone", "pessoas"]
    search_fields = ["nome_responsavel", "cpf"]


@admin.register(Entrega)
class EntregaAdmin(admin.ModelAdmin):
    list_display = ["familia", "data", "registrado_por"]
    list_filter = ["ano", "mes"]


@admin.register(Produto)
class ProdutoAdmin(admin.ModelAdmin):
    list_display = ["nome", "quantidade", "unidade", "validade", "quantidade_por_cesta"]


@admin.register(MovimentacaoEstoque)
class MovimentacaoEstoqueAdmin(admin.ModelAdmin):
    list_display = ["produto", "tipo", "quantidade", "motivo", "data", "registrado_por"]
    list_filter = ["tipo"]


admin.site.register(Voluntario)
admin.site.register(Plantao)
admin.site.site_header = "Mãos Solidárias: administração"
