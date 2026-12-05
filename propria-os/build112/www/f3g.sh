#!/bin/sh
# f3g (root): diagnostico do BLKGETSIZE64 em /dev/sdb.
R=/tmp/res-f3g.txt; : > $R
echo "blockdev:" >> $R
blockdev --getsize64 /dev/sdb >> $R 2>&1
echo "python:" >> $R
python3 - >> $R 2>&1 <<'PYEOF'
import os, fcntl, struct
fd = os.open("/dev/sdb", os.O_RDONLY)
try:
    buf = fcntl.ioctl(fd, 0x80081272, struct.pack("Q", 0), True)
    print("PY BLKGETSIZE64 =", struct.unpack("Q", buf)[0])
except OSError as e:
    print("PY BLKGETSIZE64 erro:", e.errno, e.strerror)
os.close(fd)
PYEOF
echo "propria:" >> $R
cat > /tmp/tamanho.propria <<'PEOF'
importar "/opt/propria/modulos/disco.propria"
tentar {
  mostre "TAM sdb=" + disco_tamanho_bytes("/dev/sdb")
} erro {
  mostre "TAM sdb ERRO " + mensagem_erro
}
tentar {
  seja fd = abrir("/dev/sdb", "leitura")
  seja r = ioctl(fd, 2148037746, empacotar("<Q", 0))
  mostre "IOCTL direto=" + desempacotar("<Q", r)[0]
  fechar_fd(fd)
} erro {
  mostre "IOCTL direto ERRO " + mensagem_erro
}
PEOF
/opt/propria/propria-c /tmp/tamanho.propria >> $R 2>&1
echo "FIM-F3G" >> $R
