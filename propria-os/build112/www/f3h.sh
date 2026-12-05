#!/bin/sh
# f3h (root): sonda de ioctls no /dev/sdb - pequenos x grandes.
R=/tmp/res-f3h.txt; : > $R
cat > /tmp/sonda.propria <<'PEOF'
seja fd = abrir("/dev/sdb", "leitura")
tentar {
  seja r = ioctl(fd, 4712, empacotar("<I", 0))
  mostre "BLKSSZGET(4712)=" + desempacotar("<I", r)[0]
} erro {
  mostre "BLKSSZGET ERRO " + mensagem_erro
}
tentar {
  seja r = ioctl(fd, 2148037746, empacotar("<Q", 0))
  mostre "BLKGETSIZE64(literal)=" + desempacotar("<Q", r)[0]
} erro {
  mostre "BLKGETSIZE64(literal) ERRO " + mensagem_erro
}
seja NUM = 2147483648 + 4722
tentar {
  seja r = ioctl(fd, NUM, empacotar("<Q", 0))
  mostre "BLKGETSIZE64(calculado)=" + desempacotar("<Q", r)[0]
} erro {
  mostre "BLKGETSIZE64(calculado) ERRO " + mensagem_erro
}
fechar_fd(fd)
mostre "SONDA-FIM"
PEOF
/opt/propria/propria-c /tmp/sonda.propria >> $R 2>&1
echo "FIM-F3H" >> $R
