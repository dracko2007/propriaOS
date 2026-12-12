# expandir.py - expansao automatica da particao PROPRIA_DADOS no
# primeiro boot (Propria OS 9.0), estilo Raspberry Pi: a imagem
# combinada tem 2 GiB, mas o disco de dados cresce ate o fim do disco.
#
# Desenho conservador (qualquer duvida/erro = nao mexe e loga):
#   - So age se a particao PROPRIA_DADOS for a ULTIMA do GPT e houver
#     pelo menos 1 MiB livre atras dela.
#   - Reescreve o GPT com a logica de CRC do build_combined.py: move o
#     cabecalho/array de backup para o fim real do disco, estica a
#     entrada da particao e atualiza a entrada hibrida 0x83 do MBR.
#   - Avisa o kernel do novo tamanho (BLKPG no caminho
#     direto, LOOP_SET_CAPACITY no loop) e roda resize2fs com
#     tamanho EXPLICITO no dispositivo montado (build107).
#   - Idempotente por construcao: se a particao ja alcanca o fim do
#     disco, nada muda.
import fcntl, os, struct, subprocess, sys, zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ota_comum import dados_montados, log

ESIZE = 128
LOOP_SET_CAPACITY = 0x4C07


def _blkpg(fd, op, num, first, last):
    """ioctl BLKPG (mesma construcao de instalador/instalar.py):
    op 3 = BLKPG_RESIZE_PARTITION. Avisa o kernel de que a
    particao 'num' do disco aberto em 'fd' agora vai de 'first'
    a 'last' (setores de 512), sem reler a tabela inteira."""
    import ctypes
    part = ctypes.create_string_buffer(152)
    struct.pack_into("<qq", part, 0, first * 512,
                     (last - first + 1) * 512)
    struct.pack_into("<i", part, 16, num)
    arg = ctypes.create_string_buffer(24)
    struct.pack_into("<iii", arg, 0, op, 0, 152)
    struct.pack_into("<Q", arg, 16, ctypes.addressof(part))
    # build108/B (segunda revisao externa, CONFIRMADO): BLKPG no
    # kernel e _IO(0x12, 105) = 0x1269. A forma antiga montava
    # _IOW(0x12, 105, 24) = 0x40181269 -> ENOTTY: o aviso ao
    # kernel NUNCA funcionou (a expansao se salvava pelo resize
    # explicito e pela retentativa no boot seguinte). Ver
    # instalar.py, mesma correcao.
    BLKPG = 0x1269  # _IO(0x12, 105)
    fcntl.ioctl(fd, BLKPG, arg, True)


LOOP_GET_STATUS64 = 0x4C05
LOOP_SET_STATUS64 = 0x4C04


def aplicar_sizelimit_loop(fd, limite_bytes):
    """build107/C1-B (equivalente do losetup --sizelimit, que o
    BusyBox 1.37 da imagem NAO tem): grava lo_sizelimit no
    dispositivo loop via LOOP_SET_STATUS64, preservando os
    demais campos do LOOP_GET_STATUS64. O teto e a extensao
    alvo da particao: mesmo que algo escreva alem do filesystem,
    o loop nao entrega um byte alem do ultimo setor utilizavel
    da GPT. struct loop_info64: sizelimit no offset 32 (u64)."""
    import ctypes
    info = ctypes.create_string_buffer(232)
    fcntl.ioctl(fd, LOOP_GET_STATUS64, info, True)
    struct.pack_into("<Q", info, 32, limite_bytes)
    fcntl.ioctl(fd, LOOP_SET_STATUS64, info, True)


def avisar_kernel_direto(disco, num, primeiro, ultimo):
    """build107/C1-A: no caminho direto (particao real), depois
    de reescrever a GPT o kernel continua vendo o tamanho antigo
    ate ser avisado. BLKPG_RESIZE_PARTITION resolve sem partprobe
    (que falharia com o disco em uso). Falha aqui nao e fatal: o
    resize2fs abaixo denuncia e o proximo boot tenta de novo.
    build108/B: o 'start' enviado e o da propria GPT, que na
    expansao NUNCA muda (so o fim cresce) - logo bate byte a
    byte com o /sys/class/block/<part>/start que o kernel ja
    conhece, como o RESIZE exige. E a falha do ioctl e LOGADA
    (nada de except silencioso): ver o log() no except abaixo."""
    try:
        fd = os.open(disco, os.O_RDWR)
        try:
            _blkpg(fd, 3, num, primeiro, ultimo)
        finally:
            os.close(fd)
        log("expansao: kernel avisado via BLKPG (%s particao %d "
            "-> ultimo setor %d)" % (disco, num, ultimo))
        return True
    except OSError as e:
        log("expansao: BLKPG falhou (%r); resize2fs dira a "
            "verdade e o proximo boot tenta de novo" % e)
        return False


def ler(f, lba, n=1):
    f.seek(lba * 512)
    return bytearray(f.read(512 * n))


