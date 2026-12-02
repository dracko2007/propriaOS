import os, subprocess, time
BASE = os.path.dirname(os.path.abspath(__file__))
B94 = os.path.expanduser("~/workspace/propria-os/build94")
ENV = dict(os.environ, DISPLAY=":99", PATH=BASE + "/bin:" + os.environ["PATH"], PROPRIA_DESKTOP_TESTE="1")
MARC = os.path.join(BASE, "marcador-desktop.txt")

def clicar(x, y, espera=0.7):
    subprocess.run(["python3", os.path.join(B94, "clicar.py"), str(x), str(y)], env=ENV, capture_output=True)
    time.sleep(espera)

def janela(t):
    r = subprocess.run(["python3", os.path.join(B94, "localizar.py"), t], env=ENV, capture_output=True, text=True)
    return r.stdout.strip()

def marcador():
    try:
        with open(MARC) as f: return f.read().strip()
    except OSError:
        return "<sem marcador>"

def foto(nome):
    subprocess.run(["import", "-window", "root", os.path.join(BASE, "fotos", nome)], env=ENV, capture_output=True)
    print("foto:", nome, flush=True)

resultados = []
def nota(nome, ok):
    resultados.append((nome, bool(ok)))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)

if os.path.exists(MARC): os.remove(MARC)
proc = subprocess.Popen(["./propria-c", "apps/desktop_sessao.propria"], cwd=BASE, env=ENV,
                        stdout=open(os.path.join(BASE, "sessao-energia.log"), "w"), stderr=subprocess.STDOUT)
try:
    for _ in range(30):
        if janela("Barra Propria"): break
        time.sleep(0.5)
    nota("sessao no ar (Barra Propria)", bool(janela("Barra Propria")))
    # menu com a secao de energia (menu 470x376 em (0,664))
    clicar(50, 1060, 1.0)
    nota("menu abriu", bool(janela("Menu Iniciar")))
    print("menu geom:", janela("Menu Iniciar"), flush=True)
    foto("menu-energia.png")
    # Sair -> marcador energia:sair, sessao continua viva
    clicar(380, 1023, 1.0)
    nota("Sair: marcador energia:sair", marcador() == "energia:sair")
    nota("Sair (teste): sessao continua viva", proc.poll() is None)
    # Desligar -> confirmacao -> Cancelar (nada acontece)
    clicar(50, 1060, 1.0)
    clicar(58, 1023, 1.0)
    nota("Desligar: janela de confirmacao abriu", bool(janela("Confirmar")))
    foto("confirmacao.png")
    clicar(1035, 576, 1.0)  # Cancelar
    nota("Cancelar: confirmacao fechou", not janela("Confirmar"))
    nota("Cancelar: marcador nao mudou", marcador() == "energia:sair")
    # Desligar -> confirmacao -> Confirmar (marcador, sem desligar de verdade)
    clicar(50, 1060, 1.0)
    clicar(58, 1023, 1.0)
    nota("Desligar (2a): confirmacao abriu", bool(janela("Confirmar")))
    clicar(840, 576, 1.0)  # Confirmar
    nota("Confirmar Desligar: marcador energia:desligar", marcador() == "energia:desligar")
    nota("Desligar (teste): sessao continua viva", proc.poll() is None)
    # Reiniciar -> confirmacao -> Confirmar
    clicar(50, 1060, 1.0)
    clicar(165, 1023, 1.0)
    nota("Reiniciar: confirmacao abriu", bool(janela("Confirmar")))
    clicar(840, 576, 1.0)
    nota("Confirmar Reiniciar: marcador energia:reiniciar", marcador() == "energia:reiniciar")
    # Suspender -> marcador direto (sem confirmacao, sem suspender o host)
    clicar(50, 1060, 1.0)
    clicar(281, 1023, 1.0)
    nota("Suspender: marcador energia:suspender", marcador() == "energia:suspender")
    nota("Suspender (teste): sessao continua viva", proc.poll() is None)
finally:
    proc.terminate()
ok = sum(1 for _, r in resultados if r)
print("RESULTADO-ENERGIA-HOST: %d/%d" % (ok, len(resultados)), flush=True)
