import os, subprocess, time
BASE = os.path.dirname(os.path.abspath(__file__))
B94 = os.path.expanduser("~/workspace/propria-os/build94")
ENV = dict(os.environ, DISPLAY=":99", PATH=BASE + "/bin:" + os.environ["PATH"], PROPRIA_DESKTOP_TESTE="1")
MARC = os.path.join(BASE, "marcador-desktop.txt")
def clicar(x, y):
    subprocess.run(["python3", os.path.join(B94, "clicar.py"), str(x), str(y)], env=ENV, capture_output=True)
    time.sleep(0.5)
def janela(t):
    r = subprocess.run(["python3", os.path.join(B94, "localizar.py"), t], env=ENV, capture_output=True, text=True)
    return r.stdout.strip()
proc = subprocess.Popen(["./propria-c", "apps/desktop_sessao.propria"], cwd=BASE, env=ENV, stdout=open("sessao3.log", "w"), stderr=subprocess.STDOUT)
try:
    for _ in range(30):
        if janela("Barra Propria"): break
        time.sleep(0.5)
    clicar(50, 1060); time.sleep(0.8)
    print("menu:", janela("Menu Iniciar"))
    for nome, ry, esp in [("y=72 (linha 1)", 72, "Terminal"), ("y=76 (linha 2)", 76, "Arquivos"), ("y=112 (linha 2)", 112, "Arquivos"), ("y=116 (linha 3)", 116, "VPN")]:
        if not janela("Menu Iniciar"):
            clicar(50, 1060); time.sleep(0.8)
        try: os.remove(MARC)
        except FileNotFoundError: pass
        clicar(100, 720 + ry); time.sleep(0.4)
        m = open(MARC).read().strip() if os.path.exists(MARC) else ""
        print(("OK     " if m == esp else "FALHOU ") + f"{nome} -> {m!r} (esperado {esp!r})")
finally:
    proc.terminate()