def achar_particao():
    """Devolve (disco, numero_da_particao, dispositivo_montado) ou None."""
    fonte = None
    with open("/proc/mounts") as f:
        for linha in f:
            partes = linha.split()
            if len(partes) >= 2 and partes[1] == "/opt/propria/dados":
                fonte = partes[0]
                break
    if not fonte or not fonte.startswith("/dev/"):
        return None
    nome = os.path.basename(fonte)
    base = "/sys/class/block/" + nome
    if os.path.exists(os.path.join(base, "partition")):
        with open(os.path.join(base, "partition")) as f:
            num = int(f.read().strip())
        disco = os.path.basename(os.path.dirname(os.readlink(base)))
        return "/dev/" + disco, num, fonte
    if os.path.exists(os.path.join(base, "loop", "offset")):
        with open(os.path.join(base, "loop", "offset")) as f:
            offset = int(f.read().strip())
        primeiro_lba = offset // 512
        for cand in sorted(os.listdir("/sys/class/block")):
            if os.path.exists("/sys/class/block/%s/partition" % cand):
                continue
            dev = "/dev/" + cand
            if not os.path.exists(dev):
                continue
            try:
                with open(dev, "rb") as f:
                    hdr = ler(f, 1)
                    if hdr[0:8] != b"EFI PART":
                        continue
                    nent = struct.unpack_from("<I", hdr, 80)[0]
                    elba = struct.unpack_from("<Q", hdr, 72)[0]
                    entries = ler(f, elba, (nent * ESIZE + 511) // 512)
                    for i in range(nent):
                        e = entries[i * ESIZE:(i + 1) * ESIZE]
                        if struct.unpack_from("<Q", e, 32)[0] == primeiro_lba:
                            return dev, i + 1, fonte
            except OSError:
                continue
    return None


def tamanho_disco(disco):
    # os.path.getsize() devolve 0 para block device; o tamanho real
    # vem do sysfs (em setores de 512) ou do ioctl BLKGETSIZE64.
    nome = os.path.basename(disco)
    try:
        with open("/sys/class/block/%s/size" % nome) as f:
            return int(f.read().strip()) * 512
    except (OSError, ValueError):
        pass
    try:
        fd = os.open(disco, os.O_RDONLY)
        try:
            return struct.unpack(
                "Q", fcntl.ioctl(fd, 0x80081272, struct.pack("Q", 0)))[0]
        finally:
            os.close(fd)
    except OSError:
        return os.path.getsize(disco)


def expandir():
    if not dados_montados():
        print("ota: disco de dados nao montado; expansao pulada")
        return 0
    achado = achar_particao()
    if not achado:
        log("expansao: nao localizei a particao PROPRIA_DADOS; nada feito")
        return 0
    disco, num, fonte = achado
    tamanho = tamanho_disco(disco)
    total = tamanho // 512
    with open(disco, "r+b") as f:
        hdr = ler(f, 1)
        if hdr[0:8] != b"EFI PART":
            log("expansao: %s sem GPT; nada feito" % disco)
            return 0
        hsize = struct.unpack_from("<I", hdr, 12)[0]
        nent = struct.unpack_from("<I", hdr, 80)[0]
        esize = struct.unpack_from("<I", hdr, 84)[0]
        elba = struct.unpack_from("<Q", hdr, 72)[0]
        if esize != ESIZE or nent * ESIZE > 512 * 64:
            log("expansao: geometria GPT inesperada; nada feito")
            return 0
        arr_setores = (nent * ESIZE + 511) // 512
        entries = ler(f, elba, arr_setores)
        idx = num - 1
        entrada = entries[idx * ESIZE:(idx + 1) * ESIZE]
        if entrada[0:16] == b"\x00" * 16:
            log("expansao: entrada GPT %d vazia; nada feito" % num)
            return 0
        primeiro, ultimo = struct.unpack_from("<QQ", entrada, 32)
        # E a ultima particao (maior last_lba entre as nao vazias)?
        maior = 0
        for i in range(nent):
            e = entries[i * ESIZE:(i + 1) * ESIZE]
            if e[0:16] != b"\x00" * 16:
                maior = max(maior, struct.unpack_from("<Q", e, 40)[0])
        if ultimo != maior:
            log("expansao: PROPRIA_DADOS nao e a ultima particao; nada feito")
            return 0
        backup_lba = total - 1
        backup_arr = backup_lba - arr_setores
        novo_ultimo = backup_arr - 1
        # build107/C1-A (armadilha da idempotencia): a particao
        # pode ja estar no tamanho final NO DISCO - um boot
        # anterior gravou a GPT mas o resize2fs nao cresceu o
        # filesystem porque o kernel nao foi avisado do tamanho
        # novo. Retornar aqui condenava o fs a ficar pequeno
        # para sempre. Agora: sem escrita nova na GPT, mas o
        # fluxo SEGUE para avisar o kernel e rodar o resize2fs
        # (idempotente), ate o fs alcancar a particao.
        ja_no_tamanho = novo_ultimo - ultimo < 2048
        alvo_ultimo = ultimo if ja_no_tamanho else novo_ultimo
        if ja_no_tamanho:
            log("expansao: particao ja alcanca o fim do disco; "
                "conferindo se o filesystem acompanhou")
        if not ja_no_tamanho:
            struct.pack_into("<Q", entries, idx * ESIZE + 40, novo_ultimo)
            crc_e = zlib.crc32(bytes(entries)) & 0xFFFFFFFF
            # Cabecalho primario
            struct.pack_into("<Q", hdr, 32, backup_lba)
            struct.pack_into("<Q", hdr, 48, novo_ultimo)
            struct.pack_into("<I", hdr, 88, crc_e)
            struct.pack_into("<I", hdr, 16, 0)
            struct.pack_into("<I", hdr, 16,
                             zlib.crc32(bytes(hdr[:hsize])) & 0xFFFFFFFF)
            f.seek(elba * 512)
            f.write(bytes(entries))
            f.seek(512)
            f.write(bytes(hdr))
            # Backup no fim real do disco
            bhdr = bytearray(hdr)
            struct.pack_into("<Q", bhdr, 24, backup_lba)
            struct.pack_into("<Q", bhdr, 32, 1)
            struct.pack_into("<Q", bhdr, 72, backup_arr)
            struct.pack_into("<I", bhdr, 16, 0)
            struct.pack_into("<I", bhdr, 16,
                             zlib.crc32(bytes(bhdr[:hsize])) & 0xFFFFFFFF)
            f.seek(backup_arr * 512)
            f.write(bytes(entries))
            f.seek(backup_lba * 512)
            f.write(bytes(bhdr))
            # MBR: entrada protetiva 0xEE cobre o disco; entrada hibrida
            # 0x83 da particao de dados acompanha o novo tamanho.
            f.seek(0)
            mbr = bytearray(f.read(512))
            for i in range(4):
                off = 446 + i * 16
                tipo = mbr[off + 4]
                ini = struct.unpack_from("<I", mbr, off + 8)[0]
                if tipo == 0xEE:
                    struct.pack_into("<I", mbr, off + 12,
                                     min(total - 1, 0xFFFFFFFF))
                elif tipo == 0x83 and ini == primeiro:
                    struct.pack_into("<I", mbr, off + 12,
                                     novo_ultimo - primeiro + 1)
            f.seek(0)
            f.write(bytes(mbr))
            f.flush()
            os.fsync(f.fileno())
    if not ja_no_tamanho:
        log("expansao: particao %d de %s esticada ate o setor %d (disco: %d MiB)"
            % (num, disco, novo_ultimo, tamanho // 1048576))
        print("ota: particao de dados expandida em %s" % disco)
    # build107/C1-B: tamanho final do filesystem em setores,
    # derivado do novo_ultimo calculado a partir da GPT
    # (backup_arr - 1) - calculado ANTES de avisar o kernel
    # porque o caminho loop usa o mesmo numero como sizelimit.
    tamanho_fs = alvo_ultimo - primeiro + 1
    # Avisa o kernel do tamanho (novo ou confirmado) ANTES do
    # resize2fs, nos dois caminhos (build107/C1-A):
    if "loop" in fonte:
        try:
            fd = os.open(fonte, os.O_RDWR)
            try:
                # Teto do loop = extensao alvo da particao
                # (build107/C1-B); falha nao e fatal: o
                # resize2fs com tamanho explicito, logo
                # abaixo, continua sendo barreira.
                try:
                    aplicar_sizelimit_loop(fd, tamanho_fs * 512)
                except OSError as e:
                    log("expansao: LOOP_SET_STATUS64 (sizelimit) "
                        "falhou (%r); seguindo" % e)
                fcntl.ioctl(fd, LOOP_SET_CAPACITY, 0)
            finally:
                os.close(fd)
        except OSError as e:
            log("expansao: LOOP_SET_CAPACITY falhou (%r); seguindo" % e)
    else:
        avisar_kernel_direto(disco, num, primeiro, alvo_ultimo)
    # build107/C1-B: resize2fs SEMPRE com tamanho explicito em
    # setores ('s'). Sem tamanho, o resize2fs cresce ate o fim
    # do dispositivo - no caminho loop isso passava por cima
    # do array/cabecalho da GPT de backup.
    r = subprocess.run(["resize2fs", fonte, "%ds" % tamanho_fs],
                       capture_output=True, text=True)
    log("expansao: resize2fs %s -> rc=%d %s"
        % (fonte, r.returncode, (r.stdout + r.stderr).strip()[:200]))
    print("ota: resize2fs em %s rc=%d" % (fonte, r.returncode))
    return 0


def main():
    try:
        return expandir()
    except Exception as e:
        log("expansao: ERRO inesperado: %r; nada alterado alem do log" % e)
        return 0


if __name__ == "__main__":
    sys.exit(main())
