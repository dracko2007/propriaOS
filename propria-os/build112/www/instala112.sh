#!/bin/sh
# Instalacao da build112 (fase f1 manual via Terminal live):
# mesmo plano de teste das builds 111/113 + modprobe ext4
# (a rota de kernel direto nao carrega o ext4 sozinha).
modprobe ext4
printf 'disco=sdb\nmodo=livre\nfirmware=ambos\nconfirmar_destruicao=INSTALAR\nconfirmacao=sdb\narquivo_senha=/tmp/senha112.txt\nstatus=/tmp/instalador-status.txt\n' > /tmp/plano112.ini
printf 'senhaTeste112\n' > /tmp/senha112.txt
chmod 600 /tmp/senha112.txt
nohup python3 /opt/propria/sistema/instalador/instalar.py /tmp/plano112.ini > /tmp/inst.log 2>&1 &
echo LANCADO
