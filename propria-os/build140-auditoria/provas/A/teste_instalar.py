#!/usr/bin/env python3
# Provas da FRENTE A (build140) sobre o instalar.py corrigido.
# Tudo com mock: nenhum disco real e tocado. run()/subprocess,
# ler_gpt, blkid e os helpers de sysfs sao substituidos.
import importlib.util
import os
import sys
import tempfile
import time
import types

time.sleep = lambda s: None  # os lacos de 20 tentativas nao esperam

BASE = os.path.expanduser(
    "~/workspace/propria-os/build140-auditoria/comp-servicos/opt/"
    "propria/sistema/instalador/instalar.py")
spec = importlib.util.spec_from_file_location("instalar", BASE)
inst = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inst)

GRUB_REAL = inst.instalar_grub  # a funcao de verdade, p/ a prova (b)

RESULTADOS = []


def registra(nome, ok, detalhe=""):
    RESULTADOS.append((nome, ok, detalhe))
    print("%s %s %s" % ("PASS" if ok else "FAIL", nome, detalhe))


_real_exists = os.path.exists


def exists_falso(path):
    if isinstance(path, str) and path.startswith("/dev/"):
        return True
    return _real_exists(path)


class Ambiente:
    """Mock comum do caminho de instalacao (modo livre)."""

    def __init__(self, uuid_val="UUID-RAIZ-1234", gpt1_parts=None,
                 gpt2_parts=None, tipos=None, rotulos=None):
        self.chamadas_run = []
        self.copiou = False
        self.grub_args = None
        self.uuid_val = uuid_val
        self.tipos = tipos or {}
        self.rotulos = rotulos or {}
        self.gpt1 = {"parts": gpt1_parts or [], "ultimo": 40000 * 2048,
                     "esize": 128, "nent": 128,
                     "raw": bytearray(128 * 128),
                     "hdr": bytearray(512), "hsize": 92}
        self.gpt2 = {"parts": gpt2_parts or []}
        self._n_gpt = 0

    def run(self, cmd, **kw):
        self.chamadas_run.append(list(cmd))
        return ""

    def ler_gpt(self, dev):
        self._n_gpt += 1
        return self.gpt1 if self._n_gpt == 1 else self.gpt2

    def blkid(self, dev, campo):
        if campo == "UUID":
            return self.uuid_val
        if campo == "TYPE":
            return self.tipos.get(dev, "")
        if campo == "LABEL":
            return self.rotulos.get(dev, "")
        return ""

    def instalar(self):
        def fake_grub(disco, dev_esp, uuid_raiz, firmware="bios",
                      fstab_pronto=None):
            self.grub_args = (disco, dev_esp, uuid_raiz, firmware)
        return fake_grub

    def aplicar(self):
        _tmp = tempfile.mkdtemp(prefix="provaMNT-")
        inst.MNT_RAIZ = os.path.join(_tmp, "raiz")
        inst.MNT_DADOS = os.path.join(_tmp, "dados")
        inst.MNT_ESP = os.path.join(_tmp, "esp")
        inst.run = self.run
        inst.ler_gpt = self.ler_gpt
        inst.blkid_campo = self.blkid
        inst.discos_proibidos = lambda: set()
        inst.alvo_e_particao = lambda d: False
        inst.setor_logico = lambda d: 512
        inst.liberar_disco = lambda d: []
        inst.garantir_modulos = lambda: None
        inst.gpt_adicionar_se_preciso = lambda *a, **k: 0
        inst.escrever_gpt = lambda *a, **k: None
        inst.reler_particoes = lambda *a, **k: None
        inst.copiar_sistema = lambda alvo: setattr(self, "copiou", True)
        inst.preparar_dados = lambda mnt: None
        inst.instalar_grub = self.instalar()
        inst.subprocess.run = lambda *a, **k: types.SimpleNamespace(
            returncode=0, stdout="", stderr="")
        os.path.exists = exists_falso


def escrever_plano(linhas):
    d = tempfile.mkdtemp(prefix="provaA-")
    senha = os.path.join(d, "senha.tmp")
    with open(senha, "w") as f:
        f.write("senha-teste\n")
    plano = os.path.join(d, "plano.ini")
    linhas = list(linhas) + ["arquivo_senha=" + senha,
                             "status=" + os.path.join(d, "status.txt")]
    with open(plano, "w") as f:
        f.write("\n".join(linhas) + "\n")
    sys.argv = ["instalar.py", plano]
    return plano


def parte(nome, idx, tipo=None, first=2048, last=4095):
    return {"idx": idx, "nome": nome,
            "tipo": tipo or inst.TIPO_LINUX,
            "first": first, "last": last, "raw": bytearray(128)}


