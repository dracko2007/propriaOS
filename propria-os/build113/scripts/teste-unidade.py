#!/usr/bin/env python3
# Teste unitario (host) das pecas novas da build113 no
# instalar.py: parser de efivars, verificacao pos-instalacao e
# o argv EXATO do grub-install EFI nos dois modos (fixo x
# removivel), com um payload GRUB falso que registra de mentira.
import importlib.util
import os
import struct
import sys
import tempfile

SRC = ("/home/hatch/workspace/propria-os/build113/comp-servicos"
       "/opt/propria/sistema/instalador/instalar.py")
spec = importlib.util.spec_from_file_location("instalar", SRC)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

GUID = "8be4df61-93ca-11d2-aa0d-00e098032b8c"
resultados = []


def nota(nome, ok):
    resultados.append((nome, ok))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)


def var_boot(num, rotulo):
    desc = rotulo.encode("utf-16-le") + b"\x00\x00"
    corpo = struct.pack("<IH", 1, 0) + desc + b"\x01\x02\x03\x04"
    return struct.pack("<I", 0x7) + corpo


def monta_efivars(d, entradas, ordem):
    for num, rotulo in entradas.items():
        with open(os.path.join(d, "Boot%04X-%s" % (num, GUID)),
                  "wb") as f:
            f.write(var_boot(num, rotulo))
    with open(os.path.join(d, "BootOrder-" + GUID), "wb") as f:
        f.write(struct.pack("<I", 0x7) +
                struct.pack("<%dH" % len(ordem), *ordem))
    with open(os.path.join(d, "BootCurrent-" + GUID), "wb") as f:
        f.write(struct.pack("<IH", 0x7, ordem[0] if ordem else 0))


# ---------- 1. parser + verificacao ----------
tmp = tempfile.mkdtemp()
mod.EFIVARS = tmp
monta_efivars(tmp, {2: "debian", 5: "PropriaOS"}, [2, 5])
ent, ordem = mod.entradas_uefi()
nota("parser: rotulos lidos", ent.get(2) == "debian" and
     ent.get(5) == "PropriaOS")
nota("parser: BootOrder lida", ordem == [2, 5])
try:
    mod.verificar_entrada_uefi("PropriaOS")
    nota("verificacao: PropriaOS presente passa", True)
except RuntimeError as e:
    nota("verificacao: PropriaOS presente passa (%s)" % e, False)
try:
    mod.verificar_entrada_uefi("OutraCoisa")
    nota("verificacao: rotulo ausente levanta", False)
except RuntimeError:
    nota("verificacao: rotulo ausente levanta", True)
monta_efivars(tmp, {5: "PropriaOS"}, [2])  # fora da BootOrder
try:
    mod.verificar_entrada_uefi("PropriaOS")
    nota("verificacao: fora da BootOrder levanta", False)
except RuntimeError:
    nota("verificacao: fora da BootOrder levanta", True)

# ---------- 2. instalar_grub com payload falso ----------
raiz = tempfile.mkdtemp()
esp = tempfile.mkdtemp()
os.makedirs(os.path.join(raiz, "boot/grub"))
os.makedirs(os.path.join(raiz, "etc"))
payload = tempfile.mkdtemp()
os.makedirs(os.path.join(payload, "grub/bin"))
os.makedirs(os.path.join(payload, "grub/grub-lib"))
argvlog = os.path.join(tmp, "argv.log")
gi = os.path.join(payload, "grub/bin/grub-install")
with open(gi, "w") as f:
    f.write("#!/usr/bin/env python3\n"
            "import os, struct, sys\n"
            "args = sys.argv[1:]\n"
            "open(%r, 'a').write(' '.join(args) + '\\n')\n"
            "if not any(a.startswith('--efi-directory=') "
            "for a in args):\n"
            "    sys.exit(0)  # chamada BIOS: so registra\n"
            "efi = [a.split('=', 1)[1] for a in args "
            "if a.startswith('--efi-directory=')][0]\n"
            "if '--removable' in args:\n"
            "    d = os.path.join(efi, 'EFI', 'BOOT')\n"
            "    os.makedirs(d, exist_ok=True)\n"
            "    open(os.path.join(d, 'BOOTX64.EFI'), 'w')"
            ".write('x')\n"
            "else:\n"
            "    bid = [a.split('=', 1)[1] for a in args if "
            "a.startswith('--bootloader-id=')][0]\n"
            "    d = os.path.join(efi, 'EFI', bid)\n"
            "    os.makedirs(d, exist_ok=True)\n"
            "    open(os.path.join(d, 'grubx64.efi'), 'w')"
            ".write('x')\n"
            "    # registra de mentira no EFIVARS do teste\n"
            "    ev = %r\n"
            "    desc = bid.encode('utf-16-le') + b'\\x00\\x00'\n"
            "    corpo = struct.pack('<IH', 1, 0) + desc + "
            "b'\\x01\\x02'\n"
            "    open(os.path.join(ev, 'Boot0009-' + %r), 'wb')"
            ".write(struct.pack('<I', 7) + corpo)\n"
            "    open(os.path.join(ev, 'BootOrder-' + %r), "
            "'wb').write(struct.pack('<IHHH', 7, 9, 2, 5))\n"
            % (argvlog, tmp, GUID, GUID))
