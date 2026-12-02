#!/bin/sh
# Propria OS 9.1.1 - instalador: ponto de entrada da LOGICA.
# Uso: instalar.sh <arquivo-de-plano>
# E o mesmo caminho do MODO DE TESTE (sem GUI) e da GUI
# (apps/instalador.propria), que so monta o plano e acompanha o
# arquivo de status indicado no plano (padrao:
# /tmp/instalador-status.txt). Ver instalar.py para o formato do
# plano e as regras de seguranca (flag confirmar_destruicao).
exec python3 /opt/propria/sistema/instalador/instalar.py "$1"
