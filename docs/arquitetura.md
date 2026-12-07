# Arquitetura do Sistema Mãos Solidárias

## 1. Visão geral

O projeto é um sistema web para organizar o cadastro de famílias, as entregas de cestas básicas e o estoque de alimentos.

## 2. Arquitetura escolhida

É utilizada uma arquitetura monolítica, organizada em três camadas:

- Apresentação: telas e formulários utilizados pelos voluntários.
- Regras de negócio: validação dos cadastros, entregas e estoque.
- Persistência: armazenamento das informações no banco de dados.

## 3. Tecnologias utilizadas

- Python 3.12
- Django 5.2 LTS
- HTML5, CSS3 e JavaScript, com CSS próprio. O Bootstrap foi dispensado para manter a interface leve e ter controle total do alto contraste e do tamanho do texto.
- PostgreSQL em produção e SQLite em desenvolvimento

## 4. Organização dos dados

O sistema tem seis entidades:

- Família: informações necessárias ao atendimento.
- Entrega: registro das cestas distribuídas.
- Produto: alimentos disponíveis no estoque, com validade e quantidade usada em cada cesta.
- Movimentação de Estoque: entradas e saídas de produtos.
- Voluntário: pessoas da equipe.
- Plantão: escala de voluntários por dia e turno.

## 5. Regras principais

- Cada família poderá receber uma cesta por mês.
- O sistema deverá impedir entregas duplicadas.
- As entregas deverão respeitar a disponibilidade do estoque.
- O acesso às informações será restrito a usuários autorizados.

## 6. Segurança e acessibilidade

O sistema deverá utilizar autenticação, validação de dados e proteção das informações cadastradas.

A interface será responsiva, com botões grandes, textos legíveis e mensagens de erro compreensíveis.

## 7. Objetivo social

O projeto está alinhado ao ODS 2 - Fome Zero e Agricultura Sustentável, buscando melhorar a organização da distribuição de alimentos e reduzir desperdícios.
