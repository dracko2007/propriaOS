#!/bin/sh
# seed2.sh - roda no guest (root, via xterm): semeia as fixtures
# da fase 2 e o atualizar.conf; devolve o resultado por PUT.
D=/opt/propria/dados
R=/tmp/res-seed2.txt
{
echo "== atualizar.conf"
printf 'repositorio=http://10.0.2.2:8899\n' > $D/.config/atualizar.conf
cat $D/.config/atualizar.conf
echo "== fixtures de dias"
mkdir -p $D/.sistema/logs
printf '2026-11-28 09:00:00 | sessao | console | inicio | shell do Propria OS\n2026-11-28 09:05:00 | desktop | terminal | abrir | \n2026-11-28 09:07:00 | seguranca | ssh | login-recusado | usuario admin de 10.0.2.55\n2026-11-28 09:09:00 | sistema | app-instalador | erro | Falha de teste semeada\n' > $D/.sistema/logs/2026-11-28.log
printf '2026-11-29 10:00:00 | shell | console | comando | versao (ok)\n2026-11-29 10:02:00 | desktop | bandeja-som | volume-mais | \n' > $D/.sistema/logs/2026-11-29.log
printf '2026-12-01 08:00:00 | sessao | console | inicio | shell do Propria OS\n2026-12-01 08:03:00 | sistema | atualizar | aplicada | manifesto 9 (semeado)\n' > $D/.sistema/logs/2026-12-01.log
ls -l $D/.sistema/logs/
echo "== fixture secdb"
mkdir -p $D/.sistema/secdb
printf '{"packages":[{"pkg":{"name":"busybox","secfixes":{"999.0":["CVE-2026-0001"]}}}]}' > $D/.sistema/secdb/main.json
printf '{"packages":[]}' > $D/.sistema/secdb/community.json
date '+%Y-%m-%d %H:%M:%S' > $D/.sistema/secdb/secdb-data.txt
cat $D/.sistema/secdb/secdb-data.txt
echo "SEED2-FIM"
} > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-seed2.txt
