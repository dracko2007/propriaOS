#!/usr/bin/env python3
# Rodada Terminal 9.1.3 - TESTE CABO + PRODUCAO:
# Parte A (imagem de teste, -nic user/slirp): boot com cabo,
# estado "cabo (10.0.2.15)" na tela, censo de portas, tentativa
# de conexao RDP a servidor inexistente (10.0.2.2) pela GUI -
# volta limpa ao login, terminal-pass.tmp NAO sobrevive, a
# senha da sessao NAO aparece nos dados, terminal.conf 600.
# Parte B (COPIA da imagem de PRODUCAO, -nic none): boot ate a
# tela de login renderizada (screenshot lido) e o fluxo real do
# console.sh no tty1 via sendkey (cria a senha do root) com a
# prova do root.hash em modo 600.
import os, shutil, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build110-terminal"
IMG_TESTE = os.path.join(BASE, "scratch", "teste-cabo.img")
IMG_PROD = os.path.join(BASE, "scratch", "copia-producao.img")
SER = os.path.join(BASE, "ser-cabo.sock")
MON = os.path.join(BASE, "mon-cabo.sock")
SENHA_SESSAO = "teste123"

resultados = []
def nota(nome, ok):
    resultados.append((nome, bool(ok)))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)

class Guest:
    def __init__(self, img, nic_args, com_serial=True):
        for pth in (SER, MON):
            if os.path.exists(pth): os.unlink(pth)
        args = ["/home/hatch/workspace/tools/qemu", "-m", "1024", "-smp", "1",
                "-hda", img, "-boot", "order=c", "-display", "none",
                "-accel", "tcg,tb-size=128",
                "-monitor", f"unix:{MON},server,nowait", "-no-reboot"] + nic_args
        if com_serial:
            args += ["-serial", f"unix:{SER},server,nowait"]
        self.qemu = subprocess.Popen(args, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
        self.sock = None
        if com_serial:
            import socket as sk
            for _ in range(100):
                try:
                    s = sk.socket(sk.AF_UNIX, sk.SOCK_STREAM)
                    s.connect(SER); s.settimeout(2); self.sock = s; break
                except OSError: time.sleep(0.2)
            if self.sock is None: raise RuntimeError("serial nao conectou")
        self.buf = []; self.lock = threading.Lock(); self.vivo = True
        if com_serial:
            threading.Thread(target=self._leitor, daemon=True).start()
    def _leitor(self):
        while self.vivo:
            try:
                b = self.sock.recv(4096)
                if not b: break
                with self.lock: self.buf.append(b.decode("utf-8", "replace"))
            except (TimeoutError, OSError):
                try:
                    import socket as sk; self.sock.settimeout(2)
                except Exception: pass
                continue
    def texto(self):
        with self.lock: return "".join(self.buf)
    def esperar(self, trecho, timeout, desde=0):
        ini = time.time()
        while time.time() - ini < timeout:
            if trecho in self.texto()[desde:]: return True
            if self.qemu.poll() is not None: return False
            time.sleep(0.5)
        return False
    def enviar(self, s): self.sock.sendall((s + "\n").encode())
    def monitor(self, cmd):
        import socket as sk
        try:
            m = sk.socket(sk.AF_UNIX, sk.SOCK_STREAM)
            m.connect(MON); m.settimeout(5); m.recv(4096)
            m.sendall((cmd + "\n").encode()); time.sleep(0.7); m.close()
        except OSError: pass
    def teclas(self, texto):
        mapa = {" ": "spc", "-": "minus", "/": "slash", ".": "dot",
                "%": "shift-5", "_": "shift-minus", ":": "shift-semicolon"}
        for ch in texto:
            k = mapa.get(ch, ch)
            self.monitor("sendkey " + k)
            time.sleep(0.12)
    def desligar(self, serial=True):
        if serial:
            try: self.enviar("poweroff")
            except OSError: pass
        else:
            self.monitor("system_powerdown")
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None: self.qemu.kill()

def cmd(g, c, marcador, timeout=120):
    antes = len(g.texto())
    g.enviar(c + "; echo; echo " + marcador)
    ok = g.esperar("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def shot(g, nome):
    ppm = os.path.join(BASE, nome + ".ppm")
    png = os.path.join(BASE, nome + ".png")
    g.monitor("screendump " + ppm)
    time.sleep(2)
    subprocess.run(["python3", "/home/hatch/workspace/propria-os/build89/ppm2png.py", ppm, png],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return os.path.exists(png)

CX, CY = 410, 185

def parte_a():
    g = Guest(IMG_TESTE, ["-nic", "user,model=e1000"])
    try:
        nota("A boot: console MODO TESTE", g.esperar("MODO TESTE", 900))
        ok, seg = cmd(g, "i=0; while [ $i -lt 40 ]; do "
                         "ip -4 addr show eth0 2>/dev/null | grep -q 'inet 10.0.2' && break; "
                         "sleep 3; i=$((i+1)); done; ip -4 addr show eth0 | grep inet; "
                         "cat /opt/propria/rede-estado.tmp", "FACABO", 240)
        print("CABO:", seg[-500:], flush=True)
        nota("A eth0 com IP do DHCP (slirp)", "inet 10.0.2." in seg)
        nota("A estado = cabo com ip", "cabo||ip:10.0.2." in seg.replace("\r", ""))
        ok, seg = cmd(g, "ss -tln 2>/dev/null || netstat -tln 2>/dev/null", "FAPORT", 60)
        nota("A zero portas TCP ouvindo", "LISTEN" not in seg)
        time.sleep(25)
        nota("A screenshot login (cabo)", shot(g, "t913-cabo-login"))
        # ---- tentativa RDP a servidor inexistente pela GUI ----
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 230, CY + 116), "FAF1")
        time.sleep(1)
        cmd(g, "DISPLAY=:0 xdotool type --delay 60 '10.0.2.2'", "FAF2")
        time.sleep(1)
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 230, CY + 194), "FAF3")
        time.sleep(1)
        cmd(g, "DISPLAY=:0 xdotool type --delay 60 'teste'", "FAF4")
        time.sleep(1)
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 230, CY + 266), "FAF5")
        time.sleep(1)
        cmd(g, "DISPLAY=:0 xdotool type --delay 60 '%s'" % SENHA_SESSAO, "FAF6")
        time.sleep(1)
        # lembrar LIGADO (Alternar): a etapa 2 salva o servidor
        # no terminal.conf - e o caminho salvar_servidor/0600
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 45, CY + 309), "FAF6B")
        time.sleep(1)
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 45, CY + 363), "FAF7")
        time.sleep(45)  # xfreerdp recusa/timeout e conectar.sh volta
        nota("A screenshot login pos-falha RDP", shot(g, "t913-cabo-login-posfalha"))
        ok, seg = cmd(g, "ls /opt/propria/terminal-pass.tmp 2>&1; echo ---; "
                         "cat /opt/propria/dados/.config/terminal.conf 2>/dev/null; "
                         "stat -c 'MODOCONF:%%a' /opt/propria/dados/.config/terminal.conf 2>/dev/null; "
                         "echo GINICIO; grep -r '%s' /opt/propria/dados/ 2>/dev/null; echo GFIM; "
                         "ps -o args | grep '[t]erminal_login' | head -1" % SENHA_SESSAO,
                      "FAFIM", 60)
        print("POSFALHA:", seg[-800:], flush=True)
        nota("A terminal-pass.tmp NAO sobreviveu", "No such file" in seg or "nao existe" in seg.lower())
        nota("A servidor lembrado no conf", "servidor=10.0.2.2" in seg)
        nota("A terminal.conf modo 600", "MODOCONF:600" in seg)
        entre = seg.split("GINICIO", 1)[-1].split("GFIM", 1)[0] if "GINICIO" in seg else "?"
        nota("A senha da sessao NAO esta nos dados", entre.strip() == "")
        nota("A terminal_login vivo apos falha RDP", "terminal_login.propria" in seg)
    finally:
        g.desligar()

