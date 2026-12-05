# backup.py - backup automatico com rotacao (Etapa 6, A).
#
# Destino: disco com rotulo PROPRIA_BACKUP (blkid), montado sob
# demanda em /mnt/backup (ponto proprio; desmontado ao fim do ciclo
# se foi este ciclo que montou). Copia dados/.config, dados/midia e
# dados/arquivos (os que existirem) para
#   <destino>/backup-<AAAA-MM-DD-HHMM>/  (sufixo -2, -3 se repetir)
# com backup-info.txt (data, origem, tamanhos). Rotacao: mantem as
# ULTIMAS 4 pastas backup-*; apaga as antigas SO depois de a copia
# nova concluir com sucesso.
#
# Config: dados/.config/backup.conf  (intervalo_dias=7, ativado=sim)
# Estado: dados/.sistema/backup-estado.txt (chave=valor):
#   ultima=<instante> destino=<rotulo/dev> proxima=<instante>
#   resultado=<ok|erro|sem-disco|desativado>
# Log:    dados/.sistema/backup.log (acrescenta)
# Cada ciclo registra um evento na corrente (evento.py, D2).
#
# Uso: backup.py ciclo [--forcar] | backup.py status
#
# build109/I (segunda camada): a copia de .config EXCLUI
# qualquer nome *.tmp - em .config, *.tmp e staging de
# segredo (usuarios.shadow.tmp do aplicar-senha.sh, com os
# hashes de senha), nunca dado do usuario; se um dia um tmp
# desses ficar esquecido, ele nao entra no backup. As
# origens midia/arquivos NAO filtram nada (la *.tmp pode ser
# arquivo legitimo do usuario).
import os, shutil, subprocess, sys, time

DADOS = os.environ.get("PROPRIA_BASE_DADOS", "/opt/propria/dados")
SIS = os.path.join(DADOS, ".sistema")
CONF = os.path.join(DADOS, ".config", "backup.conf")
ESTADO = os.path.join(SIS, "backup-estado.txt")
LOG = os.path.join(SIS, "backup.log")
PONTO = "/mnt/backup"
ROTULO = "PROPRIA_BACKUP"
MANTER = 4
ORIGENS = [".config", "midia", "arquivos"]
FMT = "%Y-%m-%d %H:%M:%S"


def agora():
    return time.strftime(FMT)


def log(msg):
    linha = "%s %s" % (agora(), msg)
    try:
        os.makedirs(SIS, exist_ok=True)
        with open(LOG, "a") as f:
            f.write(linha + "\n")
    except OSError:
        pass
    print(linha)


def evento(texto):
    ev = "/opt/propria/sistema/evento.py"
    if os.path.isfile(ev):
        try:
            subprocess.run(["python3", ev, "registrar", texto],
                           capture_output=True, timeout=30)
        except Exception:
            pass


def ler_conf():
    conf = {"intervalo_dias": "7", "ativado": "sim"}
    try:
        with open(CONF) as f:
            for linha in f:
                if "=" in linha:
                    k, v = linha.strip().split("=", 1)
                    conf[k.strip()] = v.strip()
    except OSError:
        try:
            os.makedirs(os.path.dirname(CONF), exist_ok=True)
            with open(CONF, "w") as f:
                f.write("intervalo_dias=7\nativado=sim\n")
        except OSError:
            pass
    return conf


def ler_estado():
    est = {}
    try:
        with open(ESTADO) as f:
            for linha in f:
                if "=" in linha:
                    k, v = linha.strip().split("=", 1)
                    est[k.strip()] = v.strip()
    except OSError:
        pass
    return est


def gravar_estado(est):
    os.makedirs(SIS, exist_ok=True)
    tmp = ESTADO + ".tmp"
    with open(tmp, "w") as f:
        for k in ("ultima", "destino", "proxima", "resultado"):
            f.write("%s=%s\n" % (k, est.get(k, "")))
    os.rename(tmp, ESTADO)


def achar_dispositivo():
    try:
        saida = subprocess.run(["blkid"], capture_output=True, text=True,
                               timeout=30).stdout
    except Exception:
        return ""
    for linha in saida.splitlines():
        if 'LABEL="%s"' % ROTULO in linha:
            return linha.split(":")[0].strip()
    return ""


def ignorar_tmp_config(diretorio, nomes):
    # ignore do copytree SO para a origem .config (build109/I,
    # ver o comentario no cabecalho): devolve os *.tmp, que o
    # copytree pula; todo o resto de .config copia normal.
    return [n for n in nomes if n.endswith(".tmp")]


