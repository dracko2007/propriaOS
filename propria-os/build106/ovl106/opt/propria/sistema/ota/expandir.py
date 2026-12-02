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
#   - Depois roda resize2fs no dispositivo montado.
#   - Idempotente por construcao: se a particao ja alcanca o fim do
#     disco, nada muda.
import fcntl, os, struct, subprocess, sys, zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ota_comum import dados_montados, log

ESIZE = 128
LOOP_SET_CAPACITY = 0x4C07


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
        if novo_ultimo - ultimo < 2048:  # menos de 1 MiB livre: ja expandida
            log("expansao: particao ja ocupa o disco todo; nada a fazer")
            print("ota: particao de dados ja ocupa o disco todo")
            return 0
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
    log("expansao: particao %d de %s esticada ate o setor %d (disco: %d MiB)"
        % (num, disco, novo_ultimo, tamanho // 1048576))
    print("ota: particao de dados expandida em %s" % disco)
    # Se a montagem e via loop, avisa o kernel do novo tamanho.
    if "loop" in fonte:
        try:
            fd = os.open(fonte, os.O_RDWR)
            try:
                fcntl.ioctl(fd, LOOP_SET_CAPACITY, 0)
            finally:
                os.close(fd)
        except OSError as e:
            log("expansao: LOOP_SET_CAPACITY falhou (%r); seguindo" % e)
    r = subprocess.run(["resize2fs", fonte], capture_output=True, text=True)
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
