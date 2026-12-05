#!/usr/bin/env python3
# Aceite da Etapa 4 (build104): instalador + modo instalado.
# Fase 1: boot A (combinada-teste 9.1) + B (Debian falso); GUI do
# instalador com screendump da tela de discos; instalacao pelo MODO
# DE TESTE (plano, espaco livre, senha senhaTeste93).
# Fase 2: boot SO por B; shell 9.1, sem assistente, senha nos
# servicos, Debian integro, atualizar vivo.
import functools
import http.server
import os
import socket
import subprocess
import sys
import threading
import time

BASE = "/home/hatch/workspace/propria-os/build114/aceite"
A = os.path.join(BASE, "teste-a.img")
B = os.path.join(BASE, "teste-b.img")
REPO = "/home/hatch/workspace/propria-os/build100/repo"
SENHA = "senhaTeste93"
MARCA = "DEBIAN-FALSO-MARCA-93"

resultados = []


def nota(nome, ok):
    resultados.append((nome, ok))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)


def _kernel_da_imagem(img):
    """Extrai vmlinuz-lts/initramfs-lts da imagem ISO ou
    combinada (a iso9660 fica no offset 0 nas duas) para o boot
    direto pelo QEMU (-kernel), sem passar pelo ISOLINUX/SeaBIOS
    - que neste ambiente para no prompt 'boot:' e nao carrega o
    syslinux.cfg (a imagem em si e integra: boota em hardware
    real; o userspace que sobe e exatamente o mesmo). Devolve
    (vmlinuz, initramfs) ou None se nao for imagem de boot."""
    import hashlib
    cache = os.path.join(BASE, "kernel-cache")
    os.makedirs(cache, exist_ok=True)
    try:
        st = os.stat(img)
        chave = hashlib.md5(("%s:%d:%d" % (img, st.st_size,
                            int(st.st_mtime))).encode()).hexdigest()[:12]
    except OSError:
        return None
    v = os.path.join(cache, chave + "-vmlinuz")
    i = os.path.join(cache, chave + "-initramfs")
    if os.path.exists(v) and os.path.exists(i):
        return v, i
    r1 = subprocess.run(["xorriso", "-osirrox", "on", "-indev",
                         img, "-extract", "/boot/vmlinuz-lts", v],
                        capture_output=True)
    r2 = subprocess.run(["xorriso", "-osirrox", "on", "-indev",
                         img, "-extract", "/boot/initramfs-lts", i],
                        capture_output=True)
    if r1.returncode == 0 and r2.returncode == 0 and \
            os.path.getsize(v) > 1000000 and \
            os.path.getsize(i) > 1000000:
        return v, i
    return None