os.chmod(gi, 0o755)

mod.PAYLOAD = payload
mod.MNT_RAIZ = raiz
mod.MNT_ESP = esp
mod.detectar_outro_sistema = lambda d, u: None
mod.run = lambda cmd, **kw: ""
import subprocess as _sp
_orig_run = _sp.run


def fake_run(cmd, **kw):
    if cmd and cmd[0] in ("mount", "modprobe", "umount"):
        class R:
            returncode = 0
            stdout = ""
            stderr = ""
        return R()
    return _orig_run(cmd, **kw)


mod.subprocess.run = fake_run

# 2a. disco FIXO
monta_efivars(tmp, {2: "debian", 5: "PropriaOS"}, [2, 5])
mod.disco_removivel = lambda d: False
try:
    mod.instalar_grub("sdz", "/dev/sdz1", "uuid-teste")
    nota("instalar_grub fixo: conclui com entrada registrada",
         True)
except Exception as e:
    nota("instalar_grub fixo: conclui (%s)" % e, False)
argv = open(argvlog).read()
efi_linhas = [l for l in argv.splitlines() if "x86_64-efi" in l]
nota("argv fixo: SEM --removable",
     efi_linhas and "--removable" not in efi_linhas[-1])
nota("argv fixo: COM --bootloader-id=PropriaOS",
     efi_linhas and "--bootloader-id=PropriaOS" in efi_linhas[-1])
nota("argv: passo BIOS i386-pc intacto",
     any("i386-pc" in l for l in argv.splitlines()))
nota("fixo: \\EFI\\PropriaOS\\grubx64.efi criado",
     os.path.exists(os.path.join(esp, "EFI", "PropriaOS",
                                 "grubx64.efi")))

# 2b. disco REMOVIVEL
mod.disco_removivel = lambda d: True
os.remove(argvlog)
try:
    mod.instalar_grub("sdz", "/dev/sdz1", "uuid-teste")
    nota("instalar_grub removivel: conclui", True)
except Exception as e:
    nota("instalar_grub removivel: conclui (%s)" % e, False)
argv = open(argvlog).read()
efi_linhas = [l for l in argv.splitlines() if "x86_64-efi" in l]
nota("argv removivel: COM --removable",
     efi_linhas and "--removable" in efi_linhas[-1])
nota("argv removivel: SEM --bootloader-id",
     efi_linhas and "--bootloader-id" not in efi_linhas[-1])
nota("removivel: \\EFI\\BOOT\\BOOTX64.EFI criado",
     os.path.exists(os.path.join(esp, "EFI", "BOOT",
                                 "BOOTX64.EFI")))

# 2c. fixo SEM sessao UEFI (efivars vazio) -> erro visivel
mod.disco_removivel = lambda d: False
vazio = tempfile.mkdtemp()
mod.EFIVARS = vazio
try:
    mod.instalar_grub("sdz", "/dev/sdz1", "uuid-teste")
    nota("fixo sem UEFI: levanta erro visivel", False)
except RuntimeError as e:
    nota("fixo sem UEFI: levanta erro visivel",
         "nao foi iniciada em modo UEFI" in str(e))
    print("  msg:", str(e)[:110], flush=True)

ok = sum(1 for _, r in resultados if r)
print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
sys.exit(0 if ok == len(resultados) else 1)
