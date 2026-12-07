from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from .validators import formatar_cpf, normalizar_texto, somente_digitos, validar_cpf


class Familia(models.Model):
    nome_responsavel = models.CharField("nome do responsável", max_length=120)
    nome_busca = models.CharField(max_length=120, editable=False, db_index=True)
    cpf = models.CharField(
        "CPF", max_length=11, unique=True, validators=[validar_cpf],
        help_text="Armazenado somente com números.",
    )
    telefone = models.CharField(max_length=20, blank=True)
    pessoas = models.PositiveSmallIntegerField(
        "pessoas na família", default=1, validators=[MinValueValidator(1)]
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome_responsavel"]
        verbose_name = "família"
        verbose_name_plural = "famílias"

    def __str__(self):
        return self.nome_responsavel

    def save(self, *args, **kwargs):
        self.cpf = somente_digitos(self.cpf)
        self.nome_busca = normalizar_texto(self.nome_responsavel)
        super().save(*args, **kwargs)

    @property
    def cpf_formatado(self):
        return formatar_cpf(self.cpf)


class Entrega(models.Model):
    familia = models.ForeignKey(Familia, on_delete=models.PROTECT, related_name="entregas")
    data = models.DateField(default=timezone.localdate)
    # Ano e mês ficam gravados para o banco garantir uma cesta por família por mês.
    ano = models.PositiveSmallIntegerField(editable=False)
    mes = models.PositiveSmallIntegerField(editable=False)
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-data", "-criado_em"]
        constraints = [
            models.UniqueConstraint(
                fields=["familia", "ano", "mes"], name="uma_cesta_por_familia_por_mes"
            )
        ]

    def __str__(self):
        return f"{self.familia} em {self.data:%d/%m/%Y}"

    def save(self, *args, **kwargs):
        self.ano = self.data.year
        self.mes = self.data.month
        super().save(*args, **kwargs)


class Produto(models.Model):
    nome = models.CharField(max_length=80)
    unidade = models.CharField(max_length=10, default="un")
    quantidade = models.PositiveIntegerField(default=0)
    validade = models.DateField(null=True, blank=True)
    quantidade_por_cesta = models.PositiveIntegerField(
        "quantidade por cesta", default=0,
        help_text="Quanto deste produto sai em cada cesta. Zero: não entra na cesta.",
    )

    class Meta:
        ordering = ["nome", "validade"]

    def __str__(self):
        return self.nome

    def vencido(self, hoje=None):
        hoje = hoje or timezone.localdate()
        return self.validade is not None and self.validade < hoje


class MovimentacaoEstoque(models.Model):
    ENTRADA = "entrada"
    SAIDA = "saida"
    TIPOS = [(ENTRADA, "Entrada"), (SAIDA, "Saída")]

    produto = models.ForeignKey(Produto, on_delete=models.CASCADE, related_name="movimentacoes")
    tipo = models.CharField(max_length=10, choices=TIPOS)
    quantidade = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    motivo = models.CharField(max_length=120, blank=True)
    entrega = models.ForeignKey(
        Entrega, on_delete=models.SET_NULL, null=True, blank=True, related_name="movimentacoes"
    )
    data = models.DateTimeField(default=timezone.now)
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )

    class Meta:
        ordering = ["-data"]
        verbose_name = "movimentação de estoque"
        verbose_name_plural = "movimentações de estoque"

    def __str__(self):
        return f"{self.get_tipo_display()} de {self.quantidade} {self.produto}"


class Voluntario(models.Model):
    nome = models.CharField(max_length=120)
    telefone = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "voluntário"

    def __str__(self):
        return self.nome


class Plantao(models.Model):
    MANHA = "manha"
    TARDE = "tarde"
    TURNOS = [(MANHA, "manhã"), (TARDE, "tarde")]

    voluntario = models.ForeignKey(Voluntario, on_delete=models.CASCADE, related_name="plantoes")
    data = models.DateField()
    turno = models.CharField(max_length=5, choices=TURNOS)

    class Meta:
        ordering = ["data", "turno", "voluntario__nome"]
        verbose_name = "plantão"
        verbose_name_plural = "plantões"
        constraints = [
            models.UniqueConstraint(
                fields=["voluntario", "data", "turno"],
                name="plantao_unico",
                violation_error_message="Este voluntário já está escalado neste dia e turno.",
            )
        ]

    def __str__(self):
        return f"{self.data:%d/%m/%Y}, {self.get_turno_display()}: {self.voluntario}"
