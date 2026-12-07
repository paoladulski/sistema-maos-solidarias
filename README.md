# Sistema Mãos Solidárias

Sistema web para a Associação Mãos Solidárias do Jardim Esperança organizar o cadastro de famílias, o registro de entregas de cestas básicas e o controle do estoque de alimentos. O projeto está alinhado ao ODS 2 (Fome Zero e Agricultura Sustentável), meta 2.1.

## Funcionalidades

- **Painel do mês**: famílias atendidas, cestas distribuídas, famílias que ainda não retiraram, pessoas beneficiadas, alertas de validade do estoque e próximos plantões de voluntários.
- **Famílias**: busca por nome (com ou sem acento) ou CPF, cadastro com validação de CPF e registro da entrega da cesta em um clique.
- **Regra de uma cesta por mês**: o sistema bloqueia uma segunda entrega para a mesma família no mesmo mês, inclusive no banco de dados.
- **Estoque**: cadastro de produtos com validade, entradas (doações) e saídas (perdas). Cada entrega dá baixa automática nos itens que compõem a cesta, e o sistema impede a entrega se faltar produto ou se algum estiver vencido.
- **Voluntários**: cadastro da equipe e escala de plantões por dia e turno.
- **Relatórios**: resumo de qualquer mês, lista de entregas e de famílias que ainda não retiraram, com opção de impressão.
- **Acesso restrito**: todas as telas exigem login.

## Acessibilidade

- Botões **A−** e **A+** para ajustar o tamanho do texto, e modo **Alto contraste**. As escolhas ficam salvas no navegador.
- Layout responsivo, pensado primeiro para celular.
- Botões grandes, foco visível no teclado e link para pular direto ao conteúdo.
- Estados nunca dependem só de cor: os selos sempre dizem o que significam (por exemplo, "Vencido em 04/12/2026" e "Já retirou em 07/12/2026").
- Mensagens de erro ligadas aos campos do formulário, para leitores de tela.

## Tecnologias

- Python 3.12 e Django 5.2 LTS
- HTML5, CSS3 e um pouco de JavaScript, sem frameworks de interface
- SQLite em desenvolvimento e PostgreSQL em produção

## Como rodar localmente

Pré-requisito: Python 3.12 ou mais novo.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py popular_exemplo
python manage.py runserver
```

Acesse http://localhost:8000.

O comando `popular_exemplo` **apaga os dados de atendimento** e cria dados fictícios para demonstração: 6 famílias, estoque, voluntários e o usuário `voluntario` com a senha `maos-solidarias-demo`. Essa senha serve só para testes locais. Em produção, a senha vem da variável `DEMO_SENHA`.

Para criar um usuário de verdade, use o comando abaixo. A área administrativa do Django fica em `/admin/`.

```bash
python manage.py createsuperuser
```

## Testes

```bash
python manage.py test
```

Os testes cobrem a validação de CPF, a regra de uma cesta por mês, a baixa e a falta de estoque, os alertas de validade, os indicadores do mês e o funcionamento das telas. Eles rodam automaticamente no GitHub Actions a cada push e pull request.

## Deploy e monitoramento

A aplicação é publicada no Render, com PostgreSQL, a partir do `render.yaml`. A disponibilidade é monitorada pelo endpoint `/saude/`, pela verificação de saúde do Render, por um monitor externo no UptimeRobot e por um workflow agendado no GitHub Actions. Esse workflow abre uma issue de incidente quando o sistema cai e a fecha quando ele volta. O passo a passo está em [docs/deploy-e-monitoramento.md](docs/deploy-e-monitoramento.md).

Variáveis de ambiente:

| Variável | Uso |
| --- | --- |
| `DJANGO_DEBUG` | `0` em produção |
| `DJANGO_SECRET_KEY` | chave secreta, obrigatória com DEBUG desligado |
| `DJANGO_ALLOWED_HOSTS` | domínios permitidos, separados por vírgula (no Render, o domínio é liberado sozinho) |
| `DATABASE_URL` | conexão com o PostgreSQL. Alternativa: `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST` e `POSTGRES_PORT`. Sem nenhuma delas, o sistema usa SQLite |
| `DEMO_SENHA` | senha do usuário de demonstração em produção |

## Estrutura

```
config/               configurações do projeto Django
atendimento/
  models.py           famílias, entregas, produtos, movimentações, voluntários e plantões
  services.py         regras de negócio (entregas, estoque, indicadores)
  forms.py            formulários e validações
  views.py            telas
  templates/          páginas HTML
  static/             CSS e JavaScript de acessibilidade
  tests.py            testes automatizados
docs/                 requisitos, arquitetura, deploy e monitoramento
render.yaml           configuração do deploy no Render
build.sh              script de build do deploy
```
