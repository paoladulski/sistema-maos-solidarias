from django import forms

from .models import Familia, MovimentacaoEstoque, Plantao, Produto, Voluntario
from .validators import somente_digitos, validar_cpf


class FamiliaForm(forms.ModelForm):
    # Aceita o CPF com pontos e traço (14 caracteres); só os números são gravados.
    cpf = forms.CharField(
        label="CPF", max_length=14,
        help_text="Somente números ou no formato 000.000.000-00.",
        widget=forms.TextInput(attrs={"inputmode": "numeric"}),
    )

    class Meta:
        model = Familia
        fields = ["nome_responsavel", "cpf", "telefone", "pessoas"]
        labels = {"telefone": "Telefone (opcional)"}
        widgets = {
            "nome_responsavel": forms.TextInput(attrs={"autocomplete": "off"}),
            "telefone": forms.TextInput(attrs={"inputmode": "tel", "autocomplete": "off"}),
            "pessoas": forms.NumberInput(attrs={"min": 1, "max": 30}),
        }

    def clean_nome_responsavel(self):
        nome = " ".join(self.cleaned_data["nome_responsavel"].split())
        if len(nome) < 3:
            raise forms.ValidationError("Informe o nome completo do responsável.")
        return nome

    def clean_cpf(self):
        cpf = somente_digitos(self.cleaned_data["cpf"])
        validar_cpf(cpf)
        if Familia.objects.filter(cpf=cpf).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Já existe uma família cadastrada com este CPF.")
        return cpf

    def clean_telefone(self):
        telefone = self.cleaned_data["telefone"].strip()
        if telefone and len(somente_digitos(telefone)) not in (10, 11):
            raise forms.ValidationError("Informe o telefone com DDD, por exemplo (11) 98888-1000.")
        return telefone


class ProdutoForm(forms.ModelForm):
    class Meta:
        model = Produto
        fields = ["nome", "unidade", "quantidade", "validade", "quantidade_por_cesta"]
        labels = {
            "nome": "Nome do produto",
            "quantidade": "Quantidade inicial",
            "validade": "Validade (opcional)",
        }
        help_texts = {"unidade": "Exemplos: un, kg, pct."}
        widgets = {
            "validade": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "quantidade": forms.NumberInput(attrs={"min": 0}),
            "quantidade_por_cesta": forms.NumberInput(attrs={"min": 0}),
        }


class MovimentacaoForm(forms.Form):
    produto = forms.ModelChoiceField(queryset=Produto.objects.all(), empty_label="Escolha o produto")
    tipo = forms.ChoiceField(
        choices=[
            (MovimentacaoEstoque.ENTRADA, "Entrada (doação ou compra)"),
            (MovimentacaoEstoque.SAIDA, "Saída (perda ou descarte)"),
        ]
    )
    quantidade = forms.IntegerField(min_value=1, widget=forms.NumberInput(attrs={"min": 1}))
    motivo = forms.CharField(label="Motivo (opcional)", max_length=120, required=False)


class VoluntarioForm(forms.ModelForm):
    class Meta:
        model = Voluntario
        fields = ["nome", "telefone"]
        labels = {"telefone": "Telefone (opcional)"}


class PlantaoForm(forms.ModelForm):
    class Meta:
        model = Plantao
        fields = ["voluntario", "data", "turno"]
        labels = {"voluntario": "Voluntário"}
        widgets = {"data": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["voluntario"].empty_label = "Escolha o voluntário"