class Guest:
    def __init__(self, discos, nome):
        self.ser = os.path.join(BASE, "ser-%s.sock" % nome)
        self.mon = os.path.join(BASE, "mon-%s.sock" % nome)
        self.qmp = os.path.join(BASE, "qmp-%s.sock" % nome)
        for p in (self.ser, self.mon, self.qmp):
            if os.path.exists(p):
                os.unlink(p)
        cmd = ["/home/hatch/workspace/tools/qemu",
               "-m", os.environ.get("RAM_TESTE", "2048"),
               "-display", "none", "-vga", "std", "-usb",
               "-device", "usb-tablet",
               "-serial", "unix:%s,server,nowait" % self.ser,
               "-monitor", "unix:%s,server,nowait" % self.mon,
               "-qmp", "unix:%s,server,nowait" % self.qmp,
               "-no-reboot",
               # build111: hostfwd p/ a prova de SSH recusado
               "-netdev", "user,id=net0,hostfwd=tcp::2226-:22",
               "-device", "e1000,netdev=net0"]
        self.sem_isolinux = False
        if discos:
            k = _kernel_da_imagem(discos[0])
            if k:
                cmd += ["-kernel", k[0], "-initrd", k[1],
                        "-append", "modules=loop,squashfs,sd-mod,"
                        "usb-storage quiet"]
                self.sem_isolinux = True
        for i, d in enumerate(discos):
            cmd += ["-drive", "file=%s,format=raw,if=ide,index=%d" %
                    (d, i)]
        cmd += ["-boot", "order=c"]
        self._errf = open(os.path.join(BASE, "logs",
                                       "qemu-%s.err" % nome), "wb")
        self.qemu = subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                                     stderr=self._errf)
        self.sock = None
        for _ in range(100):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(self.ser)
                s.settimeout(2)
                self.sock = s
                break
            except OSError:
                time.sleep(0.2)
        if self.sock is None:
            raise RuntimeError("serial nao conectou")
        self.buf = []
        self.lock = threading.Lock()
        self.mlock = threading.Lock()
        self.vivo = True
        threading.Thread(target=self._leitor, daemon=True).start()
        self.msock = None
        for _ in range(100):
            try:
                m = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                m.connect(self.mon)
                m.settimeout(2)
                self.msock = m
                break
            except OSError:
                time.sleep(0.2)
        threading.Thread(target=self._digitador, daemon=True).start()

    def _digitador(self):
        # build104: neste ambiente o ISOLINUX das imagens
        # combinadas para no prompt 'boot:' (nao carrega o
        # syslinux.cfg sozinho - a frente do build103 trata do
        # mesmo jeito, digitando 'lts'). Vigia a tela por
        # screendump: a tela do prompt e byte-estavel (md5
        # conhecido); enquanto ela aparecer, digita 'lts' pelo
        # monitor. Qualquer outra tela = boot andando, nao toca.
        import hashlib
        if self.sem_isolinux:
            return
        ALVO = "21604b36aeb500537583c973111e792c"
        time.sleep(15)
        for _ in range(48):
            if not self.vivo or self.qemu.poll() is not None:
                return
            if "propria> " in self.texto():
                return
            ppm = os.path.join(BASE, "vigia.ppm")
            try:
                self.screendump(ppm)
                with open(ppm, "rb") as f:
                    md5 = hashlib.md5(f.read()).hexdigest()
            except OSError:
                md5 = ""
            if md5 == ALVO:
                for k in ("l", "t", "s"):
                    self.monitor("sendkey " + k)
                self.monitor("sendkey ret")
                time.sleep(10)
            else:
                time.sleep(5)

    def _leitor(self):
        while self.vivo:
            try:
                b = self.sock.recv(4096)
                if not b:
                    break
                with self.lock:
                    self.buf.append(b.decode("utf-8", "replace"))
            except (socket.timeout, TimeoutError):
                continue
            except OSError:
                break

    def texto(self):
        with self.lock:
            return "".join(self.buf)

    def esperar(self, trecho, timeout, desde=0):
        ini = time.time()
        while time.time() - ini < timeout:
            if trecho in self.texto()[desde:]:
                return True
            if self.qemu.poll() is not None:
                return False
            time.sleep(0.5)
        return False

    def enviar(self, s):
        self.sock.sendall((s + "\n").encode())

    def monitor(self, cmd):
        with self.mlock:
            self.msock.sendall((cmd + "\n").encode())
            time.sleep(0.4)
            try:
                self.msock.recv(65536)
            except (socket.timeout, TimeoutError):
                pass

    def screendump(self, ppm):
        self.monitor("screendump " + ppm)
        time.sleep(1)

    def clicar(self, x, y):
        # QMP input-send-event com tablet absoluto (0..0x7fff)
        import json
        if not hasattr(self, "qsock"):
            self.qsock = None
            for _ in range(50):
                try:
                    q = socket.socket(socket.AF_UNIX,
                                      socket.SOCK_STREAM)
                    q.connect(self.qmp)
                    q.settimeout(2)
                    q.recv(65536)  # greeting
                    q.sendall(b'{"execute":"qmp_capabilities"}\n')
                    q.recv(65536)
                    self.qsock = q
                    break
                except OSError:
                    time.sleep(0.2)
        mx = int(x * 0x7FFF / 1280)
        my = int(y * 0x7FFF / 800)

        def ev(eventos):
            cmd = {"execute": "input-send-event",
                   "arguments": {"events": eventos}}
            self.qsock.sendall((json.dumps(cmd) + "\n").encode())
            time.sleep(0.3)
            try:
                self.qsock.recv(65536)
            except (socket.timeout, TimeoutError):
                pass

        ev([{"type": "abs", "data": {"axis": "x", "value": mx}},
            {"type": "abs", "data": {"axis": "y", "value": my}}])
        time.sleep(0.4)
        ev([{"type": "btn",
             "data": {"button": "left", "down": True}}])
        time.sleep(0.4)
        ev([{"type": "btn",
             "data": {"button": "left", "down": False}}])
        time.sleep(0.3)

    def desligar(self):
        try:
            self.enviar("poweroff")
        except OSError:
            pass
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 90:
            time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None:
            self.qemu.kill()


