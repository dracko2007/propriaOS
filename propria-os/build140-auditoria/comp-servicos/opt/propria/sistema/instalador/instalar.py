#!/usr/bin/env python3
# Propria OS 9.1.2 - logica do instalador (separada da GUI).
#
# Recebe um ARQUIVO DE PLANO (chave=valor) e executa a instalacao:
# particionar -> formatar -> copiar o sistema -> bootloader ->
# preparar dados/senha. A GUI (apps/instalador.propria) so monta o
# plano e acompanha o arquivo de status; o MODO DE TESTE chama este
# mesmo script com um plano escrito a mao, sem GUI.
#
# Plano (chaves):
#   disco=sdb                    disco alvo (obrigatorio)
#   modo=livre|encolher|reinstalar
#                                usar o espaco livre | encolher uma
#                                particao ext existente (QUALQUER
#                                uma - 9.1.1: as particoes novas
#                                nascem na lacuna logo apos a
#                                particao encolhida) | reinstalar:
#                                detecta PROPRIA_RAIZ/PROPRIA_DADOS
#                                (nome GPT ou LABEL), reusa a DADOS
#                                SEM formatar e recria so a RAIZ
#   firmware=bios|efi|ambos      (opcional, padrao bios) a GUI
#                                emite a partir de /sys/firmware/efi
#                                do live; bios NAO toca em ESP nem
#                                em NVRAM, efi NAO roda o ramo BIOS
#   particao_encolher=sdb1       (modo encolher) particao ext a encolher
#   encolher_para_mib=3072       (modo encolher) novo tamanho do fs
#   raiz_mib=6144                (opcional) tamanho da particao raiz;
#                                o restante do espaco vira PROPRIA_DADOS
#   confirmar_destruicao=INSTALAR  FLAG OBRIGATORIA (regra dura: sem
#                                ela, nada destrutivo acontece)
#   confirmacao=sdb              tem de ser IGUAL ao nome do disco
#                                (a GUI pede isso digitado)
#   arquivo_senha=/tmp/.senha    arquivo temporario (modo 600) com a
#                                senha na 1a linha; e APAGADO logo
#                                apos a leitura - a senha nunca fica
#                                em texto puro no disco alvo
#   rede=cabo|wifi|nenhuma       (opcional, padrao cabo) rede
#                                escolhida na instalacao
#   wifi_ssid=<nome da rede>     (rede=wifi) rede escolhida; vai
#                                para .config/rede.conf da particao
#                                de dados do alvo (o 04-rede.start
#                                do sistema instalado reconecta no
#                                boot). O SSID pode aparecer no log;
#                                a SENHA, nunca.
#   arquivo_wifi=/tmp/.wifi      (rede=wifi) temporario (modo 600)
#                                com a senha do Wi-Fi na 1a linha;
#                                APAGADO logo apos a leitura, como o
#                                arquivo_senha
#   status=/tmp/instalador-status.txt  arquivo de status p/ a GUI
#
# Particoes criadas no espaco livre (GPT):
#   [ESP 256MiB FAT - so firmware efi/ambos]
#   [BIOS boot 1MiB - tipo EF02, p/ o GRUB em GPT]
#   [raiz ext4 PROPRIA_RAIZ] [dados ext4 PROPRIA_DADOS]
# Discos com tabela MBR (sem GPT) sao RECUSADOS nesta versao.
#
# Fonte da copia do sistema: o rootfs LIVE em execucao (a arvore que
# o boot live montou: base Alpine + overlay ja aplicados), excluindo
# /proc /sys /dev /run /tmp /media /mnt /.modloop e o conteudo de
# /opt/propria/dados. /lib/modules e /lib/firmware, que no live sao
# links para o modloop, sao copiados como arvores reais.
# Kernel/initramfs: payload da imagem (/opt/propria/instalador/
# payload/), verbatim da ISO - o init do initramfs stock da Alpine
# ja sabe bootar com root=UUID=... (modo disco).
#
# build113 (SPEC-uefi-boot.md): o passo EFI em disco FIXO agora
# REGISTRA a entrada "PropriaOS" no firmware (grub-install sem
# --removable, com --bootloader-id) e VERIFICA a entrada nas
# variaveis EFI antes de declarar sucesso - o modo antigo
# (--removable, pensado para pendrive) instalava so o caminho
# generico \EFI\BOOT\BOOTX64.EFI e a maquina ligava direto no
# outro sistema. O --removable fica so para alvo removivel de
# verdade (/sys/class/block/<disco>/removable = 1). O ESP de
# outro sistema e achado tambem pelo TIPO GPT (ele quase nunca
# se chama "ESP"). O componente servicos embarca o efibootmgr
# (usr/sbin) + libefivar/libefiboot (usr/lib) para o registro.
import os
import re
import struct
import subprocess
import sys
import threading
import uuid
import zlib

PAYLOAD = "/opt/propria/instalador/payload"
MNT_RAIZ = "/mnt/propria-alvo"
MNT_DADOS = "/mnt/propria-alvo-dados"
MNT_ESP = "/mnt/propria-alvo-esp"
SETOR = 512
MIB = 2048  # setores de 512B por MiB
TIPO_LINUX = uuid.UUID("0fc63daf-8483-4772-8e79-3d69d8477de4")
TIPO_BIOS = uuid.UUID("21686148-6449-6e6f-744e-656564454649")
TIPO_ESP = uuid.UUID("c12a7328-f81f-11d2-ba4b-00a0c93ec93b")

STATUS = "/tmp/instalador-status.txt"
LOG = []
_STATUS_LOCK = threading.Lock()


def status(msg):
    # build118: a thread do monitor de progresso da copia tambem
    # publica aqui - a trava impede linhas rasgadas no arquivo.
    with _STATUS_LOCK:
        LOG.append(msg)
        try:
            with open(STATUS, "w") as f:
                f.write(msg + "\n")
        except OSError:
            pass
        print(msg, flush=True)