GPT2_NOVO = [parte("ESP", 0), parte("BIOSBOOT", 1),
             parte("PROPRIA_RAIZ", 2), parte("PROPRIA_DADOS", 3)]
GPT2_PRE = [parte("", 0, tipo=inst.TIPO_ESP), parte("BIOSBOOT", 1),
            parte("PROPRIA_RAIZ", 2), parte("PROPRIA_DADOS", 3)]

# ---------- (a) ESP novo x preexistente ----------
amb = Ambiente(gpt2_parts=GPT2_NOVO)
amb.aplicar()
escrever_plano(["disco=sdb", "modo=livre", "firmware=efi",
                "confirmar_destruicao=INSTALAR", "confirmacao=sdb"])
rc = inst.main()
mkfs_vfat = [c for c in amb.chamadas_run if c[:1] == ["mkfs.vfat"]]
registra("a1 ESP novo: mkfs.vfat chamado no ESP criado",
         rc == 0 and len(mkfs_vfat) == 1
         and mkfs_vfat[0][-1] == "/dev/sdb1",
         "rc=%s mkfs_vfat=%s" % (rc, mkfs_vfat))

amb = Ambiente(gpt1_parts=[parte("", 0, tipo=inst.TIPO_ESP)],
               gpt2_parts=GPT2_PRE)
amb.aplicar()
escrever_plano(["disco=sdb", "modo=livre", "firmware=efi",
                "confirmar_destruicao=INSTALAR", "confirmacao=sdb"])
rc = inst.main()
mkfs_vfat = [c for c in amb.chamadas_run if c[:1] == ["mkfs.vfat"]]
registra("a2 ESP preexistente: mkfs.vfat NUNCA chamado nele",
         rc == 0 and not mkfs_vfat
         and amb.grub_args is not None
         and amb.grub_args[1] == "/dev/sdb1",
         "rc=%s mkfs_vfat=%s grub=%s" % (rc, mkfs_vfat, amb.grub_args))

amb = Ambiente(gpt1_parts=[parte("", 0, tipo=inst.TIPO_ESP)],
               gpt2_parts=GPT2_PRE)
amb.aplicar()
escrever_plano(["disco=sdb", "modo=livre", "firmware=bios",
                "confirmar_destruicao=INSTALAR", "confirmacao=sdb"])
rc = inst.main()
registra("a3 firmware=bios: ESP preexistente nem adotado",
         rc == 0 and amb.grub_args is not None
         and amb.grub_args[1] is None
         and not [c for c in amb.chamadas_run
                  if c[:1] == ["mkfs.vfat"]],
         "rc=%s grub=%s" % (rc, amb.grub_args))

# ---------- (b) instalar_grub condicionado ao firmware ----------
def prova_grub(firmware):
    tmp = tempfile.mkdtemp(prefix="provagrub-")
    os.makedirs(os.path.join(tmp, "etc"))
    os.makedirs(os.path.join(tmp, "boot/grub"))
    argv_list = []
    nvram = []
    real_sub_run = inst.subprocess.run
    inst.instalar_grub = GRUB_REAL
    inst.MNT_RAIZ = tmp
    inst.detectar_outro_sistema = lambda d, u: None
    inst.efivars_pronto = lambda: True
    inst.verificar_entrada_uefi = lambda r: nvram.append(r)
    inst.disco_removivel = lambda d: False
    inst.run = lambda cmd, **k: argv_list.append(list(cmd)) or ""
    inst.subprocess.run = lambda cmd, **k: (
        argv_list.append(list(cmd)),
        types.SimpleNamespace(returncode=0, stdout="", stderr=""))[1]
    try:
        inst.instalar_grub("sdb", "/dev/sdb1", "UUID-X", firmware)
    finally:
        inst.subprocess.run = real_sub_run
    return argv_list, nvram


argv, nvram = prova_grub("efi")
registra("b1 firmware=efi: grub-install i386-pc nunca chamado",
         not any("i386-pc" in " ".join(a) for a in argv)
         and any("x86_64-efi" in " ".join(a) for a in argv)
         and nvram == ["PropriaOS"],
         "argv=%s" % (argv,))
argv, nvram = prova_grub("bios")
registra("b2 firmware=bios: ramo EFI/NVRAM nunca chamado",
         any("i386-pc" in " ".join(a) for a in argv)
         and not any("x86_64-efi" in " ".join(a) for a in argv)
         and nvram == [],
         "argv=%s nvram=%s" % (argv, nvram))

# ---------- (c) UUID vazio persistente aborta antes da copia ----------
amb = Ambiente(uuid_val="", gpt2_parts=GPT2_NOVO)
amb.aplicar()
escrever_plano(["disco=sdb", "modo=livre", "firmware=bios",
                "confirmar_destruicao=INSTALAR", "confirmacao=sdb"])