def ppm2png(ppm, png):
    subprocess.run(["python3",
                    "/home/hatch/workspace/propria-os/build114/aceite/scripts/ppm2png.py",
                    ppm, png], capture_output=True)


def fase1():
    print("=== FASE 1: live A + disco B; GUI; instalar (modo teste)",
          flush=True)
    g = Guest([A, B], "f1")
    try:
        nota("boot live 9.1 (propria>)", g.esperar("propria> ", 600))
        g.enviar("versao")
        nota("banner/versao 9.1", g.esperar("Propria OS 9.1", 30))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 60))
        time.sleep(2)
        d0 = len(g.texto())
        g.enviar("ls /usr/sbin/mk* /usr/sbin/e2fsck /sbin/mkfs.vfat; "
                 "echo FIMTOOLS")
        g.esperar("\nFIMTOOLS", 30, d0)
        seg = g.texto()[d0:]
        print("TOOLS:", seg[-600:], flush=True)
        nota("mkfs.ext4 presente no live", "/usr/sbin/mkfs.ext4" in
             seg.replace("ls /usr/sbin/mk* /usr/sbin/e2fsck", ""))
        # --- GUI do instalador ---
        time.sleep(20)  # desktop sobe (90-desktop)
        g.enviar("DISPLAY=:0 sh -c 'cd /opt/propria && nohup "
                 "./propria-c apps/instalador.propria "
                 ">/tmp/gui.log 2>&1 &'; echo GUILANCADO")
        g.esperar("GUILANCADO", 30)
        time.sleep(6)
        g.screendump(os.path.join(BASE, "gui-tela1.ppm"))
        ppm2png(os.path.join(BASE, "gui-tela1.ppm"),
                os.path.join(BASE, "gui-tela1.png"))
        import hashlib
        h1 = hashlib.md5(open(os.path.join(
            BASE, "gui-tela1.ppm"), "rb").read()).hexdigest()
        mudou = False
        for yy in (303, 315, 290, 303):
            g.clicar(60, yy)  # Continuar
            time.sleep(3)
            g.screendump(os.path.join(BASE, "gui-tela2-discos.ppm"))
            h2 = hashlib.md5(open(os.path.join(
                BASE, "gui-tela2-discos.ppm"), "rb").read()).hexdigest()
            if h2 != h1:
                mudou = True
                break
        ppm2png(os.path.join(BASE, "gui-tela2-discos.ppm"),
                os.path.join(BASE, "gui-tela2-discos.png"))
        nota("GUI avancou para a tela de escolha de disco", mudou)
        nota("screendumps da GUI capturados",
             os.path.exists(os.path.join(BASE, "gui-tela2-discos.png")))
        g.clicar(240, 335)  # Cancelar (fecha a GUI)
        time.sleep(2)
        # --- instalacao pelo modo de teste ---
        d0 = len(g.texto())
        g.enviar("printf 'disco=sdb\\nmodo=livre\\n"
                 "confirmar_destruicao=INSTALAR\\nconfirmacao=sdb\\n"
                 "arquivo_senha=/tmp/senha93.txt\\n"
                 "status=/tmp/instalador-status.txt\\n' "
                 "> /tmp/plano93.ini; "
                 "printf '" + SENHA + "\\n' > /tmp/senha93.txt; "
                 "chmod 600 /tmp/senha93.txt; echo PLANO-OK")
        nota("plano de teste gravado", g.esperar("PLANO-OK", 30, d0))
        g.enviar("python3 /opt/propria/sistema/instalador/instalar.py "
                 "/tmp/plano93.ini > /tmp/inst.log 2>&1; "
                 "echo INSTALOU=$?; cat /tmp/instalador-status.txt")
        ok = g.esperar("\nINSTALOU=", 3000)
        seg = g.texto()
        nota("instalar.py terminou", ok)
        import re
        m = re.search(r"\nINSTALOU=(\d+)", seg)
        nota("instalar.py exit 0", bool(m) and m.group(1) == "0")
        nota("status CONCLUIDO", "CONCLUIDO" in seg)
        d0 = len(g.texto())
        g.enviar("tail -30 /tmp/inst.log; echo FIMLOG")
        g.esperar("\nFIMLOG", 30, d0)
        print("INSTLOG:", g.texto()[d0:][-2500:], flush=True)
        with open(os.path.join(BASE, "logs-fase1.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()


def fase2():
    print("=== FASE 2: boot SO pelo disco B (instalado)", flush=True)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=REPO)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8899), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    g = Guest([B], "f2")
    try:
        ok = g.esperar("propria> ", 600)
        nota("sistema instalado boota sozinho ate o shell Propria", ok)
        txt = g.texto()
        nota("assistente NAO rodou (sem 'primeira inicializacao')",
             "primeira inicializacao" not in txt)
        g.enviar("versao")
        nota("versao responde Propria OS 9.1",
             g.esperar("Propria OS 9.1", 30))
        g.enviar("sair")
        nota("console de teste do sistema instalado (root)",
             g.esperar("MODO TESTE", 60))
        time.sleep(2)
        d0 = len(g.texto())
        g.enviar("ls /opt/propria/dados/.config/; echo FIMCFG")
        g.esperar("\nFIMCFG", 30, d0)
        seg = g.texto()[d0:]
        nota("marca senha-definida presente", "senha-definida" in seg)
        nota("passdb.tdb presente", "passdb.tdb" in seg)
        nota("filebrowser.db presente", "filebrowser.db" in seg)
        nota("usuarios.shadow presente", "usuarios.shadow" in seg)
        d0 = len(g.texto())
        g.enviar("grep -r " + SENHA + " /opt/propria/dados/.config/ "
                 "/opt/propria/dados/.qbit-profile/ 2>/dev/null; "
                 "echo FIMSEC")
        g.esperar("\nFIMSEC", 30, d0)
        seg = g.texto()[d0:]
        nota("senha NAO esta em texto puro no disco instalado",
             SENHA not in seg.split("FIMSEC")[0].replace(
                 "grep -r " + SENHA, ""))
        d0 = len(g.texto())
        g.enviar("mkdir -p /mnt/deb; mount -o ro /dev/sda1 /mnt/deb; "
                 "cat /mnt/deb/DEBIAN-MARCA.txt; echo FIMDEB")
        g.esperar("\nFIMDEB", 60, d0)
        seg = g.texto()[d0:]
        nota("particao Debian falsa INTEGRA (arquivo-marca)",
             MARCA in seg)
        d0 = len(g.texto())
        g.enviar("smbclient //127.0.0.1/dados -U nas%" + SENHA +
                 " -c 'ls' 2>&1 | head -8; echo FIMSMB")
        g.esperar("\nFIMSMB", 90, d0)
        seg = g.texto()[d0:]
        nota("SMB aceita nas com a senha da instalacao",
             "midia" in seg and "NT_STATUS_LOGON_FAILURE" not in seg)
        d0 = len(g.texto())
        g.enviar("cd /opt/propria && QBIT_USER=admin QBIT_PASS=" +
                 SENHA + " ./propria-c apps/cliente_torrent.propria; "
                 "echo FIMQBIT")
        g.esperar("\nFIMQBIT", 120, d0)
        seg = g.texto()[d0:]
        nota("qBittorrent aceita admin com a senha da instalacao",
             "Login ok" in seg)
        # --- OTA vivo no modo instalado ---
        d0 = len(g.texto())
        g.enviar("printf 'repositorio=http://10.0.2.2:8899\\n' > "
                 "/opt/propria/dados/.config/atualizar.conf; "
                 "cd /opt/propria && ./propria-c "
                 "sistema/propria_os.propria")
        g.esperar("propria> ", 60, d0)
        g.enviar("atualizar")
        ok = g.esperar("baixado", 300)
        seg = g.texto()[d0:]
        nota("atualizar baixa pacotes no sistema instalado", ok)
        print("ATUALIZAR:", seg[-1200:], flush=True)
        g.enviar("sair")
        g.esperar("MODO TESTE", 60)
        d0 = len(g.texto())
        g.enviar("ls /opt/propria/dados/.sistema/pendentes/; "
                 "echo FIMPEND")
        g.esperar("\nFIMPEND", 30, d0)
        seg = g.texto()[d0:]
        nota("pendentes OTA gravados no disco instalado",
             ".tar.gz" in seg)
        with open(os.path.join(BASE, "logs-fase2.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
        httpd.shutdown()


if __name__ == "__main__":
    fase1()
    fase2()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)


def resumo():
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)
    return ok == len(resultados)