def run(cmd, **kw):
    print("+ " + " ".join(cmd), flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.stdout:
        print(r.stdout, flush=True)
    if r.returncode != 0:
        raise RuntimeError("comando falhou (%d): %s :: %s" %
                           (r.returncode, " ".join(cmd),
                            (r.stderr or "")[-400:]))
    return r.stdout


def ler_plano(caminho):
    plano = {}
    with open(caminho) as f:
        for linha in f:
            linha = linha.strip()
            if not linha or linha.startswith("#") or "=" not in linha:
                continue
            k, v = linha.split("=", 1)
            plano[k.strip()] = v.strip()
    return plano


# ---------------- GPT (mesma familia de codigo do expandir.py) ----
def ler_gpt(dev):
    with open(dev, "rb") as f:
        f.seek(512)
        hdr = f.read(512)
        if hdr[:8] != b"EFI PART":
            return None
        hsize = struct.unpack_from("<I", hdr, 12)[0]
        nent = struct.unpack_from("<I", hdr, 80)[0]
        esize = struct.unpack_from("<I", hdr, 84)[0]
        ultimo = struct.unpack_from("<Q", hdr, 48)[0]
        f.seek(2 * 512)
        raw = f.read(nent * esize)
    parts = []
    for i in range(nent):
        e = raw[i * esize:(i + 1) * esize]
        if e[:16] == b"\x00" * 16:
            continue
        tipo = uuid.UUID(bytes_le=e[:16])
        first, last = struct.unpack_from("<QQ", e, 32)
        nome = e[56:128].decode("utf-16-le", "replace").rstrip("\x00")
        parts.append({"idx": i, "tipo": tipo, "first": first,
                      "last": last, "nome": nome, "raw": bytearray(e)})
    return {"hdr": bytearray(hdr), "hsize": hsize, "nent": nent,
            "esize": esize, "ultimo": ultimo, "parts": parts,
            "raw": bytearray(raw)}


def escrever_gpt(dev, gpt):
    nent, esize = gpt["nent"], gpt["esize"]
    raw = gpt["raw"]
    crc_e = zlib.crc32(bytes(raw)) & 0xFFFFFFFF
    total = tamanho_disco(dev)
    backup_lba = total - 1
    backup_arr = backup_lba - (nent * esize) // 512
    hdr = bytearray(gpt["hdr"])
    struct.pack_into("<Q", hdr, 32, backup_lba)
    struct.pack_into("<Q", hdr, 48, backup_lba - (nent * esize) // 512 - 1)
    struct.pack_into("<Q", hdr, 72, 2)
    struct.pack_into("<I", hdr, 88, crc_e)
    struct.pack_into("<I", hdr, 16, 0)
    struct.pack_into("<I", hdr, 16,
                     zlib.crc32(bytes(hdr[:gpt["hsize"]])) & 0xFFFFFFFF)
    bhdr = bytearray(hdr)
    struct.pack_into("<Q", bhdr, 24, backup_lba)
    struct.pack_into("<Q", bhdr, 32, 1)
    struct.pack_into("<Q", bhdr, 72, backup_arr)
    struct.pack_into("<I", bhdr, 16, 0)
    struct.pack_into("<I", bhdr, 16,
                     zlib.crc32(bytes(bhdr[:gpt["hsize"]])) & 0xFFFFFFFF)
    with open(dev, "r+b") as f:
        f.seek(2 * 512)
        f.write(bytes(raw))
        f.seek(512)
        f.write(bytes(hdr))
        f.seek(backup_arr * 512)
        f.write(bytes(raw))
        f.seek(backup_lba * 512)
        f.write(bytes(bhdr))
        f.flush()
        os.fsync(f.fileno())


def gpt_novo(dev):
    total = tamanho_disco(dev)
    nent, esize = 128, 128
    hdr = bytearray(512)
    hdr[:8] = b"EFI PART"
    struct.pack_into("<I", hdr, 8, 0x00010000)
    struct.pack_into("<I", hdr, 12, 92)
    struct.pack_into("<Q", hdr, 24, 1)
    struct.pack_into("<Q", hdr, 32, total - 1)
    struct.pack_into("<Q", hdr, 40, 34)
    struct.pack_into("<Q", hdr, 48, total - 34)
    hdr[56:72] = uuid.uuid4().bytes_le
    struct.pack_into("<Q", hdr, 72, 2)
    struct.pack_into("<I", hdr, 80, nent)
    struct.pack_into("<I", hdr, 84, esize)
    gpt = {"hdr": hdr, "hsize": 92, "nent": nent, "esize": esize,
           "ultimo": total - 34, "parts": [],
           "raw": bytearray(nent * esize)}
    # MBR protetivo
    with open(dev, "r+b") as f:
        mbr = bytearray(512)
        ent = bytearray(16)
        ent[4] = 0xEE
        struct.pack_into("<II", ent, 8, 1, min(total - 1, 0xFFFFFFFF))
        mbr[446:462] = ent
        mbr[510:512] = b"\x55\xaa"
        f.seek(0)
        f.write(bytes(mbr))
    return gpt


def gpt_adicionar(gpt, tipo, first, last, nome):
    esize = gpt["esize"]
    for i in range(gpt["nent"]):
        off = i * esize
        if gpt["raw"][off:off + 16] == b"\x00" * 16:
            e = bytearray(esize)
            e[0:16] = tipo.bytes_le
            e[16:32] = uuid.uuid4().bytes_le
            struct.pack_into("<QQQ", e, 32, first, last, 0)
            n = nome.encode("utf-16-le")
            e[56:56 + len(n)] = n
            gpt["raw"][off:off + esize] = e
            gpt["parts"].append({"idx": i, "tipo": tipo, "first": first,
                                  "last": last, "nome": nome,
                                  "raw": e})
            return i
    raise RuntimeError("GPT sem entrada livre")


def tamanho_disco(dev):
    # /sys/class/block/<nome>/size em setores de 512B
    nome = os.path.basename(dev)
    with open("/sys/class/block/%s/size" % nome) as f:
        return int(f.read().strip())


def nome_part(disco, n):
    if disco[-1].isdigit():
        return "%sp%d" % (disco, n)
    return "%s%d" % (disco, n)


def discos_proibidos():
    """Discos de BOOT do live: pais das montagens /media/* (a midia
    de boot) - e so eles. NAO entra o disco da particao de dados
    montada: com dois PROPRIA_DADOS no sistema (o do live e o de
    uma instalacao a recuperar), o 00-dados pode montar a dados do
    OUTRO disco - e a recuperacao precisa justamente desse disco.
    Quem protege cada modo e a checagem especifica em main()."""
    proib = set()
    try:
        with open("/proc/mounts") as f:
            mounts = f.read()
    except OSError:
        mounts = ""
    for linha in mounts.splitlines():
        campos = linha.split()
        if len(campos) >= 2 and campos[0].startswith("/dev/") and \
                campos[1].startswith("/media/"):
            proib.add(disco_pai(campos[0]))
    proib.discard(None)
    return proib


def particoes_montadas(disco):
    """Dispositivos do disco que estao montados agora."""
    mont = []
    try:
        with open("/proc/mounts") as f:
            for linha in f:
                dev = linha.split()[0]
                if dev.startswith("/dev/") and \
                        disco_pai(dev) == disco:
                    mont.append(dev)
    except OSError:
        pass
    return mont


def disco_pai(dev):
    p = os.path.realpath("/sys/class/block/" + os.path.basename(dev))
    pai = os.path.basename(os.path.dirname(p))
    return pai if pai != "block" else os.path.basename(dev)


def swaps_do_disco(disco):
    """Dispositivos de swap ATIVOS que pertencem ao disco. O
    /proc/mounts nao mostra swap - e um swap ativo tambem faz o
    kernel recusar a releitura da tabela (EBUSY)."""
    sw = []
    try:
        with open("/proc/swaps") as f:
            linhas = f.read().splitlines()[1:]
    except OSError:
        linhas = []
    for linha in linhas:
        campos = linha.split()
        if campos and campos[0].startswith("/dev/") and \
                disco_pai(campos[0]) == disco:
            sw.append(campos[0])
    return sw


def liberar_disco(disco):
    """Desmonta TUDO do disco-alvo e desliga o swap dele.

    A sessao live monta particoes sozinha (o gerenciador de
    arquivos tem mount_on_startup=1) e o boot pode ativar o swap
    existente; a identificacao monta particoes so-leitura. Qualquer
    particao "em uso" faz o kernel recusar a releitura da tabela
    (partprobe -> "Resource busy", visto em hardware real na
    9.1.1, no meio da fase destrutiva). Devolve o que NAO foi
    possivel liberar (montagens + swaps restantes): quem chama
    recusa ANTES de tocar em qualquer coisa - nunca no meio."""
    for dev in swaps_do_disco(disco):
        status("FASE: desligando o swap %s" % dev)
        subprocess.run(["swapoff", dev], capture_output=True)
    devs = []
    try:
        with open("/proc/mounts") as f:
            for linha in f:
                campos = linha.split()
                if campos and campos[0].startswith("/dev/") and \
                        disco_pai(campos[0]) == disco and \
                        campos[0] not in devs:
                    devs.append(campos[0])
    except OSError:
        pass
    for dev in devs:
        status("FASE: desmontando %s" % dev)
        r = subprocess.run(["umount", dev], capture_output=True)
        if r.returncode != 0:
            subprocess.run(["umount", "-l", dev],
                           capture_output=True)
    return particoes_montadas(disco) + swaps_do_disco(disco)


def _blkpg(fd, op, num, first, last):
    import ctypes
    import fcntl
    part = ctypes.create_string_buffer(152)
    struct.pack_into("<qq", part, 0, first * 512,
                     (last - first + 1) * 512)
    struct.pack_into("<i", part, 16, num)
    arg = ctypes.create_string_buffer(24)
    # struct blkpg_ioctl_arg { int op; int flags; int datalen;
    # void *data; } (4 bytes de padding antes do ponteiro)
    struct.pack_into("<iii", arg, 0, op, 0, 152)
    struct.pack_into("<Q", arg, 16, ctypes.addressof(part))
    # build108/B (segunda revisao externa, CONFIRMADO): o numero
    # do ioctl BLKPG no kernel (linux/blkpg.h) e _IO(0x12, 105)
    # = 0x1269 - SEM tipo/direcao. A forma antiga montava
    # _IOW(0x12, 105, 24) = 0x40181269, que o kernel nao reconhece
    # como BLKPG: o ioctl voltava ENOTTY e o caminho BLKPG nunca
    # funcionou (quem carregava era o fallback: partprobe, e no
    # limite o reboot + retomada, que leem a tabela do disco).
    BLKPG = 0x1269  # _IO(0x12, 105)
    fcntl.ioctl(fd, BLKPG, arg, True)


def blkpg_atualizar(dev, disco, gpt):
    """Aplica a tabela nova particao por particao (ioctl BLKPG),
    sem exigir a releitura inteira do disco: funciona mesmo se
    alguma particao NAO alterada estiver em uso. Devolve a lista
    de erros (vazia = tudo aplicado)."""
    erros = []
    fd = os.open(dev, os.O_RDWR)
    try:
        for p in gpt["parts"]:
            num = p["idx"] + 1
            nomep = nome_part(disco, num)
            base = "/sys/class/block/%s" % nomep
            if os.path.exists(base):
                # so toca no que MUDOU: particao em uso com a
                # geometria ja certa nao recebe ioctl nenhum
                try:
                    with open(base + "/start") as f:
                        ini_k = int(f.read().strip())
                    with open(base + "/size") as f:
                        tam_k = int(f.read().strip())
                except (OSError, ValueError):
                    ini_k = tam_k = -1
                if ini_k == p["first"] and \
                        tam_k == p["last"] - p["first"] + 1:
                    continue
                # build108/B (adendo): o BLKPG_RESIZE_PARTITION
                # exige o 'start' EXATAMENTE como o kernel o
                # conhece (/sys/class/block/<part>/start * 512)
                # - o ioctl NAO move particao. Se o inicio
                # mudou, nao ha ioctl que resolva: registra o
                # erro e o chamador cai no caminho reboot +
                # retomada (a tabela no disco esta certa).
                if ini_k >= 0 and ini_k != p["first"]:
                    erros.append(
                        "%s: inicio mudou (%d -> %d); BLKPG nao "
                        "move particao - requer reboot"
                        % (nomep, ini_k, p["first"]))
                    continue
                op = 3  # BLKPG_RESIZE
            else:
                op = 1  # BLKPG_ADD
            try:
                _blkpg(fd, op, num, p["first"], p["last"])
            except OSError as e:
                erros.append("%s: %s" % (nomep, e))
    finally:
        os.close(fd)
    return erros


def reler_particoes(dev, disco, gpt):
    """Faz o kernel enxergar a tabela nova: partprobe; se EBUSY,
    libera o disco de novo e tenta outra vez; se ainda falhar,
    BLKPG particao por particao. Se nada funcionar, a tabela NO
    DISCO ja esta gravada e consistente - o erro orienta
    reiniciar e rodar o instalador de novo (o encolhimento ja
    feito e reconhecido pelo caminho de retomada)."""
    try:
        run(["partprobe", dev])
        return
    except RuntimeError:
        status("FASE: partprobe ocupado - liberando o disco e "
               "tentando de novo")
    liberar_disco(disco)
    try:
        run(["partprobe", dev])
        return
    except RuntimeError:
        status("FASE: partprobe ainda ocupado - aplicando a "
               "tabela particao por particao (BLKPG)")
    erros = blkpg_atualizar(dev, disco, gpt)
    if erros:
        raise RuntimeError(
            "o kernel nao aceitou a nova tabela de particoes "
            "(%s). A tabela NO DISCO ja esta gravada e o "
            "filesystem ja esta no tamanho final: reinicie pelo "
            "pendrive e rode o instalador de novo com as mesmas "
            "escolhas - ele reconhece o encolhimento pronto e "
            "continua daqui." % "; ".join(erros))


def gpt_adicionar_se_preciso(gpt, tipo, first, last, nome):
    """Como gpt_adicionar, mas reconhece a particao ja criada
    por uma tentativa anterior que morreu depois de gravar a
    tabela (retomada): mesma geometria = reutiliza; geometria
    diferente = estado inesperado, recusa com explicacao."""
    for p in gpt["parts"]:
        if p["nome"] == nome:
            if p["first"] == first and p["last"] == last:
                return p["idx"]
            raise RuntimeError(
                "particao %s ja existe com outro tamanho - "
                "estado inesperado; nada foi alterado" % nome)
    return gpt_adicionar(gpt, tipo, first, last, nome)


def ler_fs_ext(pdev):
    """Le Block count/Block size via dumpe2fs -h, com validacao
    TOTAL (build107, achado C2 da auditoria externa): devolve
    (blocos, bs) ou None se a chamada falhar (rc != 0), se os
    campos nao aparecerem ou se vierem <= 0. Quem decide o novo
    tamanho da particao a partir do fs NAO pode confiar num
    padrao silencioso: dumpe2fs falhando com blocos=0 gerava
    fs_setores=0 e uma entrada GPT vazia (novo_last = first - 1).
    """
    r = subprocess.run(["dumpe2fs", "-h", pdev],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return None
    blocos, bs = 0, 0
    for linha in r.stdout.splitlines():
        if linha.startswith("Block count:"):
            try:
                blocos = int(linha.split(":")[1])
            except ValueError:
                return None
        if linha.startswith("Block size:"):
            try:
                bs = int(linha.split(":")[1])
            except ValueError:
                return None
    if blocos <= 0 or bs <= 0:
        return None
    return blocos, bs


def blkid_campo(dev, campo):
    # O blkid do busybox (guest) ignora -s/-o value e imprime a
    # linha inteira (/dev/x: LABEL=".." UUID=".." TYPE=".."):
    # extrai o campo por expressao regular da saida padrao.
    r = subprocess.run(["blkid", dev], capture_output=True, text=True)
    m = re.search(campo + r'="([^"]*)"', r.stdout or "")
    return m.group(1) if m else ""


def garantir_modulos():
    # build111 (achado de aceite): na rota de boot por kernel
    # direto a lista de modulos e minima e o ext4 pode nao estar
    # carregado - o mount das particoes do alvo falha com
    # EINVAL. Garantir os modulos de fs ANTES de qualquer mount
    # do instalador. Nunca fatal: se o fs for builtin o modprobe
    # falha em silencio e o mount funciona do mesmo jeito.
    for m in ("ext4", "vfat"):
        subprocess.run(["modprobe", m], capture_output=True)


def disco_removivel(disco):
    # build113: a distincao fixo x removivel vem da propriedade
    # do dispositivo no sysfs (barramento/dispositivo), nunca
    # de chute: pendrive/HD USB = 1, disco interno = 0. Sem o
    # arquivo (ambiente estranho), trata como fixo - o caminho
    # que registra e verifica, nunca o silencioso.
    try:
        with open("/sys/class/block/%s/removable" % disco) as f:
            return f.read().strip() == "1"
    except OSError:
        return False


EFIVARS = "/sys/firmware/efi/efivars"


def efivars_pronto():
    # build113: True se as variaveis EFI estao acessiveis (a
    # sessao foi iniciada em modo UEFI). Monta o efivarfs se o
    # diretorio existe mas ainda nao e montagem. Sem
    # /sys/firmware/efi nao ha UEFI nesta sessao - registrar
    # entrada e impossivel e o chamador deve falhar visivel.
    if not os.path.isdir(EFIVARS):
        return False
    if not os.path.ismount(EFIVARS):
        subprocess.run(["mount", "-t", "efivarfs", "efivarfs",
                        EFIVARS], capture_output=True)
    try:
        return bool(os.listdir(EFIVARS))
    except OSError:
        return False


def entradas_uefi():
    # Le as variaveis de boot do firmware: devolve (entradas,
    # ordem) com entradas = {numero: rotulo} e ordem = lista de
    # numeros da BootOrder. Pre-condicao: efivars_pronto().
    entradas = {}
    ordem = []
    for nome in sorted(os.listdir(EFIVARS)):
        caminho = os.path.join(EFIVARS, nome)
        try:
            with open(caminho, "rb") as f:
                dados = f.read()
        except OSError:
            continue
        if nome.startswith("BootOrder-"):
            n = (len(dados) - 4) // 2
            if n > 0:
                ordem = list(struct.unpack_from("<%dH" % n,
                                                dados, 4))
        elif re.match(r"Boot[0-9A-Fa-f]{4}-", nome):
            try:
                num = int(nome[4:8], 16)
            except ValueError:
                continue
            # variavel: atributos (4) + EFI_LOAD_OPTION =
            # atributos (4) + FilePathListLength (2) +
            # Description UTF-16LE terminada em NUL
            rotulo = ""
            if len(dados) > 10:
                fim = 10
                while fim + 1 < len(dados) and \
                        dados[fim:fim + 2] != b"\x00\x00":
                    fim += 2
                if fim > 10:
                    rotulo = dados[10:fim].decode("utf-16-le",
                                                  "replace")
            entradas[num] = rotulo
    return entradas, ordem


def verificar_entrada_uefi(rotulo):
    # build113 (SPEC-uefi-boot.md): instalacao em disco fixo so
    # e sucesso se a entrada de boot do Propria EXISTIR no
    # firmware e estiver na BootOrder. Sem isso a maquina liga
    # direto no outro sistema - o defeito da instalacao real de
    # 2026-12-02 (grub-install --removable nao registra nada).
    if not efivars_pronto():
        raise RuntimeError(
            "entrada UEFI nao registrada: a sessao de instalacao "
            "nao foi iniciada em modo UEFI (/sys/firmware/efi "
            "ausente) e o firmware nao aceita registro nesse "
            "modo. Reinicie a midia de instalacao em modo UEFI "
            "e rode a instalacao (ou a recuperacao) de novo")
    entradas, ordem = entradas_uefi()
    achados = [n for n, r in entradas.items() if r == rotulo]
    if not achados:
        presentes = ", ".join(
            "%04X=%s" % (n, entradas[n]) for n in sorted(entradas))
        raise RuntimeError(
            "entrada UEFI '%s' NAO encontrada no firmware apos "
            "o grub-install (entradas presentes: %s) - a "
            "instalacao nao pode ser declarada concluida" %
            (rotulo, presentes or "nenhuma"))
    na_ordem = [n for n in achados if n in ordem]
    if not na_ordem:
        raise RuntimeError(
            "entrada UEFI '%s' existe (Boot%04X) mas NAO esta "
            "na BootOrder %s - a maquina nao ligaria nela" %
            (rotulo, achados[0], ordem))
    print("UEFI: entrada '%s' confirmada no firmware "
          "(Boot%04X, posicao %d da BootOrder)" %
          (rotulo, na_ordem[0], ordem.index(na_ordem[0]) + 1),
          flush=True)


TIPOS_PROTEGIDOS = ("ntfs", "exfat")
ROTULOS_DADOS_CONHECIDOS = ("PROPRIA_DADOS", "DADOS", "Dados",
                            "DATA", "Documentos")


def setor_logico(disco):
    """build140 (auditoria 2.5): setor logico real do disco, de
    /sys/class/block/<disco>/queue/logical_block_size. A GPT
    deste instalador e escrita em unidades de 512B; sem leitura
    (ambiente estranho) devolve 512 e quem chama decide."""
    try:
        with open("/sys/class/block/%s/queue/logical_block_size"
                  % disco) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return 512


def alvo_e_particao(disco):
    """build140 (auditoria 2.6): True se <disco> e uma PARTICAO,
    nao um disco inteiro (o sysfs marca particoes com o arquivo
    'partition')."""
    return os.path.exists("/sys/class/block/%s/partition" % disco)


def guarda_destrutiva(devpart):
    """build140 (auditoria 3.12): guarda EXPLICITA de plano.
    Devolve texto de erro se operar destrutivamente sobre
    devpart atingiria particao protegida (TYPE ntfs/exfat ou
    LABEL conhecida de dados), ou None se pode seguir. Vale
    para qualquer modo: nao e efeito colateral do teste de
    tipo do encolher."""
    tipo = blkid_campo(devpart, "TYPE")
    rotulo = blkid_campo(devpart, "LABEL")
    if tipo in TIPOS_PROTEGIDOS:
        return ("%s e uma particao %s - operacao destrutiva "
                "recusada (guarda do instalador)"
                % (devpart, tipo))
    if rotulo in ROTULOS_DADOS_CONHECIDOS:
        return ("%s tem o rotulo de dados '%s' - operacao "
                "destrutiva recusada (guarda do instalador)"
                % (devpart, rotulo))
    return None


def obter_uuid_raiz(dev_raiz):
    """build140 (auditoria 2.2): UUID da raiz com releitura -
    mesmo laco de 20 tentativas usado para os nos /dev. O blkid
    do BusyBox pode devolver vazio logo apos o mkfs; quem chama
    aborta ANTES da copia se continuar vazio."""
    import time
    for _tentativa in range(20):
        u = blkid_campo(dev_raiz, "UUID")
        if u:
            return u
        time.sleep(0.5)
    return ""


# build140 (auditoria 4.8): progresso por FASE CONCLUIDA, com
# pesos fixos, alem do percentual de bytes da copia (que o
# copiar_sistema ja publica). Nenhum percentual e prometido
# DENTRO de uma fase sem medida real (ex.: e2fsck publica so a
# FASE textual, nunca um PROG inventado).
PROG_FASES = (("particionar", 10), ("formatar", 25),
              ("copiar", 80), ("bootloader", 90), ("senha", 100))


def prog_fase(nome):
    for fase, peso in PROG_FASES:
        if fase == nome:
            status("PROG:%d|%s concluido" % (peso, nome))
            return


def main():
    if len(sys.argv) < 2:
        print("uso: instalar.py <plano>")
        return 2
    plano = ler_plano(sys.argv[1])
    global STATUS
    STATUS = plano.get("status", STATUS)
    senha = ""
    wifi_senha = ""
    arq_senha = plano.get("arquivo_senha", "")
    arq_wifi = plano.get("arquivo_wifi", "")
    # Regra dura: a senha nao fica em texto puro em arquivo
    # nenhum - leu, apagou; nunca vai para log/status.
    # build109/I: a remocao agora e em FINALLY, cobrindo os
    # tres arquivos (senha, wifi e o proprio plano): na versao
    # anterior cada unlink so rodava no caminho feliz da sua
    # leitura - uma excecao ao ler a senha (I/O, arquivo
    # trocado) deixava o tmp do Wi-Fi para tras, e vice-versa.
    try:
        if arq_senha and os.path.exists(arq_senha):
            with open(arq_senha) as f:
                senha = f.readline().rstrip("\n")
        if arq_wifi and os.path.exists(arq_wifi):
            with open(arq_wifi) as f:
                wifi_senha = f.readline().rstrip("\n")
    finally:
        for _arq_tmp in (arq_senha, arq_wifi, sys.argv[1]):
            if _arq_tmp:
                try:
                    os.unlink(_arq_tmp)
                except OSError:
                    pass
    wifi_ssid = plano.get("wifi_ssid", "")

    disco = plano.get("disco", "")
    modo = plano.get("modo", "livre")
    firmware = plano.get("firmware", "bios")
    # --- validacoes (nada destrutivo antes destas checagens) ---
    if plano.get("confirmacao") != disco or not disco:
        status("ERRO: confirmacao digitada nao confere com o disco")
        return 1
    dev = "/dev/" + disco
    if not os.path.exists(dev):
        status("ERRO: disco %s nao existe" % dev)
        return 1
    # build140 (auditoria 2.6): o alvo tem de ser um DISCO
    # INTEIRO; particao (sda2, nvme0n1p1) e recusada aqui.
    if alvo_e_particao(disco):
        status("ERRO: %s e uma particao, nao um disco inteiro - "
               "recusado" % disco)
        return 1
    # build140 (auditoria 2.5): correcao minima aceita - disco
    # com setor logico diferente de 512 (4Kn) e RECUSADO de
    # forma visivel, em vez de operar a GPT nos deslocamentos
    # errados.
    setor = setor_logico(disco)
    if setor != 512:
        status("ERRO: %s tem setor logico de %d bytes (4Kn) - "
               "este instalador so opera discos de setor 512; "
               "nada foi alterado" % (disco, setor))
        return 1
    # build140 (auditoria 3.11): o antigo bypass que liberava
    # o disco de boot foi REMOVIDO - ele e recusado sempre,
    # sem chave que destrave.
    if disco in discos_proibidos():
        status("ERRO: %s e o disco de boot/sistema - recusado" % disco)
        return 1
    if modo == "recuperacao":
        return executar_recuperacao(plano, disco, dev)
    if modo == "reinstalar":
        if plano.get("confirmar_destruicao") != "INSTALAR":
            status("ERRO: plano sem a flag "
                   "confirmar_destruicao=INSTALAR")
            return 1
        if not senha:
            status("ERRO: senha nao fornecida (arquivo_senha)")
            return 1
        return executar_reinstalacao(plano, disco, dev, senha,
                                     wifi_ssid, wifi_senha)
    if plano.get("confirmar_destruicao") != "INSTALAR":
        status("ERRO: plano sem a flag confirmar_destruicao=INSTALAR")
        return 1
    if not senha:
        status("ERRO: senha nao fornecida (arquivo_senha)")
        return 1
    # Instalar REPARTICIONA o disco: nenhuma particao dele pode
    # estar em uso. 9.1.2: antes de recusar, LIBERA o disco
    # (desmonta tudo e desliga o swap - a sessao live monta
    # particoes sozinha). So recusa se algo continuar preso
    # depois da liberacao - e recusa AQUI, antes de qualquer
    # escrita, nunca no meio da fase destrutiva.
    restantes = liberar_disco(disco)
    if restantes:
        status("ERRO: %s continua em uso (%s) - feche as janelas "
               "e o gerenciador de arquivos desse disco e tente "
               "de novo" % (disco, ", ".join(restantes)))
        return 1

    garantir_modulos()
    status("FASE: particionando %s (modo %s)" % (disco, modo))
    gpt = ler_gpt(dev)
    if gpt is None:
        # Sem GPT: so aceita disco vazio (sem assinatura MBR util)
        with open(dev, "rb") as f:
            f.seek(446)
            mbr = f.read(64)
        if any(mbr[i * 16 + 4] != 0 for i in range(4)):
            status("ERRO: disco com tabela MBR (sem GPT) nao "
                   "suportado nesta versao do instalador")
            return 1
        gpt = gpt_novo(dev)

    part = None
    gap_fim_forcado = None
    if modo == "encolher":
        alvo = plano.get("particao_encolher", "")
        for p in gpt["parts"]:
            # casa pelo nome do dispositivo
            n = p["idx"] + 1
            if nome_part(disco, n) == alvo:
                part = p
        if part is None:
            status("ERRO: particao %s nao encontrada" % alvo)
            return 1
        pdev = "/dev/" + alvo
        erro_guarda = guarda_destrutiva(pdev)
        if erro_guarda:
            status("ERRO: " + erro_guarda)
            return 1
        if blkid_campo(pdev, "TYPE") not in ("ext2", "ext3", "ext4"):
            status("ERRO: %s nao e ext2/3/4 (encolher nao suportado "
                   "neste tipo de particao)" % alvo)
            return 1
        novo_mib = int(plano.get("encolher_para_mib", "0"))
        if novo_mib <= 0:
            status("ERRO: encolher_para_mib invalido")
            return 1
        tam_atual_mib = (part["last"] - part["first"] + 1) // MIB
        # 9.1.2 RETOMADA: se uma tentativa anterior morreu DEPOIS
        # de encolher (ex.: o partprobe EBUSY da 9.1.1), o fs e a
        # particao ja estao no tamanho pedido. Reconhece pelo
        # tamanho real do fs (dumpe2fs) + tamanho da particao e
        # continua, em vez de recusar com "nao e menor".
        ja_encolhida = False
        fs0 = ler_fs_ext(pdev)
        if fs0 is None:
            # Nao fatal AQUI: so significa "nao sei se ja foi
            # encolhida"; o caminho normal abaixo le de novo com
            # validacao total antes de tocar na GPT (build107/C2).
            status("FASE: dumpe2fs nao respondeu em %s - seguindo "
                   "sem o atalho de retomada" % alvo)
            fs_mib0 = 0
        else:
            blocos0, bs0 = fs0
            fs_mib0 = (blocos0 * bs0) // 1048576
        if fs_mib0 and abs(fs_mib0 - novo_mib) <= 1 and \
                abs(tam_atual_mib - novo_mib) <= 1:
            ja_encolhida = True
            status("FASE: %s ja esta encolhida para %d MiB "
                   "(tentativa anterior) - continuando"
                   % (alvo, novo_mib))
        if novo_mib >= tam_atual_mib and not ja_encolhida:
            status("ERRO: encolher_para_mib (%d) nao e menor que a "
                   "particao atual (%d MiB)" % (novo_mib, tam_atual_mib))
            return 1
        # A lacuna do encolhimento vai do novo fim desta particao
        # ate o inicio da particao SEGUINTE (ou o fim util do
        # disco, se ela for a ultima). As particoes vizinhas nao
        # sao tocadas em nenhum ponto.
        prox = None
        for p in gpt["parts"]:
            if p["first"] > part["first"] and \
                    (prox is None or p["first"] < prox["first"]):
                prox = p
        gap_fim_forcado = (prox["first"] - 1) if prox is not None \
            else gpt["ultimo"]
        # --- PRE-VOO: o espaco que o encolhimento libera tem de
        # caber o sistema ANTES de tocar no filesystem alheio ---
        esp_mib_pre = 256 if firmware in ("efi", "ambos") else 0
        fim_prev = part["first"] + novo_mib * MIB - 1
        fim_prev = ((fim_prev + MIB) // MIB) * MIB - 1
        livre_prev = (gap_fim_forcado - fim_prev) // MIB
        if livre_prev < 3072 + esp_mib_pre + 1 + 1024:
            status("ERRO: encolher %s para %d MiB libera so %d MiB "
                   "- insuficiente para o sistema"
                   % (alvo, novo_mib, livre_prev))
            return 1
        if ja_encolhida:
            status("FASE: encolhimento ja feito - pulando o resize")
        else:
            status("FASE: encolhendo %s para %d MiB"
                   % (alvo, novo_mib))
            # build107/C2 + build108/D (segunda revisao): o
            # retorno do e2fsck NAO pode ser descartado, e so
            # 0 (limpo) e 1 (erros corrigidos) liberam o resize.
            # 2 = "erros corrigidos, REINICIE" - o proprio e2fsck
            # pede reboot antes de confiar no fs: aborta tambem
            # (a retomada reconhece o estado depois do reboot).
            # >= 4 = erros NAO corrigidos ou falha operacional.
            # Em todos os casos: abortar ANTES do resize e de
            # qualquer escrita na GPT.
            rck = subprocess.run(["e2fsck", "-f", "-y", pdev],
                                 capture_output=True, text=True)
            if rck.returncode not in (0, 1):
                status("ERRO: e2fsck em %s falhou (rc=%d) - "
                       "encolhimento abortado, disco intocado: %s"
                       % (alvo, rck.returncode,
                          (rck.stderr or rck.stdout or "")[-300:]))
                return 1
            run(["resize2fs", pdev, "%dM" % novo_mib])
        # novo fim da particao = inicio + tamanho do fs (alinhado)
        # build107/C2: leitura VALIDADA do tamanho real do fs.
        # Se o dumpe2fs falhar aqui, abortar SEM escrever a GPT -
        # com blocos=0 o calculo antigo gerava novo_last =
        # first - 1 (entrada de particao vazia/corrompida).
        fsinfo = ler_fs_ext(pdev)
        if fsinfo is None:
            status("ERRO: dumpe2fs nao confirmou o tamanho de %s "
                   "apos o resize - abortando ANTES de escrever a "
                   "tabela de particoes (disco intocado)" % alvo)
            return 1
        blocos, bs = fsinfo
        # build108/D: setores com arredondamento para CIMA -
        # truncar poderia declarar a particao um setor menor
        # que o fs (com bs multiplo de 512 o resultado e o
        # mesmo; a formula certa nao depende disso).
        fs_setores = (blocos * bs + 511) // 512
        if fs_setores <= 0:
            status("ERRO: tamanho do filesystem de %s invalido "
                   "(%d setores) - abortando" % (alvo, fs_setores))
            return 1
        novo_last = part["first"] + fs_setores - 1
        novo_last = ((novo_last + MIB) // MIB) * MIB - 1
        # Sanidade dura (build107/C2): o novo fim tem de ficar
        # dentro da particao atual e da lacuna, sempre - nao so
        # quando existe particao vizinha.
        if novo_last < part["first"] or \
                novo_last > part["last"] or \
                novo_last > gap_fim_forcado:
            status("ERRO: novo fim calculado (%d) fora dos "
                   "limites [%d..%d] - abortando sem escrever "
                   "a tabela" % (novo_last, part["first"],
                                 min(part["last"], gap_fim_forcado)))
            return 1
        esize = gpt["esize"]
        off = part["idx"] * esize
        struct.pack_into("<Q", gpt["raw"], off + 40, novo_last)
        part["last"] = novo_last

    # build140 (auditoria 1.1): ESP PREEXISTENTE (nome GPT ESP
    # ou tipo ESP, de outro sistema) e detectado ANTES de
    # planejar o espaco: ele sera REUSADO (montado, sem
    # formatar) e nenhum ESP novo nasce no espaco livre.
    esp_pre_idx = None
    for p in gpt["parts"]:
        if p["nome"] == "ESP" or p["tipo"] == TIPO_ESP:
            esp_pre_idx = p["idx"] + 1
            break

    # --- espaco livre ---
    if gap_fim_forcado is not None:
        # modo encolher: a lacuna logo apos a particao encolhida
        # (o novo fim dela ja sai alinhado em MiB da conta acima)
        gap_ini = part["last"] + 1
        gap_fim = gap_fim_forcado
    else:
        # modo livre: do fim da ultima particao ate o fim util
        usado_ate = 33
        for p in gpt["parts"]:
            usado_ate = max(usado_ate, p["last"])
        gap_ini = ((usado_ate + MIB) // MIB) * MIB
        gap_fim = gpt["ultimo"]
    livre_mib = (gap_fim - gap_ini + 1) // MIB
    raiz_mib = int(plano.get("raiz_mib", "6144"))
    esp_mib = 256 if firmware in ("efi", "ambos") else 0
    if esp_pre_idx is not None:
        esp_mib = 0
    precisa = esp_mib + 1 + raiz_mib + 1024
    if livre_mib < 3072 + esp_mib + 1 + 1024:
        status("ERRO: espaco livre insuficiente (%d MiB)" % livre_mib)
        return 1
    if livre_mib < precisa:
        raiz_mib = livre_mib - esp_mib - 1 - 1024
    dados_mib = livre_mib - esp_mib - 1 - raiz_mib

    pos = gap_ini
    novas = {}
    # build140 (auditoria 1.1): ORIGEM do ESP registrada - so o
    # ESP criado NESTA execucao pode ser formatado; o
    # preexistente (de outro sistema) e montado sem formatar.
    esp_origem = None
    if esp_pre_idx is not None and firmware in ("efi", "ambos"):
        esp_origem = "preexistente"
    if esp_mib:
        esp_origem = "novo"
        gpt_adicionar_se_preciso(gpt, TIPO_ESP, pos,
                                 pos + esp_mib * MIB - 1, "ESP")
        novas["esp"] = (pos, pos + esp_mib * MIB - 1)
        pos += esp_mib * MIB
    gpt_adicionar_se_preciso(gpt, TIPO_BIOS, pos, pos + MIB - 1,
                             "BIOSBOOT")
    novas["bios"] = (pos, pos + MIB - 1)
    pos += MIB
    gpt_adicionar_se_preciso(gpt, TIPO_LINUX, pos,
                             pos + raiz_mib * MIB - 1, "PROPRIA_RAIZ")
    novas["raiz"] = (pos, pos + raiz_mib * MIB - 1)
    pos += raiz_mib * MIB
    gpt_adicionar_se_preciso(gpt, TIPO_LINUX, pos, gap_fim,
                             "PROPRIA_DADOS")
    novas["dados"] = (pos, gap_fim)
    # 9.1.2: libera o disco DE NOVO logo antes de gravar a tabela
    # (o e2fsck do encolhimento pode demorar minutos e a sessao
    # pode ter remontado algo nesse meio-tempo) e usa a releitura
    # tolerante a EBUSY.
    liberar_disco(disco)
    escrever_gpt(dev, gpt)
    reler_particoes(dev, disco, gpt)
    run(["sync"])
    # numeros das particoes novas (ordem das entradas GPT)
    ordem = {}
    gpt2 = ler_gpt(dev)
    for p in gpt2["parts"]:
        ordem[p["nome"]] = nome_part(disco, p["idx"] + 1)
    dev_raiz = "/dev/" + ordem["PROPRIA_RAIZ"]
    dev_dados = "/dev/" + ordem["PROPRIA_DADOS"]
    dev_esp = "/dev/" + ordem["ESP"] if "ESP" in ordem else None
    if dev_esp is None and esp_pre_idx is not None and \
            firmware in ("efi", "ambos"):
        dev_esp = "/dev/" + nome_part(disco, esp_pre_idx)
    if dev_esp is None and firmware in ("efi", "ambos"):
        # build113: o ESP pre-existente de outro sistema quase
        # nunca se chama "ESP" na GPT (o do Debian vem sem nome
        # ou com outro rotulo). Sem achar o ESP pelo TIPO, o
        # passo EFI era pulado em silencio e a maquina ficava
        # sem entrada UEFI do Propria - metade do defeito da
        # instalacao real de 2026-12-02.
        for p in gpt2["parts"]:
            if p["tipo"] == TIPO_ESP:
                dev_esp = "/dev/" + nome_part(disco, p["idx"] + 1)
                esp_origem = "preexistente"
                break
    if firmware == "bios":
        # build140 (auditoria 1.1): firmware=bios nao toca em
        # ESP nenhum - nem formata, nem monta, nem registra.
        dev_esp = None
        esp_origem = None
    # os nos /dev das particoes novas sao criados pelo mdev a
    # partir dos eventos do kernel: espera um pouco (e chama o
    # mdev uma vez) antes de desistir
    import time
    for d in (dev_raiz, dev_dados):
        for tentativa in range(20):
            if os.path.exists(d):
                break
            if tentativa == 4:
                subprocess.run(["mdev", "-s"], capture_output=True)
            time.sleep(0.5)
        if not os.path.exists(d):
            status("ERRO: %s nao apareceu apos particionar" % d)
            return 1

    prog_fase("particionar")
    status("FASE: formatando (raiz %d MiB, dados %d MiB)" %
           (raiz_mib, dados_mib))
    for _dev_fmt in (dev_raiz, dev_dados):
        erro_guarda = guarda_destrutiva(_dev_fmt)
        if erro_guarda:
            status("ERRO: " + erro_guarda)
            return 1
    run(["mkfs.ext4", "-q", "-F", "-L", "PROPRIA_RAIZ", dev_raiz])
    run(["mkfs.ext4", "-q", "-F", "-L", "PROPRIA_DADOS", dev_dados])
    # build140 (auditoria 1.1): mkfs.vfat SO no ESP criado nesta
    # execucao; ESP preexistente e montado sem formatar.
    if dev_esp and esp_origem == "novo":
        run(["mkfs.vfat", "-F", "32", "-n", "ESP", dev_esp])
    prog_fase("formatar")
    # build140 (auditoria 2.2): UUID com releitura; vazio
    # persistente aborta ANTES da copia (fstab/grub nao nascem
    # com UUID= vazio declarando CONCLUIDO).
    uuid_raiz = obter_uuid_raiz(dev_raiz)
    if not uuid_raiz:
        status("ERRO: UUID da particao raiz nao identificado "
               "apos a formatacao - instalacao abortada antes "
               "da copia")
        return 1

    status("FASE: copiando o sistema (pode demorar)")
    for m in (MNT_RAIZ, MNT_DADOS, MNT_ESP):
        os.makedirs(m, exist_ok=True)
    # build140 (auditoria 2.3): o try/finally abre ANTES do
    # primeiro mount - se o mount dos dados falhar, a raiz
    # montada tambem e desmontada no finally.
    try:
        run(["mount", dev_raiz, MNT_RAIZ])
        run(["mount", dev_dados, MNT_DADOS])
        copiar_sistema(MNT_RAIZ)
        prog_fase("copiar")
        status("FASE: preparando a particao de dados")
        preparar_dados(MNT_DADOS)
        if plano.get("rede") == "wifi" and wifi_ssid:
            # A escolha de rede da instalacao vale no sistema
            # instalado: o 04-rede.start le este arquivo no boot e
            # reconecta sozinho. So o SSID aparece em log/status;
            # a senha so existe neste arquivo (0600) da particao
            # de dados do proprio aparelho.
            status("FASE: gravando a rede Wi-Fi escolhida no "
                   "sistema instalado (%s)" % wifi_ssid)
            conf_rede = os.path.join(MNT_DADOS, ".config/rede.conf")
            with open(conf_rede, "w") as f:
                f.write("rede=wifi\nwifi_ssid=%s\nwifi_senha=%s\n"
                        % (wifi_ssid, wifi_senha))
            os.chmod(conf_rede, 0o600)
            wifi_senha = ""
        status("FASE: instalando o bootloader (GRUB)")
        instalar_grub(disco, dev_esp, uuid_raiz, firmware)
        prog_fase("bootloader")
        status("FASE: aplicando a senha no sistema instalado")
        env = dict(os.environ)
        env["PROPRIA_BASE_DADOS"] = MNT_DADOS
        env["PROPRIA_MODO_ALVO"] = "1"
        r = subprocess.run(
            ["sh", MNT_RAIZ + "/opt/propria/sistema/aplicar-senha.sh"],
            input=senha + "\n", capture_output=True, text=True, env=env)
        print(r.stdout, flush=True)
        if r.returncode != 0:
            raise RuntimeError("aplicar-senha (alvo) falhou: " +
                               (r.stderr or "")[-300:])
        senha = ""
        prog_fase("senha")
        # log da instalacao na particao de dados do alvo (sem senha)
        try:
            with open(MNT_DADOS + "/.config/instalacao.log", "w") as f:
                f.write("\n".join(LOG) + "\n")
        except OSError:
            pass
    finally:
        subprocess.run(["umount", MNT_DADOS], capture_output=True)
        subprocess.run(["umount", MNT_RAIZ], capture_output=True)
        if dev_esp:
            subprocess.run(["umount", MNT_ESP], capture_output=True)
    run(["sync"])
    status("CONCLUIDO: Propria OS instalado em %s - remova a midia "
           "de instalacao e reinicie pelo disco" % disco)
    return 0


def detectar_propria(gpt, disco):
    """build140 (auditoria 2.1): acha PROPRIA_RAIZ e
    PROPRIA_DADOS pelo nome GPT ou, na reserva, pelo LABEL do
    filesystem. Devolve (dev_raiz, dev_dados)."""
    dev_raiz = dev_dados = None
    for p in gpt["parts"]:
        nd = "/dev/" + nome_part(disco, p["idx"] + 1)
        if p["nome"] == "PROPRIA_RAIZ":
            dev_raiz = nd
        elif p["nome"] == "PROPRIA_DADOS":
            dev_dados = nd
    if dev_raiz is None or dev_dados is None:
        for p in gpt["parts"]:
            nd = "/dev/" + nome_part(disco, p["idx"] + 1)
            if dev_raiz is None and \
                    blkid_campo(nd, "LABEL") == "PROPRIA_RAIZ":
                dev_raiz = nd
            if dev_dados is None and \
                    blkid_campo(nd, "LABEL") == "PROPRIA_DADOS":
                dev_dados = nd
    return dev_raiz, dev_dados


def executar_reinstalacao(plano, disco, dev, senha, wifi_ssid,
                          wifi_senha):
    """build140 (auditoria 2.1): MODO REINSTALAR. Reusa a
    PROPRIA_DADOS SEM formatar (arquivos, senhas e componentes
    OTA ficam) e recria SO a PROPRIA_RAIZ (mkfs + copia +
    bootloader + senha do plano). A confirmacao dupla ja foi
    exigida em main() (confirmacao=<disco> digitada +
    confirmar_destruicao=INSTALAR). Nenhuma outra particao e
    tocada; a guarda 3.12 vale tambem aqui."""
    firmware = plano.get("firmware", "bios")
    status("FASE: reinstalando em %s - procurando a instalacao"
           % disco)
    restantes = liberar_disco(disco)
    if restantes:
        status("ERRO: %s continua em uso (%s) - feche as janelas "
               "e tente de novo" % (disco, ", ".join(restantes)))
        return 1
    garantir_modulos()
    gpt = ler_gpt(dev)
    if gpt is None:
        status("ERRO: disco sem GPT - nenhuma instalacao Propria "
               "reconhecida para reinstalar")
        return 1
    dev_raiz, dev_dados = detectar_propria(gpt, disco)
    if dev_raiz is None or dev_dados is None:
        status("ERRO: instalacao Propria nao encontrada em %s "
               "(faltam PROPRIA_RAIZ/PROPRIA_DADOS) - use o modo "
               "de instalacao normal" % disco)
        return 1
    erro_guarda = guarda_destrutiva(dev_raiz)
    if erro_guarda:
        status("ERRO: " + erro_guarda)
        return 1
    # ESP: so com firmware efi/ambos, achado pelo nome ou pelo
    # TIPO, e sempre PREEXISTENTE (nunca formatado aqui).
    dev_esp = None
    if firmware in ("efi", "ambos"):
        for p in gpt["parts"]:
            nd = "/dev/" + nome_part(disco, p["idx"] + 1)
            if p["nome"] == "ESP" or p["tipo"] == TIPO_ESP:
                dev_esp = nd
                break
    prog_fase("particionar")
    status("FASE: recriando so a raiz %s (dados %s preservados "
           "sem formatar)" % (dev_raiz, dev_dados))
    run(["mkfs.ext4", "-q", "-F", "-L", "PROPRIA_RAIZ", dev_raiz])
    prog_fase("formatar")
    uuid_raiz = obter_uuid_raiz(dev_raiz)
    if not uuid_raiz:
        status("ERRO: UUID da particao raiz nao identificado "
               "apos a formatacao - reinstalacao abortada antes "
               "da copia")
        return 1
    status("FASE: copiando o sistema (pode demorar)")
    for m in (MNT_RAIZ, MNT_DADOS, MNT_ESP):
        os.makedirs(m, exist_ok=True)
    try:
        run(["mount", dev_raiz, MNT_RAIZ])
        run(["mount", dev_dados, MNT_DADOS])
        copiar_sistema(MNT_RAIZ)
        prog_fase("copiar")
        if plano.get("rede") == "wifi" and wifi_ssid:
            conf_rede = os.path.join(MNT_DADOS, ".config/rede.conf")
            with open(conf_rede, "w") as f:
                f.write("rede=wifi\nwifi_ssid=%s\nwifi_senha=%s\n"
                        % (wifi_ssid, wifi_senha))
            os.chmod(conf_rede, 0o600)
        status("FASE: instalando o bootloader (GRUB)")
        instalar_grub(disco, dev_esp, uuid_raiz, firmware)
        prog_fase("bootloader")
        status("FASE: aplicando a senha no sistema instalado")
        env = dict(os.environ)
        env["PROPRIA_BASE_DADOS"] = MNT_DADOS
        env["PROPRIA_MODO_ALVO"] = "1"
        r = subprocess.run(
            ["sh", MNT_RAIZ + "/opt/propria/sistema/aplicar-senha.sh"],
            input=senha + "\n", capture_output=True, text=True,
            env=env)
        print(r.stdout, flush=True)
        if r.returncode != 0:
            raise RuntimeError("aplicar-senha (alvo) falhou: " +
                               (r.stderr or "")[-300:])
        prog_fase("senha")
    finally:
        subprocess.run(["umount", MNT_DADOS], capture_output=True)
        subprocess.run(["umount", MNT_RAIZ], capture_output=True)
        if dev_esp:
            subprocess.run(["umount", MNT_ESP], capture_output=True)
    run(["sync"])
    status("CONCLUIDO: Propria OS reinstalado em %s - a particao "
           "de dados foi preservada; remova a midia e reinicie"
           % disco)
    return 0


def executar_recuperacao(plano, disco, dev):
    """MODO RECUPERACAO (resgate) - adicao da Etapa 4.

    Faz DUAS coisas e nada alem delas:
      1. restaura a BASE do sistema: recopia a arvore do sistema
         (a mesma fonte da instalacao) sobre a particao RAIZ da
         instalacao existente;
      2. repara o boot: regenera o grub.cfg e reinstala o GRUB
         (mesmos comandos/payload da instalacao).
    INTOCAVEIS por contrato: a particao PROPRIA_DADOS (nem sequer e
    montada: senhas, .sistema/componentes e arquivos do usuario
    ficam como estao - no boot seguinte o sombreamento reaplica os
    componentes OTA sobre a base restaurada) e as demais particoes
    do disco (o outro sistema). Nao formata nada, nao roda o
    assistente/aplicar-senha, nao apaga a marca senha-definida.
    PRESERVA da instalacao existente (gerados na instalacao, sao
    especificos daquela maquina): /etc/fstab e /etc/hostname. O
    grub.cfg NAO e preservado - e justamente um dos suspeitos do
    estrago; ele e REGENERADO a partir do UUID descoberto da
    particao raiz. Kernel/initramfs voltam do payload (restaura
    kernel apagado/estragado).
    """
    status("FASE: recuperacao em %s - procurando a instalacao" % disco)
    garantir_modulos()
    gpt = ler_gpt(dev)
    if gpt is None:
        status("ERRO: disco sem GPT - nenhuma instalacao Propria "
               "reconhecida")
        return 1
    dev_raiz = dev_dados = dev_esp = None
    for p in gpt["parts"]:
        nd = "/dev/" + nome_part(disco, p["idx"] + 1)
        if p["nome"] == "PROPRIA_RAIZ":
            dev_raiz = nd
        elif p["nome"] == "PROPRIA_DADOS":
            dev_dados = nd
        elif p["nome"] == "ESP":
            dev_esp = nd
        if p["tipo"] == TIPO_ESP and dev_esp is None:
            # build113: ESP de outro sistema achado pelo TIPO
            # (mesmo motivo do caminho de instalacao)
            dev_esp = nd
    if dev_raiz is None:
        # reserva: pelo rotulo do sistema de arquivos
        for p in gpt["parts"]:
            nd = "/dev/" + nome_part(disco, p["idx"] + 1)
            if blkid_campo(nd, "LABEL") == "PROPRIA_RAIZ":
                dev_raiz = nd
            if blkid_campo(nd, "LABEL") == "PROPRIA_DADOS":
                dev_dados = nd
    if dev_raiz is None or dev_dados is None:
        status("ERRO: instalacao Propria nao encontrada em %s "
               "(faltam PROPRIA_RAIZ/PROPRIA_DADOS)" % disco)
        return 1
    uuid_raiz = blkid_campo(dev_raiz, "UUID")
    if not uuid_raiz:
        status("ERRO: UUID da particao raiz nao identificado")
        return 1
    if dev_raiz in particoes_montadas(disco):
        status("ERRO: a particao raiz %s esta montada - "
               "recuperacao recusada" % dev_raiz)
        return 1
    status("FASE: restaurando a base do sistema em %s" % dev_raiz)
    os.makedirs(MNT_RAIZ, exist_ok=True)
    run(["mount", dev_raiz, MNT_RAIZ])
    try:
        preservados = {}
        for rel in ("etc/fstab", "etc/hostname"):
            p = os.path.join(MNT_RAIZ, rel)
            if os.path.exists(p):
                with open(p, "rb") as f:
                    preservados[rel] = f.read()
        copiar_sistema(MNT_RAIZ)
        for rel, conteudo in preservados.items():
            with open(os.path.join(MNT_RAIZ, rel), "wb") as f:
                f.write(conteudo)
        status("FASE: reparando o bootloader (GRUB)")
        instalar_grub(disco, dev_esp, uuid_raiz,
                      plano.get("firmware", "ambos"),
                      fstab_pronto=preservados.get("etc/fstab"))
    finally:
        subprocess.run(["umount", MNT_RAIZ], capture_output=True)
        if dev_esp:
            subprocess.run(["umount", MNT_ESP], capture_output=True)
    run(["sync"])
    status("CONCLUIDO: recuperacao terminada em %s - dados e senhas "
           "nao foram tocados; remova a midia e reinicie pelo disco"
           % disco)
    return 0


PULAR = {"proc", "sys", "dev", "run", "tmp", "media", "mnt",
         ".modloop"}


def _du_bytes(caminho):
    """Soma os bytes dos arquivos sob o caminho (sem seguir links
    de diretorio; erro de leitura conta 0)."""
    total = 0
    for raiz, _dirs, arqs in os.walk(caminho):
        for a in arqs:
            try:
                total += os.path.getsize(os.path.join(raiz, a))
            except OSError:
                pass
    return total


def copiar_sistema(alvo):
    # build118 (SPEC-progresso): fracao REAL da copia, em bytes.
    # O denominador e medido na origem com a mesma funcao que mede
    # o destino (o /opt entra sem o dados live, que a copia exclui
    # de proposito); uma thread publica "PROG:<pct>|..." no arquivo
    # de estado a cada ~1,5 s quando o % muda, e a tela 5 do
    # instalador desenha a barra. Teto de 99 ate a copia terminar
    # de fato - a fase seguinte anuncia o fim.
    total_origem = 0
    for nome in sorted(os.listdir("/")):
        if nome in PULAR:
            continue
        total_origem += _du_bytes("/" + nome)
        if nome == "opt":
            total_origem -= _du_bytes("/opt/propria/dados")
    base_destino = _du_bytes(alvo)
    parar = threading.Event()

    def _monitor():
        ultimo = -1
        while not parar.wait(1.5):
            if total_origem <= 0:
                continue
            feitos = _du_bytes(alvo) - base_destino
            pct = int(feitos * 100 / total_origem)
            if pct < 0:
                pct = 0
            if pct > 99:
                pct = 99
            if pct != ultimo:
                ultimo = pct
                status("PROG:%d|copiando o sistema" % pct)

    threading.Thread(target=_monitor, daemon=True).start()
    for nome in sorted(os.listdir("/")):
        src = "/" + nome
        dst = os.path.join(alvo, nome)
        if nome in PULAR:
            os.makedirs(dst, exist_ok=True)
            continue
        if nome == "opt":
            run(["cp", "-a", "/opt", alvo + "/"])
            # o conteudo do dados live NAO vai para a raiz instalada
            dd = os.path.join(alvo, "opt/propria/dados")
            subprocess.run(["rm", "-rf", dd], capture_output=True)
            os.makedirs(dd, exist_ok=True)
            continue
        if nome == "lib":
            # Na RECUPERACAO o alvo ja tem lib/modules e
            # lib/firmware como diretorios reais (a instalacao os
            # converteu), enquanto no live sao symlinks p/ o
            # modloop: o cp -a travaria no conflito symlink x dir.
            # Remove os dois do alvo; a conversao abaixo os recopia
            # como arvores reais.
            for sub in ("modules", "firmware"):
                dst_sub = os.path.join(alvo, "lib", sub)
                if os.path.islink(dst_sub) or os.path.isdir(dst_sub):
                    subprocess.run(["rm", "-rf", dst_sub],
                                   capture_output=True)
            run(["cp", "-a", src, alvo + "/"])
            continue
        run(["cp", "-a", src, alvo + "/"])
    # tmp com 1777; diretorios vazios essenciais
    os.chmod(os.path.join(alvo, "tmp"), 0o1777)
    for d in ("dev", "proc", "sys", "run", "media", "mnt"):
        os.makedirs(os.path.join(alvo, d), exist_ok=True)
    # /lib/modules e /lib/firmware: no live sao links p/ o modloop;
    # no disco viram arvores reais copiadas do alvo dos links.
    for sub in ("modules", "firmware"):
        dst = os.path.join(alvo, "lib", sub)
        src = "/lib/" + sub
        if os.path.islink(dst) or (os.path.islink(src) and
                                   not os.path.isdir(dst)):
            if os.path.islink(dst):
                os.unlink(dst)
            if os.path.isdir(src):
                run(["cp", "-aL", src, os.path.join(alvo, "lib") + "/"])
    # ajustes do modo instalado
    ml = os.path.join(alvo, "etc/runlevels/sysinit/modloop")
    if os.path.islink(ml) or os.path.exists(ml):
        os.unlink(ml)
    with open(os.path.join(alvo, "etc/fstab"), "w") as f:
        pass  # preenchido em instalar_grub (precisa do UUID)
    with open(os.path.join(alvo, "etc/apk/repositories"), "w") as f:
        f.write("https://dl-cdn.alpinelinux.org/alpine/v3.21/main\n"
                "https://dl-cdn.alpinelinux.org/alpine/v3.21/community\n")
    os.makedirs(os.path.join(alvo, "boot/grub"), exist_ok=True)
    # O /etc copiado e o da RAM do live: ele ja traz os usuarios
    # efemeros criados no boot da sessao live (nas com a senha
    # ALEATORIA daquela sessao, e qbit) e as chaves de host do
    # dropbear geradas na sessao. Se ficarem, o 05-usuarios.start
    # do sistema instalado ve o nas pronto, NAO aplica o hash da
    # senha definida na instalacao (que esta em
    # dados/.config/usuarios.shadow) e o stop ainda sobrescreve o
    # arquivo salvo com o hash aleatorio. Expurga os dois usuarios
    # dos arquivos de contas do alvo (o start os recria no 1o boot
    # instalado, aplicando o hash salvo) e apaga as chaves de host
    # (o dropbear gera as da propria maquina).
    for arq in ("passwd", "shadow", "group", "gshadow",
                "passwd-", "shadow-", "group-", "gshadow-"):
        p = os.path.join(alvo, "etc", arq)
        if os.path.exists(p):
            with open(p, errors="replace") as f:
                linhas = f.readlines()
            with open(p, "w") as f:
                f.writelines(l for l in linhas
                             if not l.startswith(("nas:", "qbit:")))
    db = os.path.join(alvo, "etc/dropbear")
    if os.path.isdir(db):
        for nome in os.listdir(db):
            if "host_key" in nome:
                os.unlink(os.path.join(db, nome))
    for arq, dst in (("vmlinuz-lts", "boot/vmlinuz-lts"),
                     ("initramfs-lts", "boot/initramfs-lts")):
        run(["cp", "-a", os.path.join(PAYLOAD, arq),
             os.path.join(alvo, dst)])
    parar.set()


def preparar_dados(mnt):
    for d in ("midia", "downloads", "arquivos", ".config"):
        os.makedirs(os.path.join(mnt, d), exist_ok=True)
    src = "/opt/propria/dados/midia/leia-me.txt"
    if os.path.exists(src):
        run(["cp", "-a", src, os.path.join(mnt, "midia") + "/"])


def detectar_outro_sistema(disco, uuid_raiz):
    """Procura OUTRO sistema nas demais particoes ext do disco,
    para a entrada de dual boot do grub.cfg. Cada candidata e
    montada SOMENTE LEITURA com noload (nem o journal do ext e
    tocado) e desmontada em seguida; le /etc/os-release e procura
    kernel/initrd em /boot. Devolve {"nome","uuid","kernel",
    "initrd"} ou None. NUNCA levanta excecao: o dual boot e um
    acrescimo - ele nao pode derrubar uma instalacao boa."""
    try:
        gpt = ler_gpt("/dev/" + disco)
        if gpt is None:
            return None
        mnt = "/mnt/propria-outro"
        os.makedirs(mnt, exist_ok=True)
        melhor = None
        for p in sorted(gpt["parts"], key=lambda q: q["first"]):
            if p["nome"] in ("PROPRIA_RAIZ", "PROPRIA_DADOS",
                             "ESP", "BIOSBOOT"):
                continue
            nd = "/dev/" + nome_part(disco, p["idx"] + 1)
            if blkid_campo(nd, "TYPE") not in ("ext2", "ext3",
                                               "ext4"):
                continue
            uuid_p = blkid_campo(nd, "UUID")
            if not uuid_p or uuid_p == uuid_raiz:
                continue
            r = subprocess.run(["mount", "-o", "ro,noload", "-t",
                                "ext4", nd, mnt],
                               capture_output=True, text=True)
            if r.returncode != 0:
                continue
            try:
                nome = ""
                osrel = os.path.join(mnt, "etc/os-release")
                if os.path.exists(osrel):
                    with open(osrel, errors="replace") as f:
                        for linha in f:
                            if linha.startswith("PRETTY_NAME="):
                                nome = linha.split("=", 1)[1] \
                                    .strip().strip('"')
                                break
                kernel = initrd = ""
                bootdir = os.path.join(mnt, "boot")
                if os.path.isdir(bootdir):
                    vs = sorted(n for n in os.listdir(bootdir)
                                if n.startswith("vmlinuz"))
                    if vs:
                        esc = "vmlinuz" if "vmlinuz" in vs else vs[-1]
                        kernel = "/boot/" + esc
                        suf = esc[len("vmlinuz"):]
                        for cand in ("/boot/initrd.img" + suf,
                                     "/boot/initrd" + suf,
                                     "/boot/initramfs" + suf + ".img",
                                     "/boot/initrd.img",
                                     "/boot/initrd"):
                            if os.path.exists(mnt + cand):
                                initrd = cand
                                break
                if nome or kernel:
                    cand = {"nome": nome or "Outro sistema",
                            "uuid": uuid_p, "kernel": kernel,
                            "initrd": initrd}
                    if kernel:
                        return cand
                    if melhor is None:
                        melhor = cand
            finally:
                subprocess.run(["umount", mnt], capture_output=True)
        return melhor
    except Exception:  # noqa: BLE001 - enfeite nao derruba instalacao
        return None


def instalar_grub(disco, dev_esp, uuid_raiz, firmware="bios",
                  fstab_pronto=None):
    alvo = MNT_RAIZ
    with open(os.path.join(alvo, "etc/fstab"), "wb") as f:
        if fstab_pronto is not None:
            f.write(fstab_pronto)
        else:
            f.write(("UUID=%s / ext4 rw,relatime 0 1\n"
                     % uuid_raiz).encode())
    cfg = (
        "set timeout=3\nset default=0\n"
        "menuentry \"Propria OS 9.1.2\" {\n"
        "  search --no-floppy --fs-uuid --set=root %s\n"
        "  linux /boot/vmlinuz-lts root=UUID=%s rootfstype=ext4 "
        "rootflags=rw quiet console=tty1 console=ttyS0,115200\n"
        "  initrd /boot/initramfs-lts\n"
        "}\n" % (uuid_raiz, uuid_raiz))
    outro = detectar_outro_sistema(disco, uuid_raiz)
    if outro:
        nome_menu = outro["nome"].replace('"', "'")
        cfg += "menuentry \"%s (dual boot)\" {\n" % nome_menu
        cfg += "  search --no-floppy --fs-uuid --set=root %s\n" \
            % outro["uuid"]
        if outro["kernel"]:
            cfg += "  linux %s root=UUID=%s ro quiet\n" \
                % (outro["kernel"], outro["uuid"])
            if outro["initrd"]:
                cfg += "  initrd %s\n" % outro["initrd"]
        else:
            cfg += "  chainloader +1\n"
        cfg += "}\n"
        print("dual boot: outro sistema no menu do GRUB: %s "
              "(uuid %s, kernel %s)"
              % (outro["nome"], outro["uuid"],
                 outro["kernel"] or "chainloader"), flush=True)
    with open(os.path.join(alvo, "boot/grub/grub.cfg"), "w") as f:
        f.write(cfg)
    grub = os.path.join(PAYLOAD, "grub")
    env = dict(os.environ)
    env["PATH"] = grub + "/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    env["LD_LIBRARY_PATH"] = grub + "/lib"
    gi = grub + "/bin/grub-install"
    # build140 (auditoria 1.2): cada ramo condicionado ao
    # firmware pedido - bios so roda o i386-pc; efi so roda o
    # ramo EFI/NVRAM; ambos roda os dois.
    if firmware in ("bios", "ambos"):
        r = subprocess.run([gi, "--target=i386-pc",
                            "--directory=" + grub + "/grub-lib/i386-pc",
                            "--boot-directory=" + alvo + "/boot",
                            "--recheck", "/dev/" + disco],
                           capture_output=True, text=True, env=env)
        print(r.stdout, r.stderr, flush=True)
        if r.returncode != 0:
            raise RuntimeError("grub-install BIOS falhou")
    if dev_esp and firmware in ("efi", "ambos"):
        os.makedirs(MNT_ESP, exist_ok=True)
        subprocess.run(["modprobe", "vfat"], capture_output=True)
        run(["mount", "-t", "vfat", dev_esp, MNT_ESP])
        if disco_removivel(disco):
            # build113 (SPEC-uefi-boot.md): alvo REMOVIVEL de
            # verdade (pendrive) mantem o comportamento
            # historico: so o caminho generico
            # \EFI\BOOT\BOOTX64.EFI, sem tocar no NVRAM -
            # midia removivel nao registra entrada na maquina.
            r = subprocess.run([gi, "--target=x86_64-efi",
                                "--directory=" + grub +
                                "/grub-lib/x86_64-efi",
                                "--boot-directory=" + alvo + "/boot",
                                "--efi-directory=" + MNT_ESP,
                                "--removable", "--recheck"],
                               capture_output=True, text=True,
                               env=env)
            print(r.stdout, r.stderr, flush=True)
            if r.returncode != 0:
                raise RuntimeError("grub-install EFI falhou")
            print("UEFI: disco removivel - carregador so no "
                  "caminho generico; firmware nao tocado (por "
                  "desenho)", flush=True)
        else:
            # build113 (SPEC-uefi-boot.md): disco FIXO registra
            # a entrada "PropriaOS" no firmware. O modo antigo
            # (--removable) nao registrava nada e a maquina
            # ligava direto no outro sistema. Sem sessao UEFI
            # nao ha como registrar: erro visivel, nunca
            # sucesso silencioso sem boot.
            if not efivars_pronto():
                raise RuntimeError(
                    "entrada UEFI nao registrada: a sessao de "
                    "instalacao nao foi iniciada em modo UEFI "
                    "(/sys/firmware/efi ausente) e o firmware "
                    "nao aceita registro nesse modo. Reinicie "
                    "a midia de instalacao em modo UEFI e rode "
                    "a instalacao (ou a recuperacao) de novo")
            r = subprocess.run([gi, "--target=x86_64-efi",
                                "--directory=" + grub +
                                "/grub-lib/x86_64-efi",
                                "--boot-directory=" + alvo + "/boot",
                                "--efi-directory=" + MNT_ESP,
                                "--bootloader-id=PropriaOS",
                                "--recheck"],
                               capture_output=True, text=True,
                               env=env)
            print(r.stdout, r.stderr, flush=True)
            if r.returncode != 0:
                raise RuntimeError("grub-install EFI falhou")
            verificar_entrada_uefi("PropriaOS")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001 - o status e o contrato
        status("ERRO: %s" % e)
        sys.exit(1)
