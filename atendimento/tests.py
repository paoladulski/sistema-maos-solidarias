from datetime import date, timedelta
from io import StringIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import services
from .forms import FamiliaForm
from .models import Entrega, Familia, MovimentacaoEstoque, Plantao, Produto, Voluntario
from .validators import cpf_valido, formatar_cpf, normalizar_texto

CPF_A = "52998224725"
CPF_B = "11144477735"


class ValidadoresTest(TestCase):
    def test_cpf_valido(self):
        self.assertTrue(cpf_valido("529.982.247-25"))
        self.assertTrue(cpf_valido(CPF_B))

    def test_cpf_invalido(self):
        for cpf in ["", "123", "529.982.247-24", "11111111111", "abc"]:
            with self.subTest(cpf=cpf):
                self.assertFalse(cpf_valido(cpf))

    def test_formatar_cpf(self):
        self.assertEqual(formatar_cpf(CPF_A), "529.982.247-25")

    def test_normalizar_texto(self):
        self.assertEqual(normalizar_texto("  Cláudia   ROCHA "), "claudia rocha")


class FamiliaFormTest(TestCase):
    def dados(self, **extra):
        base = {"nome_responsavel": "Ana Souza", "cpf": "529.982.247-25", "telefone": "", "pessoas": 3}
        base.update(extra)
        return base

    def test_cadastro_valido_guarda_cpf_so_com_numeros(self):
        form = FamiliaForm(self.dados())
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().cpf, CPF_A)

    def test_remove_espacos_do_nome(self):
        form = FamiliaForm(self.dados(nome_responsavel="  Ana   Souza  "))
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["nome_responsavel"], "Ana Souza")

    def test_nome_obrigatorio(self):
        self.assertIn("nome_responsavel", FamiliaForm(self.dados(nome_responsavel="")).errors)

    def test_cpf_invalido(self):
        self.assertIn("cpf", FamiliaForm(self.dados(cpf="123.456.789-00")).errors)

    def test_cpf_duplicado(self):
        Familia.objects.create(nome_responsavel="Outra", cpf=CPF_A)
        form = FamiliaForm(self.dados())
        self.assertFalse(form.is_valid())
        self.assertIn("Já existe", str(form.errors["cpf"]))

    def test_pessoas_minimo_um(self):
        self.assertIn("pessoas", FamiliaForm(self.dados(pessoas=0)).errors)

    def test_telefone_com_ddd(self):
        self.assertIn("telefone", FamiliaForm(self.dados(telefone="9888")).errors)
        self.assertTrue(FamiliaForm(self.dados(telefone="(11) 98888-1000")).is_valid())


class EntregaTest(TestCase):
    def setUp(self):
        self.hoje = timezone.localdate()
        self.familia = Familia.objects.create(nome_responsavel="Ana Souza", cpf=CPF_A, pessoas=3)
        self.arroz = Produto.objects.create(
            nome="Arroz", quantidade=10, quantidade_por_cesta=1,
            validade=self.hoje + timedelta(days=60),
        )
        self.feijao = Produto.objects.create(nome="Feijão", quantidade=10, quantidade_por_cesta=2)
        self.leite = Produto.objects.create(nome="Leite", quantidade=5, quantidade_por_cesta=0)

    def test_registra_entrega_e_baixa_estoque(self):
        entrega = services.registrar_entrega(self.familia)
        self.assertEqual((entrega.ano, entrega.mes), (self.hoje.year, self.hoje.month))
        self.arroz.refresh_from_db()
        self.feijao.refresh_from_db()
        self.leite.refresh_from_db()
        self.assertEqual(self.arroz.quantidade, 9)
        self.assertEqual(self.feijao.quantidade, 8)
        self.assertEqual(self.leite.quantidade, 5)
        self.assertEqual(entrega.movimentacoes.count(), 2)

    def test_impede_segunda_cesta_no_mesmo_mes(self):
        services.registrar_entrega(self.familia)
        with self.assertRaisesMessage(services.RegraNegocioError, "já retirou"):
            services.registrar_entrega(self.familia)
        self.assertEqual(Entrega.objects.count(), 1)

    def test_permite_cesta_no_mes_seguinte(self):
        services.registrar_entrega(self.familia, data=date(2026, 11, 30))
        services.registrar_entrega(self.familia, data=date(2026, 12, 1))
        self.assertEqual(Entrega.objects.count(), 2)

    def test_impede_entrega_sem_estoque(self):
        self.feijao.quantidade = 1
        self.feijao.save()
        with self.assertRaisesMessage(services.RegraNegocioError, "Feijão"):
            services.registrar_entrega(self.familia)
        self.assertFalse(Entrega.objects.exists())
        self.arroz.refresh_from_db()
        self.assertEqual(self.arroz.quantidade, 10)

    def test_impede_entrega_com_produto_vencido(self):
        self.arroz.validade = self.hoje - timedelta(days=1)
        self.arroz.save()
        with self.assertRaisesMessage(services.RegraNegocioError, "Arroz (vencido)"):
            services.registrar_entrega(self.familia)


