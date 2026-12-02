#!/usr/bin/env python3
# Mapa de acertos POS-correcao (desktop 9.3 + motor 9.5) sob Xvfb.
# Uso: python3 mapa_cliques2.py <largura> <altura>
import os, subprocess, sys, time

BASE = os.path.dirname(os.path.abspath(__file__))
B94 = os.path.expanduser("~/workspace/propria-os/build94")
LARG, ALT = int(sys.argv[1]), int(sys.argv[2])
ENV = dict(os.environ, DISPLAY=":99",
           PATH=BASE + "/bin:" + os.environ["PATH"],
           PROPRIA_DESKTOP_TESTE="1")
MARC = os.path.join(BASE, "marcador-desktop.txt")
FOTOS = os.path.join(BASE, "fotos")
os.makedirs(FOTOS, exist_ok=True)

def clicar(x, y):
    subprocess.run(["python3", os.path.join(B94, "clicar.py"), str(x), str(y)],
                   env=ENV, capture_output=True, text=True)
    time.sleep(0.5)

def janela(trecho):
    r = subprocess.run(["python3", os.path.join(B94, "localizar.py"), trecho],
                       env=ENV, capture_output=True, text=True)
    return r.stdout.strip()

def foto(nome):
    subprocess.run(["import", "-window", "root",
                    os.path.join(FOTOS, nome + ".png")],
                   env=ENV, capture_output=True)
    print("foto:", nome)

def ler_marcador():
    try:
        with open(MARC) as f: return f.read().strip()
    except FileNotFoundError:
        return ""

def limpar():
    try: os.remove(MARC)
    except FileNotFoundError: pass

proc = subprocess.Popen(["./propria-c", "apps/desktop_sessao.propria"],
                        cwd=BASE, env=ENV,
                        stdout=open(os.path.join(BASE, "sessao2.log"), "w"),
                        stderr=subprocess.STDOUT)
try:
    for _ in range(30):
        if janela("Barra Propria"): break
        time.sleep(0.5)
    print("barra:", janela("Barra Propria"))
    y_barra = ALT - 40
    clicar(50, y_barra + 20)
    time.sleep(0.8)
    print("menu:", janela("Menu Iniciar"))
    if not janela("Menu Iniciar"):
        print("FALHOU: menu nao abriu"); sys.exit(1)
    foto("menu-aberto")
    y_menu = ALT - 40 - 320
    pontos = [
        ("icone centro",        10 + 16, 38 + 16, "Terminal"),
        ("rotulo inicio",       50 + 4,  38 + 16, "Terminal"),
        ("rotulo meio",         50 + 32, 38 + 16, "Terminal"),
        ("rotulo fim",          50 + 60, 38 + 16, "Terminal"),
        ("linha alem do rotulo", 180,    38 + 16, "Terminal"),
        ("linha canto da coluna", 232,   38 + 16, "Terminal"),
        ("rotulo firefox",      240 + 60, 38 + 16, "Firefox"),
        ("rotulo saude (ult. linha)", 240 + 50, 278 + 16, "Saúde"),
        ("rotulo instalador",   60,      278 + 16, "Instalador"),
        ("vao entre linhas",    10 + 16, 38 + 36, None),
        ("cabecalho do menu",   60,      12, None),
    ]
    for nome, rx, ry, esperado in pontos:
        if not janela("Menu Iniciar"):
            clicar(50, y_barra + 20); time.sleep(0.8)
        limpar()
        clicar(rx, y_menu + ry)
        time.sleep(0.4)
        m = ler_marcador()
        if esperado is None:
            ok = (m == "")
            print(f"{'OK    ' if ok else 'FALHOU'} {nome:26s} rel=({rx},{ry}) -> {m!r} (esperado nada)")
        else:
            ok = (m == esperado)
            print(f"{'OK    ' if ok else 'FALHOU'} {nome:26s} rel=({rx},{ry}) -> {m!r} (esperado {esperado!r})")
    # botao Janelas na barra (104,5) ~ centro (146, y+20)
    clicar(146, y_barra + 20)
    time.sleep(0.8)
    print("janelas popup:", janela("Janelas"))
    foto("janelas-popup")
    # fecha o popup clicando de novo no botao
    clicar(146, y_barra + 20)
    time.sleep(0.6)
    print("janelas popup apos toggle:", janela("Janelas") or "(fechado)")
    rel = os.path.join(BASE, "marcador-relogio.txt")
    print("relogio:", open(rel).read().strip() if os.path.exists(rel) else "SEM MARCADOR")
    foto("barra-final")
finally:
    proc.terminate()
    try: proc.wait(timeout=5)
    except subprocess.TimeoutExpired: proc.kill()
