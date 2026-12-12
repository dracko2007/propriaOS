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
import hashlib, json, os, shutil, sys, tarfile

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


# build140 (auditoria 3.5): o aplicador REVERIFICA o staging
# contra a cadeia ancorada antes de extrair qualquer pacote.
# O indice (dados/.sistema/manifestos/indice.txt, linhas
# "N.json=<sha256 do manifesto>") ancora o manifesto; o
# manifesto ancorado declara o sha256 de cada pacote. Pacote
# cujo sha nao confere com o manifesto ancorado (ou manifesto
# cujo sha nao confere com o indice) = divergencia registrada
# e NADA e aplicado.
def sha256_arq(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(65536), b""):
            h.update(bloco)
    return h.hexdigest()


def shas_ancorados(plano):
    """Devolve {nome: sha256 esperado do pacote} a partir do
    manifesto ANCORADO da versao do plano. Levanta ValueError
    em qualquer divergencia ou elo faltando."""
    versao = plano.get("versao")
    if versao is None:
        raise ValueError("plano sem versao; nada aplicado")
    vt = "%g" % float(versao)
    pasta = os.path.join(SIS, "manifestos")
    indice = {}
    caminho_indice = os.path.join(pasta, "indice.txt")
    if os.path.isfile(caminho_indice):
        with open(caminho_indice) as f:
            for linha in f:
                par = linha.strip().split("=")
                if len(par) == 2 and par[0].strip():
                    indice[par[0].strip()] = par[1].strip()
    nome_man = vt + ".json"
    if nome_man not in indice:
        raise ValueError("manifesto v%s nao esta ancorado no "
                         "indice; nada aplicado" % vt)
    caminho_man = os.path.join(pasta, nome_man)
    if not os.path.isfile(caminho_man):
        raise ValueError("manifesto ancorado %s nao esta no "
                         "disco; nada aplicado" % nome_man)
    if sha256_arq(caminho_man) != indice[nome_man]:
        raise ValueError("DIVERGENCIA: manifesto %s nao confere "
                         "com o sha ancorado no indice; nada "
                         "aplicado" % nome_man)
    with open(caminho_man) as f:
        man = json.load(f)
    esperados = {}
    for nome, info in man.get("componentes", {}).items():
        if "sha256" in info:
            esperados[nome] = info["sha256"]
    return esperados


# build140 (auditoria 1.6): marca de progresso por componente
# em pendentes/aplicados.txt, com fsync apos cada troca. Numa
# reexecucao apos queda no meio do laco, o backup de um
# componente ja marcado NUNCA e refeito (o backup e da versao
# boa, uma unica vez por ciclo).
def ler_aplicados():
    marcados = set()
    caminho = os.path.join(PENDENTES, "aplicados.txt")
    if os.path.isfile(caminho):
        with open(caminho) as f:
            for linha in f:
                nome = linha.strip()
                if nome:
                    marcados.add(nome)
    return marcados


def marcar_aplicado(nome):
    caminho = os.path.join(PENDENTES, "aplicados.txt")
    with open(caminho, "a") as f:
        f.write(nome + "\n")
        f.flush()
        os.fsync(f.fileno())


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
    # build140 (3.5): ANTES de extrair qualquer pacote, conferir
    # o sha256 de TODOS contra o manifesto ancorado. Divergencia
    # em um so pacote recusa o plano inteiro: nada e extraido,
    # nada e aplicado, os pendentes ficam como estao.
    try:
        esperados = shas_ancorados(plano)
    except (ValueError, OSError) as e:
        log("ERRO de integridade do staging: %s" % e)
        return []
    for nome in sorted(comps):
        pacote = os.path.join(PENDENTES, comps[nome]["arquivo"])
        if not os.path.isfile(pacote):
            continue  # o laco abaixo registra a falta, como antes
        if nome not in esperados:
            log("DIVERGENCIA: componente %s sem sha ancorado no "
                "manifesto; nada aplicado" % nome)
            return []
        if sha256_arq(pacote) != esperados[nome]:
            log("DIVERGENCIA: sha256 de %s nao confere com o "
                "manifesto ancorado; nada aplicado"
                % comps[nome]["arquivo"])
            return []
    ja_aplicados = ler_aplicados()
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
        ativo = os.path.join(COMPONENTES, nome)
        # build140 (1.6): componente ja trocado neste ciclo (a
        # marca sobreviveu a queda) e com a versao do plano no
        # lugar: nao refazer NADA dele, muito menos o backup.
        if nome in ja_aplicados and \
                versao_de(ativo) == str(info.get("versao", "")):
            aplicados.append("%s %s" % (nome, versao_de(ativo)))
            log("componente %s ja aplicado neste ciclo (marca em "
                "aplicados.txt); backup preservado" % nome)
            continue
        # Backup da versao ativa (disco de dados, senao a da
        # imagem). Pulado se o componente ja tem marca: o backup
        # bom, feito uma unica vez neste ciclo, nao se toca.
        imagem = os.path.join(IMAGEM_COMPONENTES, nome)
        fonte_backup = ativo if os.path.isdir(ativo) else imagem
        if nome not in ja_aplicados and os.path.isdir(fonte_backup):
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
        # build140 (3.5): a versao EXTRAIDA tem de ser a versao
        # DECLARADA no plano; divergente = pacote recusado, a
        # arvore ativa fica intocada.
        if versao_de(tmp) != str(info.get("versao", "")):
            log("DIVERGENCIA: versao.txt de %s e %s, mas o plano "
                "declara %s; pacote recusado"
                % (nome, versao_de(tmp), info.get("versao", "?")))
            shutil.rmtree(tmp)
            continue
        if os.path.exists(ativo):
            shutil.rmtree(ativo)
        os.rename(tmp, ativo)
        # build140 (1.6): marca o componente NESTE ciclo com
        # fsync, logo apos a troca - e esta marca que protege
        # o backup bom numa reexecucao apos queda.
        marcar_aplicado(nome)
        ja_aplicados.add(nome)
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
