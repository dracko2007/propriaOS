#!/usr/bin/env python3
# ota_baixar.py - Propria OS (build126, shell 9.5.11, Frente 2):
# baixa UM componente da atualizacao em pedacos, regravando o
# arquivo de progresso que a janela do desktop acompanha.
#
# Uso:
#   ota_baixar.py <origem> <destino> <base> <total> <componente> <local|remoto>
#
#   origem     caminho local ou URL http(s) do pacote;
#   destino    onde gravar (tmp-ota);
#   base       bytes ja baixados dos componentes anteriores;
#   total      soma dos tamanhos de TODOS os componentes da
#              rodada (o denominador da fracao);
#   componente nome do componente (para o rotulo da janela);
#   modo       "local" copia de um caminho; "remoto" baixa
#              por HTTP(S) seguindo redirecionamentos (o repo
#              OTA vive num release do GitHub).
#
# A cada pedaco (256 KiB), regrava
# dados/.sistema/tmp-ota/progresso.txt (via arquivo temporario
# + rename, para o leitor nunca pegar o arquivo no meio):
#   fase=baixando
#   componente=<nome>
#   baixados=<base + parcial>
#   total=<total>
# O shell NAO le o codigo de saida deste ajudante (o contrato
# de sempre: confere o destino com ls e o sha256 em seguida) -
# um download cortado deixa um arquivo parcial que o sha256
# reprova em voz alta, como ja acontecia com o wget.
import os
import sys
import urllib.request

PROG = "/opt/propria/dados/.sistema/tmp-ota/progresso.txt"


def marcar(componente, baixados, total):
    try:
        tmp = PROG + ".tmp"
        with open(tmp, "w") as f:
            f.write("fase=baixando\ncomponente=%s\nbaixados=%d\ntotal=%d\n"
                    % (componente, baixados, total))
        os.replace(tmp, PROG)
    except OSError:
        pass


def main():
    origem, destino = sys.argv[1], sys.argv[2]
    base, total = int(sys.argv[3]), int(sys.argv[4])
    componente, modo = sys.argv[5], sys.argv[6]
    marcar(componente, base, total)
    lidos = 0
    try:
        if modo == "local":
            fonte = open(origem, "rb")
        else:
            req = urllib.request.Request(
                origem, headers={"User-Agent": "PropriaOS-OTA/9.5.11"})
            fonte = urllib.request.urlopen(req, timeout=60)
        with fonte, open(destino, "wb") as saida:
            while True:
                bloco = fonte.read(262144)
                if not bloco:
                    break
                saida.write(bloco)
                lidos += len(bloco)
                marcar(componente, base + lidos, total)
    except Exception as e:  # o shell reprova pelo sha256/ausencia
        print("ota_baixar: erro: %r" % (e,))
        return 1
    print("ota_baixar: %d bytes" % lidos)
    return 0


if __name__ == "__main__":
    sys.exit(main())