rc = inst.main()
registra("c UUID vazio persistente: aborta antes da copia",
         rc == 1 and not amb.copiou, "rc=%s copiou=%s" % (rc, amb.copiou))

# ---------- (d) alvo particao recusado ----------
amb = Ambiente()
amb.aplicar()
inst.alvo_e_particao = lambda d: d == "sda2"
escrever_plano(["disco=sda2", "modo=livre", "firmware=bios",
                "confirmar_destruicao=INSTALAR", "confirmacao=sda2"])
rc = inst.main()
registra("d alvo sda2 (partition existe): recusado",
         rc == 1 and not amb.chamadas_run,
         "rc=%s run=%s" % (rc, amb.chamadas_run))

# ---------- (e) plano mirando particao ntfs recusado ----------
amb = Ambiente(gpt1_parts=[parte("", 0, first=2048, last=200000)],
               tipos={"/dev/sdb1": "ntfs"})
amb.aplicar()
escrever_plano(["disco=sdb", "modo=encolher",
                "particao_encolher=sdb1", "encolher_para_mib=30000",
                "confirmar_destruicao=INSTALAR", "confirmacao=sdb"])
rc = inst.main()
destrutivas = [c for c in amb.chamadas_run
               if c[:1] in (["mkfs.ext4"], ["mkfs.vfat"],
                            ["resize2fs"])]
registra("e encolher mirando particao ntfs: recusado pela guarda",
         rc == 1 and not destrutivas,
         "rc=%s destrutivas=%s" % (rc, destrutivas))

# ---------- (f) chave antiga nao destrava o disco de boot ----------
amb = Ambiente()
amb.aplicar()
inst.discos_proibidos = lambda: {"sdb"}
escrever_plano(["disco=sdb", "modo=livre", "firmware=bios",
                "permitir_disco_boot=sim",
                "confirmar_destruicao=INSTALAR", "confirmacao=sdb"])
rc = inst.main()
registra("f permitir_disco_boot=sim nao destrava mais",
         rc == 1 and not amb.chamadas_run, "rc=%s" % rc)

# ---------- extras: 2.5, 2.1, 2.3 ----------
amb = Ambiente()
amb.aplicar()
inst.setor_logico = lambda d: 4096
escrever_plano(["disco=sdb", "modo=livre", "firmware=bios",
                "confirmar_destruicao=INSTALAR", "confirmacao=sdb"])
rc = inst.main()
registra("g setor logico 4096 (4Kn): recusado visivelmente",
         rc == 1 and not amb.chamadas_run, "rc=%s" % rc)

amb = Ambiente(gpt1_parts=[parte("PROPRIA_RAIZ", 0),
                           parte("PROPRIA_DADOS", 1)])
amb.aplicar()
escrever_plano(["disco=sdb", "modo=reinstalar", "firmware=bios",
                "confirmar_destruicao=INSTALAR", "confirmacao=sdb"])
rc = inst.main()
mkfs = [c for c in amb.chamadas_run if c[:1] == ["mkfs.ext4"]]
registra("h reinstalar: recria so a RAIZ, DADOS sem formatar",
         rc == 0 and len(mkfs) == 1
         and mkfs[0][-1] == "/dev/sdb1" and amb.copiou,
         "rc=%s mkfs=%s" % (rc, mkfs))

amb = Ambiente(gpt2_parts=GPT2_NOVO)
amb.aplicar()
desmontagens = []
real_sub = inst.subprocess.run
def run_falha_dados(cmd, **kw):
    if list(cmd)[:1] == ["mount"] and cmd[1] == "/dev/sdb4":
        raise RuntimeError("mount dos dados falhou (mock)")
    return amb.run(cmd, **kw)
inst.run = run_falha_dados
inst.subprocess.run = lambda *a, **k: (
    desmontagens.append(list(a[0])),
    types.SimpleNamespace(returncode=0, stdout="", stderr=""))[1]
escrever_plano(["disco=sdb", "modo=livre", "firmware=bios",
                "confirmar_destruicao=INSTALAR", "confirmacao=sdb"])
try:
    inst.main()
    rc3 = "sem excecao"
except RuntimeError:
    rc3 = "excecao"
inst.subprocess.run = real_sub
registra("i mount dos dados falha: raiz desmontada no finally",
         rc3 == "excecao"
         and ["umount", inst.MNT_RAIZ] in desmontagens,
         "desmontagens=%s" % (desmontagens,))

falhas = [n for n, ok, _ in RESULTADOS if not ok]
print("TOTAL: %d testes, %d falhas" % (len(RESULTADOS), len(falhas)))
sys.exit(1 if falhas else 0)
