#!/bin/sh
# MODO TESTE - somente para diagnostico em maquina virtual.
# Roda o shell em Propria uma vez e depois cai para um shell root.
cd /opt/propria || exit 1
clear 2>/dev/null
./propria-c sistema/propria_os.propria
echo ""
echo "MODO TESTE - shell root para diagnostico"
exec /bin/sh -l
