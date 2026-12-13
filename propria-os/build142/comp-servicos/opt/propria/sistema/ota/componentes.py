# componentes.py - sombreamento de componentes do Propria OS 9.0.
# Roda no boot via 02-componentes.start, DEPOIS do aplicador OTA e
# ANTES de qualquer servico (05+), do console e do desktop.
#
# Para cada componente em dados/.sistema/componentes/<nome>/, copia os
# arquivos da arvore do componente (caminhos relativos a raiz do
# sistema) sobre os caminhos correspondentes da imagem. E o unico
# mecanismo de sombreamento do sistema: motor, shell, desktop,
# servicos e apps passam todos por aqui.
#
# build142: sombreamento incremental (ver copiar_arquivo) e tempo
# por componente no ota.log (linha boot-tempos).
#
# build107/M2: cada componente pode trazer um removidos.txt na
# raiz da sua arvore - um caminho relativo por linha (# comenta).
# Os caminhos listados sao APAGADOS da raiz depois da copia: e o
# unico jeito de aposentar um arquivo que so existe na IMAGEM
# (um .start ou script obsoleto) sem assar imagem nova. Travas
# contra acidente (componente e pacote assinado; a trava e contra
# erro de digitacao, nao contra componente malicioso):
#   - so caminho relativo, normalizado, sem "..", sem vazio;
#   - recusados: proc/, sys/, dev/, run/ e os metadados do
#     proprio componente (versao.txt, removidos.txt);
#   - territorio: o diretorio PAI do alvo tem de ser um diretorio
#     onde o proprio componente entrega arquivos (o componente
#     so aposenta arquivo de diretorio que ele mesmo povoa);
#   - realpath (build108/L): imediatamente antes de apagar,
#     o DIRETORIO PAI resolvido tem de ser identico ao pai
#     logico (diretorio-symlink no caminho recusa); o arquivo
#     listado nunca e resolvido - pode ser um symlink
#     obsoleto, e remove-lo apaga so o link;
#   - so apaga arquivo ou symlink - nunca diretorio;
#   - toda remocao vai para o log de eventos do OTA.
import os, shutil, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ota_comum import COMPONENTES, dados_montados, log

METADADOS = ("versao.txt", "removidos.txt")
PREFIXOS_PROIBIDOS = ("proc", "sys", "dev", "run")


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
    da origem, entao a comparacao e estavel entre boots: boot
    normal vira varredura de stat, nao copia da arvore inteira).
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


def caminho_remocao_valido(rel, dirs_com_arquivo):
    """Valida um caminho de removidos.txt. Devolve (ok, motivo)."""
    if not rel or rel != rel.strip():
        return False, "vazio ou com espacos nas pontas"
    if os.path.isabs(rel):
        return False, "caminho absoluto"
    norm = os.path.normpath(rel)
    if norm != rel or norm in (".", "..") or \
            norm.startswith("../") or "/../" in norm or \
            norm.startswith(".."):
        return False, "caminho nao normalizado ou com '..'"
    if norm in METADADOS:
        return False, "metadado do componente"
    if norm.split("/")[0] in PREFIXOS_PROIBIDOS:
        return False, "prefixo virtual proibido"
    pai = os.path.dirname(norm)
    if pai not in dirs_com_arquivo:
        return False, "fora do territorio do componente " \
                      "(pai '%s' nao recebe arquivos dele)" % pai
    return True, ""


def aplicar_removidos(base, nome, dirs_com_arquivo):
    """Le removidos.txt do componente e apaga os alvos da raiz.
    Devolve o numero de arquivos removidos."""
    caminho = os.path.join(base, "removidos.txt")
    if not os.path.isfile(caminho):
        return 0
    removidos = 0
    with open(caminho) as f:
        linhas = f.read().splitlines()
    for linha in linhas:
        rel = linha.strip()
        if not rel or rel.startswith("#"):
            continue
        ok, motivo = caminho_remocao_valido(rel, dirs_com_arquivo)
        if not ok:
            log("componente %s: remocao RECUSADA de '%s' (%s)"
                % (nome, rel, motivo))
            print("ota: componente %s: remocao recusada de %s (%s)"
                  % (nome, rel, motivo))
            continue
        alvo = os.path.join("/", rel)
        if os.path.isdir(alvo) and not os.path.islink(alvo):
            log("componente %s: remocao RECUSADA de '%s' "
                "(e diretorio)" % (nome, rel))
            continue
        # build108/L (segunda revisao externa + adendo):
        # re-checagem com realpath IMEDIATAMENTE antes de
        # apagar - mas resolvendo SO O DIRETORIO PAI, nunca o
        # arquivo listado. Motivo: as validacoes de texto nao
        # veem DIRETORIO-symlink no caminho (ex.: 'opt/
        # propria/sistema/atalho/passwd' com 'atalho' -> /etc
        # apagaria /etc/passwd); ja o arquivo listado PODE ser
        # ele mesmo um symlink obsoleto a aposentar - resolver
        # o arquivo seguiria o destino e bloquearia a remocao
        # legitima do link. Regra: o pai RESOLVIDO tem de ser
        # identico ao pai logico; o componente final pode ser
        # arquivo ou symlink (remover nao segue o alvo).
        if os.path.lexists(alvo):
            pai_logico = os.path.join("/", os.path.dirname(rel))
            pai_resolvido = os.path.realpath(
                os.path.dirname(alvo))
            if pai_resolvido != pai_logico:
                log("componente %s: remocao RECUSADA de '%s' "
                    "(diretorio pai resolvido '%s' difere do "
                    "logico '%s' - diretorio-symlink no caminho)"
                    % (nome, rel, pai_resolvido, pai_logico))
                print("ota: componente %s: remocao recusada de "
                      "%s (diretorio-symlink no caminho)"
                      % (nome, rel))
                continue
        if os.path.lexists(alvo):
            os.remove(alvo)
            removidos += 1
            log("componente %s: removido da raiz: %s" % (nome, rel))
            print("ota: componente %s: removido %s" % (nome, rel))
    return removidos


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
        dirs_com_arquivo = set()
        for raiz, _dirs, arquivos in os.walk(base):
            for arq in arquivos:
                rel_arq = os.path.relpath(os.path.join(raiz, arq),
                                          base)
                if rel_arq in METADADOS:
                    continue  # metadado do componente, nao vai para a raiz
                dirs_com_arquivo.add(os.path.dirname(rel_arq))
                origem = os.path.join(raiz, arq)
                if copiar_arquivo(origem, os.path.join("/", rel_arq)):
                    copiados += 1
                else:
                    pulados += 1
                n += 1
        removidos = aplicar_removidos(base, nome, dirs_com_arquivo)
        try:
            with open(os.path.join(base, "versao.txt")) as f:
                versao = f.read().strip()
        except OSError:
            versao = "?"
        log("componente sombreado: %s %s (%d arquivos sobre a imagem,"
            " %d removidos)" % (nome, versao, n, removidos))
        # build142: tempo do sombreamento deste componente e o
        # placar do incremental (copiados x pulados) no ota.log.
        log("boot-tempos: componentes/%s levou %.1fs (uptime %.1fs);"
            " copiados %d, pulados %d"
            % (nome, time.time() - _t0, _uptime(), copiados, pulados))
        print("ota: componente %s %s aplicado sobre a imagem" % (nome, versao))
    return 0


if __name__ == "__main__":
    sys.exit(main())