def parte_b():
    shutil.copyfile("/home/hatch/workspace/propria-os-terminal-9.1.3-completa.img", IMG_PROD)
    g = Guest(IMG_PROD, ["-nic", "none"], com_serial=False)
    try:
        time.sleep(150)  # boot TCG ate o desktop
        nota("B screenshot login PRODUCAO", shot(g, "t913-producao-login"))
        # console de emergencia no tty1: criar a senha do root
        g.monitor("sendkey ctrl-alt-f1")
        time.sleep(6)
        nota("B screenshot console (criar senha)", shot(g, "t913-producao-console"))
        g.teclas(SENHA_SESSAO); g.monitor("sendkey ret"); time.sleep(2)
        g.teclas(SENHA_SESSAO); g.monitor("sendkey ret"); time.sleep(4)
        nota("B screenshot console (senha criada)", shot(g, "t913-producao-console2"))
        g.teclas("root"); g.monitor("sendkey ret"); time.sleep(2)
        g.teclas(SENHA_SESSAO); g.monitor("sendkey ret"); time.sleep(4)
        g.teclas("stat -c %a /opt/propria/dados/.config/root.hash")
        g.monitor("sendkey ret"); time.sleep(3)
        nota("B screenshot console (stat root.hash)", shot(g, "t913-producao-console3"))
    finally:
        g.desligar(serial=False)

def main():
    parte_a()
    parte_b()
    ok_n = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO CABO-T913: %d/%d ===" % (ok_n, len(resultados)), flush=True)
    with open(os.path.join(BASE, "logs", "aceite-cabo-t.log"), "w") as f:
        for n, o in resultados:
            f.write(("OK: " if o else "FALHOU: ") + n + "\n")
        f.write("=== RESULTADO CABO-T913: %d/%d ===\n" % (ok_n, len(resultados)))

if __name__ == "__main__":
    main()
