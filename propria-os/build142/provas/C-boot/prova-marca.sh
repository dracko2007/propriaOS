#!/bin/sh
# Prova (d) da frente C: roda o marca-boot.sh REAL entregue num
# cenario fixture e confere:
#   1. as linhas nascem no formato "<uptime> <etapa> inicio" e
#      "<uptime> <etapa> fim <dur>" em /tmp/boot-tempos.log
#      (sem o disco de dados montado, o alvo e o /tmp, como no
#      desenho pre-mount do 00-dados). As etapas da prova sao
#      03-expandir/90-desktop: a promocao pos-mount e exclusiva
#      do 00-dados e apagaria o arquivo /tmp ao fim da marca;
#   2. com o destino do log quebrado (o caminho do log vira um
#      diretorio, o append falha), o starter continua e sai 0;
#   3. com o marca-boot.sh AUSENTE, o padrao de source guardado
#      usado nos starters tambem nao quebra: continua e sai 0.
MARCA=$(cd "$(dirname "$0")/../../comp-servicos" && pwd)/opt/propria/sistema/marca-boot.sh
FALHA=0
rm -f /tmp/boot-tempos.log

# --- 1. formato das linhas
sh -c '
  . "$1"
  marca_inicio 03-expandir 2>/dev/null
  marca_fim 03-expandir 2>/dev/null
  marca_inicio 90-desktop 2>/dev/null
  marca_fim 90-desktop 2>/dev/null
' _ "$MARCA"
echo "conteudo de /tmp/boot-tempos.log:"
cat /tmp/boot-tempos.log
grep -Eq '^[0-9]+\.[0-9]+ 03-expandir inicio$' /tmp/boot-tempos.log \
  && echo "ok: linha de inicio no formato" \
  || { echo "FALHA: formato da linha de inicio"; FALHA=1; }
grep -Eq '^[0-9]+\.[0-9]+ 03-expandir fim [0-9]+\.[0-9]+$' /tmp/boot-tempos.log \
  && echo "ok: linha de fim no formato (com duracao)" \
  || { echo "FALHA: formato da linha de fim"; FALHA=1; }
grep -Eq '^[0-9]+\.[0-9]+ 90-desktop fim [0-9]+\.[0-9]+$' /tmp/boot-tempos.log \
  && echo "ok: segunda etapa tambem marcada" \
  || { echo "FALHA: segunda etapa"; FALHA=1; }

# --- 2. destino do log quebrado: o starter continua e sai 0
rm -f /tmp/boot-tempos.log
mkdir /tmp/boot-tempos.log
sh -c '
  . "$1"
  marca_inicio 00-dados 2>/dev/null
  echo "starter continuou apos a marca quebrada"
  marca_fim 00-dados 2>/dev/null
  echo "starter chegou ao fim"
' _ "$MARCA"
RC=$?
rmdir /tmp/boot-tempos.log
[ "$RC" = 0 ] && echo "ok: log quebrado nao quebra o starter (exit 0)" \
  || { echo "FALHA: starter saiu $RC com o log quebrado"; FALHA=1; }

# --- 3. marca-boot.sh ausente: o source guardado nao quebra
sh -c '
  [ -f /opt/propria/sistema/marca-boot.sh ] && . /opt/propria/sistema/marca-boot.sh
  marca_inicio 00-dados 2>/dev/null
  echo "starter continuou sem o marca-boot.sh"
  marca_fim 00-dados 2>/dev/null || true
'
RC=$?
[ "$RC" = 0 ] && echo "ok: sem marca-boot.sh o starter segue e sai 0" \
  || { echo "FALHA: starter saiu $RC sem o marca-boot.sh"; FALHA=1; }

rm -f /tmp/boot-tempos.log
[ "$FALHA" = 0 ] && echo "PROVA (d) PASSOU" || echo "PROVA (d) FALHOU"
exit $FALHA