class EstoqueTest(TestCase):
    def setUp(self):
        self.produto = Produto.objects.create(nome="Arroz", quantidade=5)

    def test_entrada(self):
        services.movimentar_estoque(self.produto, MovimentacaoEstoque.ENTRADA, 10)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade, 15)

    def test_saida(self):
        services.movimentar_estoque(self.produto, MovimentacaoEstoque.SAIDA, 2, "Perda")
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade, 3)

    def test_saida_maior_que_estoque(self):
        with self.assertRaises(services.RegraNegocioError):
            services.movimentar_estoque(self.produto, MovimentacaoEstoque.SAIDA, 6)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade, 5)

    def test_alerta_de_validade(self):
        hoje = timezone.localdate()
        vencido = Produto.objects.create(nome="Leite", quantidade=2, validade=hoje - timedelta(days=1))
        perto = Produto.objects.create(nome="Macarrão", quantidade=2, validade=hoje + timedelta(days=5))
        Produto.objects.create(nome="Óleo", quantidade=2, validade=hoje + timedelta(days=200))
        Produto.objects.create(nome="Zerado", quantidade=0, validade=hoje)
        self.assertEqual(list(services.produtos_com_alerta_de_validade(hoje)), [vencido, perto])


class ResumoTest(TestCase):
    def test_resumo_do_mes(self):
        a = Familia.objects.create(nome_responsavel="A", cpf=CPF_A, pessoas=5)
        Familia.objects.create(nome_responsavel="B", cpf=CPF_B, pessoas=2)
        services.registrar_entrega(a, data=date(2026, 12, 2))
        self.assertEqual(services.resumo_do_mes(2026, 12), {
            "familias_atendidas": 1,
            "cestas_distribuidas": 1,
            "familias_sem_retirar": 1,
            "pessoas_beneficiadas": 5,
        })


