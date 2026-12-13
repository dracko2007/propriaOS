# componentes.py - sombreamento de componentes do Propria OS 9.0.
# Roda no boot via 02-componentes.start, DEPOIS do aplicador OTA e
# ANTES de qualquer servico (05+), do console e do desktop.
#
# Para cada componente em dados/.sistema/componentes/<nome>/, copia os
# arquivos da arvore do componente (caminhos relativos a raiz do
# sistema) sobre os caminhos correspondentes da imagem. E o unico
# mecanismo de sombreamento do sistema: motor, shell, desktop,
# servicos e apps passam todos por aqui.
import os, shutil, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ota_comum import COMPONENTES, dados_montados, log


def _uptime():
    # build142 (investigacao de boot): segundos desde o boot do
    # kernel, para o boot-tempos dizer onde o tempo pre-login
    # vai no hardware real em vez de estimativa.
    try:
        with open("/proc/uptime") as f:
            return float(f.read().split()[0])
    except (OSError, ValueError, IndexError):
        return -1.0


def copiar_arquivo(origem, destino):
    """Copia origem sobre destino. Devolve True se copiou,
    False se pulou. build142: sombreamento incremental - se o
    destino ja e um arquivo comum com o mesmo tamanho e o mesmo
    mtime da origem, a copia e pulada (o copy2 preserva o mtime
    da origem, entao a comparacao e estavel entre boots).
    Symlink de origem continua recriado como hoje; destino que e
    symlink com origem comum e substituido pelo arquivo (o
    copy2 escreveria atraves do link)."""
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    if os.path.islink(origem):
        if os.path.lexists(destino):
            os.remove(destino)
        os.symlink(os.readlink(origem), destino)
        return True
    if os.path.islink(destino):
        os.remove(destino)
    elif os.path.isfile(destino):
        so = os.stat(origem)
        sd = os.stat(destino)
        if so.st_size == sd.st_size and \
                so.st_mtime_ns == sd.st_mtime_ns:
            return False
    shutil.copy2(origem, destino)
    return True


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
        _t0 = time.time()
        n = 0
        copiados = 0
        pulados = 0
        for raiz, _dirs, arquivos in os.walk(base):
            for arq in arquivos:
                if os.path.relpath(os.path.join(raiz, arq), base) == "versao.txt":
                    continue  # metadado do componente, nao vai para a raiz
                origem = os.path.join(raiz, arq)
                rel = os.path.relpath(origem, base)
                if copiar_arquivo(origem, os.path.join("/", rel)):
                    copiados += 1
                else:
                    pulados += 1
                n += 1
        try:
            with open(os.path.join(base, "versao.txt")) as f:
                versao = f.read().strip()
        except OSError:
            versao = "?"
        log("componente sombreado: %s %s (%d arquivos sobre a imagem)"
            % (nome, versao, n))
        # build142: tempo do sombreamento deste componente e o
        # placar do incremental (copiados x pulados) no ota.log.
        log("boot-tempos: componentes/%s levou %.1fs (uptime %.1fs);"
            " copiados %d, pulados %d"
            % (nome, time.time() - _t0, _uptime(), copiados, pulados))
        print("ota: componente %s %s aplicado sobre a imagem" % (nome, versao))
    return 0


if __name__ == "__main__":
    sys.exit(main())
