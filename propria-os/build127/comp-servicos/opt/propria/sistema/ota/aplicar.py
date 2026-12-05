# aplicar.py - aplicador OTA do Propria OS 9.0 (roda no boot, via
# 01-atualizar.start, logo apos o 00-dados montar o disco de dados).
#
# Responsabilidades:
#   1. Se o boot anterior aplicou uma atualizacao e o shell nunca
#      marcou boot-ok, conta o boot falho; com 2 boots falhos, faz
#      ROLLBACK para dados/.sistema/anteriores/.
#   2. Se ha dados/.sistema/pendentes/pendentes.json, aplica: backup
#      da versao ativa para anteriores/, extrai o pacote para
#      dados/.sistema/componentes/<nome>/, limpa os pendentes e marca
#      aguardando-boot-ok com boots-falhos=1.
# O shell Propria marca boot-ok ao subir (zera o contador e apaga a
# marca). Todo o historico vai para dados/.sistema/ota.log.
#
# build118 (SPEC-progresso): cada componente aplicado anuncia
# "componente N de M (NN%)" no console do boot e no ota.log - a
# fracao e a contagem de componentes do plano, nunca inventada.
# Este arquivo chega via componente servicos: como o
# 01-atualizar.start roda ANTES do 02-componentes sombrear os
# componentes, a versao nova deste aplicador vale a partir do
# boot SEGUINTE ao da aplicacao do servicos (a desta rodada ja
# anuncia o progresso com o formato do log existente).
import json, os, shutil, sys, tarfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ota_comum import (AGUARDANDO, ANTERIORES, COMPONENTES, DADOS,
                       IMAGEM_COMPONENTES, PENDENTES, SIS, dados_montados,
                       gravar_contador, ler_contador, log)


def versao_de(diretorio):
    try:
        with open(os.path.join(diretorio, "versao.txt")) as f:
            return f.read().strip()
    except OSError:
        return "?"


def copiar_arvore(origem, destino):
    if os.path.exists(destino):
        shutil.rmtree(destino)
    shutil.copytree(origem, destino, symlinks=True)


def fazer_rollback():
    restaurados = []
    if os.path.isdir(ANTERIORES):
        for nome in sorted(os.listdir(ANTERIORES)):
            origem = os.path.join(ANTERIORES, nome)
            if not os.path.isdir(origem):
                continue
            copiar_arvore(origem, os.path.join(COMPONENTES, nome))
            restaurados.append("%s %s" % (nome, versao_de(origem)))
            shutil.rmtree(origem)
    gravar_contador(0)
    if os.path.exists(AGUARDANDO):
        os.remove(AGUARDANDO)
    if os.path.isdir(PENDENTES):
        shutil.rmtree(PENDENTES)
    log("ROLLBACK executado: componentes restaurados: %s"
        % (", ".join(restaurados) or "nenhum"))


def aplicar_pendentes():
    plano_arq = os.path.join(PENDENTES, "pendentes.json")
    with open(plano_arq) as f:
        plano = json.load(f)
    comps = plano.get("componentes", {})
    os.makedirs(COMPONENTES, exist_ok=True)
    os.makedirs(ANTERIORES, exist_ok=True)
    aplicados = []
    total = len(comps)
    for idx, nome in enumerate(sorted(comps), 1):
        info = comps[nome]
        log("aplicando componente %d de %d (%d%%): %s %s"
            % (idx, total, (idx - 1) * 100 // total, nome,
               info.get("versao", "?")))
        pacote = os.path.join(PENDENTES, info["arquivo"])
        if not os.path.isfile(pacote):
            log("ERRO: pacote pendente nao encontrado: %s" % pacote)
            continue
        # Backup da versao ativa (disco de dados, senao a da imagem).
        ativo = os.path.join(COMPONENTES, nome)
        imagem = os.path.join(IMAGEM_COMPONENTES, nome)
        fonte_backup = ativo if os.path.isdir(ativo) else imagem
        if os.path.isdir(fonte_backup):
            copiar_arvore(fonte_backup, os.path.join(ANTERIORES, nome))
        # Extrai para uma pasta temporaria e troca de uma vez.
        tmp = os.path.join(SIS, "extraindo-" + nome)
        if os.path.exists(tmp):
            shutil.rmtree(tmp)
        os.makedirs(tmp)
        # build126 (Frente 2): extracao CONTADA arquivo a
        # arquivo - o progresso da aplicacao no boot tambem e
        # fracao de verdade (arquivos extraidos/total), nao so
        # a contagem de componentes. Anuncia a cada 10%.
        with tarfile.open(pacote, "r:gz") as t:
            membros = t.getmembers()
            total_arq = len(membros)
            feito = 0
            ultimo_pct = -1
            for m in membros:
                t.extract(m, tmp, filter="data")
                feito += 1
                pct = feito * 100 // total_arq if total_arq else 100
                if pct >= ultimo_pct + 10:
                    ultimo_pct = pct
                    log("extraindo %s: %d de %d arquivos (%d%%)"
                        % (nome, feito, total_arq, pct))
        if not os.path.isfile(os.path.join(tmp, "versao.txt")):
            log("ERRO: pacote de %s sem versao.txt; ignorado" % nome)
            shutil.rmtree(tmp)
            continue
        if os.path.exists(ativo):
            shutil.rmtree(ativo)
        os.rename(tmp, ativo)
        aplicados.append("%s %s" % (nome, versao_de(ativo)))
        log("componente aplicado: %s -> versao %s (backup em anteriores/)"
            " [%d de %d - %d%%]"
            % (nome, versao_de(ativo), idx, total, idx * 100 // total))
    shutil.rmtree(PENDENTES)
    if aplicados:
        gravar_contador(1)
        with open(AGUARDANDO, "w") as f:
            f.write(" ".join(aplicados) + "\n")
        log("atualizacao aplicada (%s); aguardando boot-ok do shell"
            % ", ".join(aplicados))
    return aplicados


def main():
    if not dados_montados():
        print("ota: disco de dados nao montado; aplicador pulado")
        return 0
    os.makedirs(SIS, exist_ok=True)
    # 1. Boot falho do ciclo anterior?
    if os.path.exists(AGUARDANDO):
        n = ler_contador() + 1
        gravar_contador(n)
        log("boot sem boot-ok do ciclo aplicado (boots-falhos=%d)" % n)
        if n >= 2:
            fazer_rollback()
            return 0
    # 2. Ha atualizacao pendente?
    if os.path.isfile(os.path.join(PENDENTES, "pendentes.json")):
        try:
            aplicar_pendentes()
        except Exception as e:  # nunca travar o boot por causa do OTA
            log("ERRO ao aplicar pendentes: %r" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
