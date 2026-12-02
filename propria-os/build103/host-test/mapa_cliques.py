#!/usr/bin/env python3
# Mapa de acertos do menu Iniciar (sessao real, modo de teste) sob Xvfb.
# Uso: python3 mapa_cliques.py <largura> <altura>
import os, subprocess, sys, time

BASE = os.path.dirname(os.path.abspath(__file__))
B94 = os.path.expanduser("~/workspace/propria-os/build94")
LARG, ALT = int(sys.argv[1]), int(sys.argv[2])
ENV = dict(os.environ, DISPLAY=":99",
           PATH=BASE + "/bin:" + os.environ["PATH"],
           PROPRIA_DESKTOP_TESTE="1")
MARC = os.path.join(BASE, "marcador-desktop.txt")

def clicar(x, y):
    subprocess.run(["python3", os.path.join(B94, "clicar.py"), str(x), str(y)],
                   env=ENV, capture_output=True, text=True)
    time.sleep(0.5)

def janela(trecho):
    r = subprocess.run(["python3", os.path.join(B94, "localizar.py"), trecho],
                       env=ENV, capture_output=True, text=True)
    return r.stdout.strip()

def menu_aberto():
    return janela("Menu Iniciar") != ""

def ler_marcador():
    try:
        with open(MARC) as f: return f.read().strip()
    except FileNotFoundError:
        return ""

def limpar():
    try: os.remove(MARC)
    except FileNotFoundError: pass

# sobe a sessao
proc = subprocess.Popen(["./propria-c", "apps/desktop_sessao.propria"],
                        cwd=BASE, env=ENV,
                        stdout=open(os.path.join(BASE, "sessao.log"), "w"),
                        stderr=subprocess.STDOUT)
try:
    for _ in range(30):
        if janela("Barra Propria"): break
        time.sleep(0.5)
    print("barra:", janela("Barra Propria"))
    y_barra = ALT - 40
    # abre o menu (Iniciar: botao em (8,5) da barra, centro ~ (50, y+20))
    clicar(50, y_barra + 20)
    time.sleep(0.8)
    print("menu:", janela("Menu Iniciar"))
    if not menu_aberto():
        print("FALHOU: menu nao abriu"); sys.exit(1)
    y_menu = ALT - 40 - 320
    # grade sobre o item Terminal: icone rel (10,38) 32x32; rotulo rel (50,46)
    pontos = [
        ("icone centro",        10 + 16, 38 + 16),
        ("icone canto sup-esq", 10 + 1,  38 + 1),
        ("icone canto inf-dir", 10 + 31, 38 + 31),
        ("icone borda esq",     10 + 0,  38 + 16),
        ("icone borda topo",    10 + 16, 38 + 0),
        ("icone borda baixo",   10 + 16, 38 + 31),
        ("rotulo inicio",       50 + 4,  38 + 16),
        ("rotulo meio",         50 + 32, 38 + 16),
        ("rotulo fim",          50 + 60, 38 + 16),
        ("linha alem do rotulo", 180,    38 + 16),
        ("linha col2 firefox centro", 240 + 16, 38 + 16),
        ("vao entre linhas",    10 + 16, 38 + 36),
    ]
    for nome, rx, ry in pontos:
        if not menu_aberto():
            clicar(50, y_barra + 20); time.sleep(0.8)
        limpar()
        clicar(rx, y_menu + ry)
        time.sleep(0.4)
        m = ler_marcador()
        print(f"{'ACERTO' if m else 'ERRO  '} {nome:26s} rel=({rx},{ry}) -> {m!r}")
    # regressao rapida: relogio gravou marcador?
    rel = os.path.join(BASE, "marcador-relogio.txt")
    print("relogio:", open(rel).read().strip() if os.path.exists(rel) else "SEM MARCADOR")
finally:
    proc.terminate()
    try: proc.wait(timeout=5)
    except subprocess.TimeoutExpired: proc.kill()
