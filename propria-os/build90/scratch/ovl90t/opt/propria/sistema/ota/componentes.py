# componentes.py - sombreamento de componentes do Propria OS 9.0.
# Roda no boot via 02-componentes.start, DEPOIS do aplicador OTA e
# ANTES de qualquer servico (05+), do console e do desktop.
#
# Para cada componente em dados/.sistema/componentes/<nome>/, copia os
# arquivos da arvore do componente (caminhos relativos a raiz do
# sistema) sobre os caminhos correspondentes da imagem. E o unico
# mecanismo de sombreamento do sistema: motor, shell, desktop,
# servicos e apps passam todos por aqui.
import os, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ota_comum import COMPONENTES, dados_montados, log


def copiar_arquivo(origem, destino):
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    if os.path.islink(origem):
        if os.path.lexists(destino):
            os.remove(destino)
        os.symlink(os.readlink(origem), destino)
        return
    shutil.copy2(origem, destino)


def main():
    if not dados_montados():
        print("ota: disco de dados nao montado; componentes da imagem valem")
        return 0
    if not os.path.isdir(COMPONENTES):
        print("ota: nenhum componente no disco de dados; valem os da imagem")
        return 0
    for nome in sorted(os.listdir(COMPONENTES)):
        base = os.path.join(COMPONENTES, nome)
        if not os.path.isdir(base):
            continue
        n = 0
        for raiz, _dirs, arquivos in os.walk(base):
            for arq in arquivos:
                if os.path.relpath(os.path.join(raiz, arq), base) == "versao.txt":
                    continue  # metadado do componente, nao vai para a raiz
                origem = os.path.join(raiz, arq)
                rel = os.path.relpath(origem, base)
                copiar_arquivo(origem, os.path.join("/", rel))
                n += 1
        try:
            with open(os.path.join(base, "versao.txt")) as f:
                versao = f.read().strip()
        except OSError:
            versao = "?"
        log("componente sombreado: %s %s (%d arquivos sobre a imagem)"
            % (nome, versao, n))
        print("ota: componente %s %s aplicado sobre a imagem" % (nome, versao))
    return 0


if __name__ == "__main__":
    sys.exit(main())