def tamanho_pasta(p):
    total = 0
    for raiz, _dirs, arqs in os.walk(p):
        for a in arqs:
            try:
                total += os.path.getsize(os.path.join(raiz, a))
            except OSError:
                pass
    return total


def ciclo(forcar=False):
    conf = ler_conf()
    try:
        intervalo = max(1, int(conf.get("intervalo_dias", "7")))
    except ValueError:
        intervalo = 7
    est = ler_estado()
    if conf.get("ativado", "sim") != "sim" and not forcar:
        est["resultado"] = "desativado"
        gravar_estado(est)
        log("backup: desativado na configuracao (ativado=nao)")
        return 0
    if not forcar and est.get("ultima"):
        try:
            ult = time.mktime(time.strptime(est["ultima"], FMT))
            if time.time() < ult + intervalo * 86400:
                print("backup: ainda nao vencido (proxima=%s)"
                      % est.get("proxima", ""))
                return 0
        except ValueError:
            pass
    dev = achar_dispositivo()
    if not dev:
        est.update({"resultado": "sem-disco", "destino": "",
                    "proxima": time.strftime(
                        FMT, time.localtime(time.time() + intervalo * 86400))})
        gravar_estado(est)
        log("backup: sem disco %s; tenta no proximo vencimento" % ROTULO)
        evento("backup-sem-disco")
        print("SEMDISCO")
        return 0
    montado_por_nos = False
    try:
        if not os.path.ismount(PONTO):
            os.makedirs(PONTO, exist_ok=True)
            r = subprocess.run(["mount", dev, PONTO],
                               capture_output=True, text=True, timeout=60)
            if r.returncode != 0:
                raise RuntimeError("mount falhou: %s" % r.stderr.strip())
            montado_por_nos = True
        nome = "backup-" + time.strftime("%Y-%m-%d-%H%M")
        destino = os.path.join(PONTO, nome)
        n = 2
        while os.path.exists(destino):
            destino = os.path.join(PONTO, "%s-%d" % (nome, n))
            n += 1
        os.makedirs(destino)
        infos = []
        total = 0
        for origem in ORIGENS:
            fonte = os.path.join(DADOS, origem)
            if os.path.isdir(fonte):
                shutil.copytree(fonte, os.path.join(destino, origem),
                                symlinks=True, copy_function=shutil.copy2,
                                ignore=ignorar_tmp_config
                                if origem == ".config" else None)
                t = tamanho_pasta(os.path.join(destino, origem))
                total += t
                infos.append("%s: %d bytes" % (origem, t))
            else:
                infos.append("%s: (ausente, pulada)" % origem)
        with open(os.path.join(destino, "backup-info.txt"), "w") as f:
            f.write("data=%s\n" % agora())
            f.write("origem=%s\n" % DADOS)
            f.write("destino=%s (%s)\n" % (dev, ROTULO))
            for i in infos:
                f.write(i + "\n")
            f.write("total: %d bytes\n" % total)
        # Rotacao SO agora, com a copia nova completa.
        pastas = sorted(d for d in os.listdir(PONTO)
                        if d.startswith("backup-")
                        and os.path.isdir(os.path.join(PONTO, d)))
        for velha in pastas[:-MANTER] if len(pastas) > MANTER else []:
            shutil.rmtree(os.path.join(PONTO, velha))
            log("backup: rotacao apagou %s" % velha)
        est.update({"ultima": agora(), "destino": "%s (%s)" % (ROTULO, dev),
                    "proxima": time.strftime(
                        FMT, time.localtime(time.time() + intervalo * 86400)),
                    "resultado": "ok"})
        gravar_estado(est)
        log("backup: ok -> %s (%d bytes, %d pastas no destino)"
            % (destino, total, min(len(pastas), MANTER)))
        evento("backup-ok: %s" % os.path.basename(destino))
        print("OK %s" % destino)
    except Exception as e:
        est.update({"resultado": "erro"})
        try:
            gravar_estado(est)
        except OSError:
            pass
        log("backup: ERRO: %r" % e)
        evento("backup-erro: %r" % e)
        print("ERRO %r" % e)
    finally:
        if montado_por_nos:
            subprocess.run(["umount", PONTO], capture_output=True, timeout=60)
    return 0


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "status":
        est = ler_estado()
        if not est:
            print("sem estado ainda (nenhum ciclo registrado)")
        for k in ("ultima", "destino", "proxima", "resultado"):
            print("%s=%s" % (k, est.get(k, "")))
        return 0
    if len(sys.argv) >= 2 and sys.argv[1] == "ciclo":
        return ciclo(forcar="--forcar" in sys.argv)
    print("uso: backup.py ciclo [--forcar] | status")
    return 2


if __name__ == "__main__":
    sys.exit(main())
