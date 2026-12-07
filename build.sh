#!/usr/bin/env bash
# Script de build usado pelo Render a cada deploy.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
# Cria os dados de demonstração só na primeira vez (banco vazio).
python manage.py popular_exemplo --se-vazio
