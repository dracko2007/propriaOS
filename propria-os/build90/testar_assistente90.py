import shutil, socket, subprocess, threading, time, os

BASE = "/home/hatch/workspace/propria-os/build90"
ORIG = "/home/hatch/workspace/propria-os/propria-os-9.0-completa.img"
IMG = os.path.join(BASE, "teste-assistente.img")
SER = os.path.join(BASE, "ser-assistente.sock")
MON = os.path.join(BASE, "mon-assistente.sock")
SENHA = "teste123"
ERRADA = "propria123"

resultados = []
def nota(nome, ok):
    resultados.append((nome, ok))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)

def curl_qbit(senha):
    # O hostfwd muda a porta (18080->8080); o qBittorrent valida o
    # cabecalho Host contra a porta real do WebUI (protecao contra
    # DNS rebinding), entao o Host precisa ser 127.0.0.1:8080.
    r = subprocess.run(["curl", "-s", "-m", "10",
                        "-H", "Host: 127.0.0.1:8080", "--data",
                        f"username=admin&password={senha}",
                        "http://127.0.0.1:18080/api/v2/auth/login"],
                       capture_output=True, text=True)
    return r.stdout.strip()

def curl_painel(senha):
    r = subprocess.run(["curl", "-s", "-m", "10", "-o", "/dev/null", "-w", "%{http_code}",
                        "-X", "POST", "-H", "Content-Type: application/json",
                        "--data", '{"username":"admin","password":"%s"}' % senha,
                        "http://127.0.0.1:18082/api/login"],
                       capture_output=True, text=True)
    return r.stdout.strip()

def smb(senha):
    r = subprocess.run(["smbclient", "//127.0.0.1/dados", "-p", "1445",
                        "-U", f"nas%{senha}", "-c", "get midia/leia-me.txt -"],
                       capture_output=True, text=True, timeout=30)
    return r.stdout + r.stderr

class Guest:
    def __init__(self):
        for pth in (SER, MON):
            if os.path.exists(pth):
                os.unlink(pth)
        self.qemu = subprocess.Popen([
            "/home/hatch/workspace/tools/qemu", "-m", "2048",
            "-hda", IMG, "-boot", "order=c",
            "-display", "none",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-netdev", "user,id=n0,hostfwd=tcp::18080-:8080,"
                       "hostfwd=tcp::18082-:8082,hostfwd=tcp::1445-:445",
            "-device", "e1000,netdev=n0",
            "-no-reboot",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sock = None
        for _ in range(100):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(SER)
                s.settimeout(2)
                self.sock = s
                break
            except OSError:
                time.sleep(0.2)
        if self.sock is None:
            raise RuntimeError("serial socket nao conectou")
        self.buf = []
        self.lock = threading.Lock()
        self.vivo = True
        threading.Thread(target=self._leitor, daemon=True).start()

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

    def esperar(self, trecho, timeout):
        ini = time.time()
        while time.time() - ini < timeout:
            if trecho in self.texto():
                return True
            if self.qemu.poll() is not None:
                return False
            time.sleep(0.5)
        return False

    def enviar(self, s):
        self.sock.sendall((s + "\n").encode())

    def matar(self):
        self.vivo = False
        self.qemu.terminate()
        try:
            self.qemu.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.qemu.kill()

def checar_servicos(tag, esperar_subida=True):
    ok = False
    for _ in range(12 if esperar_subida else 1):
        if curl_qbit(SENHA) == "Ok.":
            ok = True
            break
        time.sleep(5)
    nota(f"{tag}: qBittorrent aceita admin/{SENHA}", ok)
    nota(f"{tag}: qBittorrent rejeita {ERRADA}", curl_qbit(ERRADA) == "Fails.")
    nota(f"{tag}: painel aceita admin/{SENHA}", curl_painel(SENHA) == "200")
    nota(f"{tag}: painel rejeita {ERRADA}", curl_painel(ERRADA) == "403")
    try:
        nota(f"{tag}: SMB aceita nas/{SENHA} e le arquivo",
             "Pasta de midia" in smb(SENHA))
        nota(f"{tag}: SMB rejeita {ERRADA}",
             "LOGON_FAILURE" in smb(ERRADA) or "ACCESS_DENIED" in smb(ERRADA))
    except Exception as e:
        nota(f"{tag}: SMB (excecao {e})", False)

if not os.path.exists(IMG):
    print("copiando a imagem de producao...", flush=True)
    shutil.copyfile(ORIG, IMG)

print("=== BOOT 1 (disco fresco, assistente) ===", flush=True)
g = Guest()
try:
    nota("boot 1: assistente de primeira inicializacao apareceu",
         g.esperar("Nova senha:", 600))
    g.enviar(SENHA)
    nota("boot 1: assistente pediu confirmacao",
         g.esperar("Repita a senha:", 30))
    g.enviar(SENHA)
    nota("boot 1: aplicar-senha concluiu",
         g.esperar("aplicar-senha: concluido", 180))
    nota("boot 1: shell Propria abriu apos o assistente",
         g.esperar("propria> ", 120))
    checar_servicos("boot 1")
finally:
    g.matar()
print("=== QEMU morto sem desligamento limpo (simula queda de energia) ===", flush=True)
time.sleep(3)

print("=== BOOT 2 (sem assistente, senha persistida) ===", flush=True)
g = Guest()
try:
    nota("boot 2: shell Propria abriu", g.esperar("propria> ", 600))
    t = g.texto()
    nota("boot 2: assistente NAO apareceu de novo",
         "primeira inicializacao" not in t and "Nova senha:" not in t)
    checar_servicos("boot 2", esperar_subida=False)
finally:
    g.matar()

ok = sum(1 for _, r in resultados if r)
print(f"RESULTADO ASSISTENTE: {ok}/{len(resultados)}")