class TelasTest(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user("voluntaria", password="senha-de-teste-123")
        self.client.force_login(self.usuario)
        self.familia = Familia.objects.create(nome_responsavel="Cláudia Regina", cpf=CPF_A, pessoas=4)

    def test_paginas_exigem_login(self):
        self.client.logout()
        for nome in ["painel", "familias", "estoque", "voluntarios", "relatorios"]:
            with self.subTest(pagina=nome):
                resposta = self.client.get(reverse(nome))
                self.assertRedirects(resposta, f"{reverse('login')}?next={reverse(nome)}")

    def test_paginas_abrem(self):
        for nome in ["painel", "familias", "estoque", "voluntarios", "relatorios"]:
            with self.subTest(pagina=nome):
                self.assertEqual(self.client.get(reverse(nome)).status_code, 200)

    def test_busca_sem_acento_e_por_cpf(self):
        for termo in ["claudia", "CLÁUDIA", "529.982", "52998"]:
            with self.subTest(termo=termo):
                resposta = self.client.get(reverse("familias"), {"q": termo})
                self.assertContains(resposta, "1 família encontrada")

    def test_cadastrar_familia_pela_tela(self):
        resposta = self.client.post(reverse("familias"), {
            "nome_responsavel": "José Lima", "cpf": CPF_B, "telefone": "", "pessoas": 2,
        }, follow=True)
        self.assertContains(resposta, "cadastrada com sucesso")
        self.assertTrue(Familia.objects.filter(cpf=CPF_B).exists())

    def test_cadastro_invalido_mostra_erro(self):
        resposta = self.client.post(reverse("familias"), {
            "nome_responsavel": "José Lima", "cpf": "123", "telefone": "", "pessoas": 2,
        })
        self.assertContains(resposta, "CPF inválido")
        self.assertContains(resposta, 'aria-invalid="true"')

    def test_registrar_entrega_pela_tela(self):
        url = reverse("registrar_entrega", args=[self.familia.pk])
        resposta = self.client.post(url, {"q": "claudia"}, follow=True)
        self.assertContains(resposta, "Entrega registrada para Cláudia Regina.")
        self.assertContains(resposta, "Já retirou em")
        resposta = self.client.post(url, follow=True)
        self.assertContains(resposta, "já retirou a cesta deste mês")
        self.assertEqual(Entrega.objects.count(), 1)

    def test_entrega_exige_post(self):
        url = reverse("registrar_entrega", args=[self.familia.pk])
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_cadastrar_produto_gera_entrada(self):
        self.client.post(reverse("estoque"), {
            "acao": "produto", "produto-nome": "Arroz", "produto-unidade": "pct",
            "produto-quantidade": 12, "produto-validade": "", "produto-quantidade_por_cesta": 1,
        })
        produto = Produto.objects.get(nome="Arroz")
        self.assertEqual(produto.quantidade, 12)
        self.assertEqual(produto.movimentacoes.get().tipo, MovimentacaoEstoque.ENTRADA)

    def test_agendar_plantao_duplicado(self):
        voluntario = Voluntario.objects.create(nome="Marlene")
        dados = {"acao": "plantao", "plantao-voluntario": voluntario.pk,
                 "plantao-data": "2026-12-10", "plantao-turno": Plantao.MANHA}
        self.client.post(reverse("voluntarios"), dados)
        resposta = self.client.post(reverse("voluntarios"), dados)
        self.assertContains(resposta, "já está escalado")
        self.assertEqual(Plantao.objects.count(), 1)

    def test_relatorio_mes_invalido_usa_mes_atual(self):
        resposta = self.client.get(reverse("relatorios"), {"mes": "2026-13"})
        self.assertEqual(resposta.status_code, 200)


class SaudeTest(TestCase):
    def test_saude_responde_sem_login(self):
        resposta = self.client.get(reverse("saude"))
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json()["status"], "ok")
        self.assertEqual(resposta.json()["banco"], "ok")
        self.assertIn("no-cache", resposta["Cache-Control"])

    def test_saude_avisa_banco_fora_do_ar(self):
        with mock.patch("atendimento.views.connection.cursor", side_effect=Exception("sem banco")):
            with self.assertLogs("atendimento.views", level="ERROR"):
                resposta = self.client.get(reverse("saude"))
        self.assertEqual(resposta.status_code, 503)
        self.assertEqual(resposta.json()["banco"], "indisponivel")

    def test_pagina_404_amigavel(self):
        resposta = self.client.get("/nao-existe/")
        self.assertEqual(resposta.status_code, 404)
        self.assertContains(resposta, "Página não encontrada", status_code=404)

    def test_saude_aceita_so_get(self):
        self.assertEqual(self.client.post(reverse("saude")).status_code, 405)


@mock.patch.dict("os.environ", {"DEMO_SENHA": "senha-de-teste-123"})
class DadosDeExemploTest(TestCase):
    def test_popular_exemplo(self):
        call_command("popular_exemplo", forcar=True, stdout=StringIO())
        self.assertEqual(Familia.objects.count(), 6)
        self.assertEqual(Entrega.objects.count(), 2)
        self.assertEqual(Plantao.objects.count(), 4)
        self.assertTrue(self.client.login(username="voluntario", password="senha-de-teste-123"))

    def test_se_vazio_nao_apaga_dados_existentes(self):
        Familia.objects.create(nome_responsavel="Família real", cpf=CPF_A)
        call_command("popular_exemplo", se_vazio=True, stdout=StringIO())
        self.assertEqual(list(Familia.objects.values_list("nome_responsavel", flat=True)), ["Família real"])

    def test_se_vazio_cria_dados_em_banco_novo(self):
        call_command("popular_exemplo", se_vazio=True, stdout=StringIO())
        self.assertEqual(Familia.objects.count(), 6)

    def test_producao_sem_senha_definida_falha(self):
        with mock.patch.dict("os.environ", {"DEMO_SENHA": ""}):
            with self.assertRaises(CommandError):
                call_command("popular_exemplo", forcar=True, stdout=StringIO())
