#!/usr/bin/env python3
# captura.py - Propria OS (build120): o braco X11 da ferramenta
# de captura de tela (apps/captura.propria).
#
# O motor grafico da linguagem so entrega CLIQUE (ButtonPress) -
# nao ha evento de movimento nem de soltar o botao, entao o
# ARRASTO da selecao de area (com o retangulo pontilhado e as
# alcas nos cantos, estilo Debian/GNOME) nao pode ser desenhado
# pelo app em Propria. Quem faz isso e este ajudante, em
# python3 + ctypes sobre a libX11 - o mesmo padrao provado do
# barra_strut.py (build117):
#
#   captura.py foto <saida.png>
#       Foto da tela inteira (espera 0,35s antes, para a janela
#       do app sair do quadro).
#   captura.py foto <saida.png> <x> <y> <larg> <alt>
#       Foto de um retangulo da tela.
#   captura.py selecionar <saida.png> <geom.txt>
#       Congela a tela num pixmap e sobe uma JANELA ESCUDO de
#       tela cheia (override-redirect, fundo = a tela congelada,
#       cursor de mira): ela recebe todos os eventos do arrasto
#       (nenhum app embaixo e clicado) e nela se desenha, em XOR,
#       o retangulo pontilhado com alcas nos 4 cantos. Ao soltar
#       o botao, o escudo cai, as janelas reais se redesenham e
#       a foto do recorte sai da raiz, ao vivo. Botao direito ou
#       Esc cancela (geom.txt recebe "cancelado"). Saida no
#       stdout: "OK x y larg alt" ou "CANCELADO".
#       (XGrabPointer foi descartado: com entrada sintetica -
#       XTest/Xvfb e o tablet do QEMU - os eventos do arrasto se
#       perdiam atras do grab; o escudo recebe tudo, provado em
#       Xvfb na build120.)
#
# O PNG e escrito em python puro (zlib): o sistema nao tem PIL
# nem conversores instalados por padrao, e o motor so le PNG.
# Nenhum pixel sai da maquina: tudo e local.
import ctypes
import struct
import sys
import time
import zlib
import binascii

X = ctypes.CDLL("libX11.so.6")

ZPixmap = 2
AllPlanes = 0xFFFFFFFF  # mascara de planos do XGetImage
ButtonPress = 4
ButtonRelease = 5
MotionNotify = 6
KeyPress = 2
ButtonPressMask = 1 << 2
ButtonReleaseMask = 1 << 3
PointerMotionMask = 1 << 6
GrabModeAsync = 0
GXxor = 6
LineOnOffDash = 1
CapButt = 0
JoinMiter = 0


class XImage(ctypes.Structure):
    _fields_ = [
        ("width", ctypes.c_int), ("height", ctypes.c_int),
        ("xoffset", ctypes.c_int), ("format", ctypes.c_int),
        ("data", ctypes.c_void_p),
        ("byte_order", ctypes.c_int), ("bitmap_unit", ctypes.c_int),
        ("bitmap_bit_order", ctypes.c_int), ("bitmap_pad", ctypes.c_int),
        ("depth", ctypes.c_int), ("bytes_per_line", ctypes.c_int),
        ("bits_per_pixel", ctypes.c_int),
        ("red_mask", ctypes.c_ulong), ("green_mask", ctypes.c_ulong),
        ("blue_mask", ctypes.c_ulong),
    ]


X.XOpenDisplay.restype = ctypes.c_void_p
X.XGetImage.restype = ctypes.POINTER(XImage)
X.XCreateGC.restype = ctypes.c_ulong
X.XWhitePixel.restype = ctypes.c_ulong
X.XKeysymToKeycode.restype = ctypes.c_uint


def abrir():
    dpy = X.XOpenDisplay(None)
    if not dpy:
        print("ERRO: sem display X (DISPLAY=%s)" % ("" or "?"))
        sys.exit(2)
    scr = X.XDefaultScreen(ctypes.c_void_p(dpy))
    root = X.XRootWindow(ctypes.c_void_p(dpy), scr)
    return dpy, scr, root


def escrever_png(caminho, larg, alt, linhas_rgb):
    def chunk(tipo, dados):
        c = struct.pack(">I", len(dados)) + tipo + dados
        c += struct.pack(">I", binascii.crc32(tipo + dados) & 0xFFFFFFFF)
        return c
    bruto = b"".join(b"\x00" + l for l in linhas_rgb)
    ihdr = struct.pack(">IIBBBBB", larg, alt, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", zlib.compress(bruto, 6))
           + chunk(b"IEND", b""))
    with open(caminho, "wb") as f:
        f.write(png)


def foto(dpy, root, saida, x=0, y=0, larg=None, alt=None):
    if larg is None:
        larg = X.XDisplayWidth(ctypes.c_void_p(dpy), 0)
        alt = X.XDisplayHeight(ctypes.c_void_p(dpy), 0)
    imgp = X.XGetImage(ctypes.c_void_p(dpy), ctypes.c_ulong(root),
                       x, y, larg, alt, ctypes.c_ulong(AllPlanes), ZPixmap)
    if not imgp:
        print("ERRO: XGetImage falhou")
        return False
    img = imgp.contents
    bpl = img.bytes_per_line
    dados = ctypes.string_at(img.data, bpl * img.height)
    linhas = []
    if (img.bits_per_pixel == 32 and img.red_mask == 0xFF0000
            and img.green_mask == 0x00FF00 and img.blue_mask == 0x0000FF
            and img.byte_order == 0):
        # Caminho rapido: memoria BGRA (LSBFirst) -> RGB por fatias.
        for j in range(img.height):
            linha = dados[j * bpl:(j + 1) * bpl]
            rgb = bytearray(larg * 3)
            rgb[0::3] = linha[2:larg * 4:4]
            rgb[1::3] = linha[1:larg * 4:4]
            rgb[2::3] = linha[0:larg * 4:4]
            linhas.append(bytes(rgb))
    else:
        def canal(px, mask):
            if mask == 0:
                return 0
            sh = 0
            m = mask
            while (m & 1) == 0:
                sh += 1
                m >>= 1
            vmax = m
            v = (px & mask) >> sh
            return v * 255 // vmax if vmax else 0
        for j in range(img.height):
            base = j * bpl
            rgb = bytearray(larg * 3)
            for i in range(larg):
                px = int.from_bytes(dados[base + i * 4: base + i * 4 + 4],
                                    "little")
                rgb[i * 3] = canal(px, img.red_mask)
                rgb[i * 3 + 1] = canal(px, img.green_mask)
                rgb[i * 3 + 2] = canal(px, img.blue_mask)
            linhas.append(bytes(rgb))
    escrever_png(saida, larg, alt, linhas)
    return True


def desenhar_ret(gc, dpy, alvo, x1, y1, x2, y2):
    xa, xb = min(x1, x2), max(x1, x2)
    ya, yb = min(y1, y2), max(y1, y2)
    X.XDrawLine(ctypes.c_void_p(dpy), ctypes.c_ulong(alvo), ctypes.c_ulong(gc), xa, ya, xb, ya)
    X.XDrawLine(ctypes.c_void_p(dpy), ctypes.c_ulong(alvo), ctypes.c_ulong(gc), xb, ya, xb, yb)
    X.XDrawLine(ctypes.c_void_p(dpy), ctypes.c_ulong(alvo), ctypes.c_ulong(gc), xb, yb, xa, yb)
    X.XDrawLine(ctypes.c_void_p(dpy), ctypes.c_ulong(alvo), ctypes.c_ulong(gc), xa, yb, xa, ya)
    for cx, cy in ((xa, ya), (xb, ya), (xa, yb), (xb, yb)):
        X.XFillRectangle(ctypes.c_void_p(dpy), ctypes.c_ulong(alvo),
                         ctypes.c_ulong(gc), cx - 4, cy - 4, 9, 9)
    X.XFlush(ctypes.c_void_p(dpy))


def ev_int(buf, off):
    return int.from_bytes(buf[off:off + 4], "little", signed=True)


class AtributosJanela(ctypes.Structure):
    _fields_ = [("background_pixmap", ctypes.c_ulong),
                ("background_pixel", ctypes.c_ulong),
                ("border_pixmap", ctypes.c_ulong),
                ("border_pixel", ctypes.c_ulong),
                ("bit_gravity", ctypes.c_int),
                ("win_gravity", ctypes.c_int),
                ("backing_store", ctypes.c_int),
                ("backing_planes", ctypes.c_ulong),
                ("backing_pixel", ctypes.c_ulong),
                ("save_under", ctypes.c_int),
                ("event_mask", ctypes.c_long),
                ("do_not_propagate_mask", ctypes.c_long),
                ("override_redirect", ctypes.c_int),
                ("colormap", ctypes.c_ulong),
                ("cursor", ctypes.c_ulong)]


X.XCreateWindow.restype = ctypes.c_ulong
X.XCreatePixmap.restype = ctypes.c_ulong
X.XCreateFontCursor.restype = ctypes.c_ulong

CWBackPixmap = 1 << 0
CWEventMask = 1 << 11
CWOverrideRedirect = 1 << 9
CWCursor = 1 << 14
KeyPressMask = 1 << 0


def selecionar(dpy, scr, root, saida, geom_arq):
    dpy_p = ctypes.c_void_p(dpy)
    larg_t = X.XDisplayWidth(dpy_p, scr)
    alt_t = X.XDisplayHeight(dpy_p, scr)
    # 1) Congela a tela num pixmap (a "foto" que o escudo mostra
    #    durante a escolha - o mesmo truque do flameshot).
    imgp = X.XGetImage(dpy_p, ctypes.c_ulong(root), 0, 0, larg_t, alt_t,
                       ctypes.c_ulong(AllPlanes), ZPixmap)
    if not imgp:
        print("ERRO: XGetImage da tela falhou")
        return False
    prof = imgp.contents.depth
    pix = X.XCreatePixmap(dpy_p, ctypes.c_ulong(root), larg_t, alt_t, prof)
    gc_pix = X.XCreateGC(dpy_p, ctypes.c_ulong(pix), 0, None)
    X.XPutImage(dpy_p, ctypes.c_ulong(pix), ctypes.c_ulong(gc_pix),
                imgp, 0, 0, 0, 0, larg_t, alt_t)
    X.XFreeGC(dpy_p, ctypes.c_ulong(gc_pix))
    # 2) Janela escudo: tela cheia, override-redirect (o WM nao
    #    decora nem move), fundo = a tela congelada, cursor de
    #    mira. Ela recebe TODOS os cliques do arrasto - nenhum
    #    aplicativo embaixo e acionado durante a selecao.
    at = AtributosJanela()
    at.background_pixmap = pix
    at.event_mask = (ButtonPressMask | ButtonReleaseMask
                     | PointerMotionMask | KeyPressMask)
    at.override_redirect = 1
    at.cursor = X.XCreateFontCursor(dpy_p, 34)  # XC_crosshair
    escudo = X.XCreateWindow(
        dpy_p, ctypes.c_ulong(root), 0, 0, larg_t, alt_t, 0, 0, 1,
        ctypes.c_ulong(0),
        ctypes.c_ulong(CWBackPixmap | CWEventMask
                       | CWOverrideRedirect | CWCursor),
        ctypes.byref(at))
    X.XMapWindow(dpy_p, ctypes.c_ulong(escudo))
    X.XSetInputFocus(dpy_p, ctypes.c_ulong(escudo), 1, 0)  # RevertToParent
    # 3) GC do retangulo: XOR + pontilhado + alcas nos cantos.
    gc = X.XCreateGC(dpy_p, ctypes.c_ulong(escudo), 0, None)
    X.XSetFunction(dpy_p, ctypes.c_ulong(gc), GXxor)
    X.XSetForeground(dpy_p, ctypes.c_ulong(gc),
                     X.XWhitePixel(dpy_p, scr))
    X.XSetLineAttributes(dpy_p, ctypes.c_ulong(gc), 1,
                         LineOnOffDash, CapButt, JoinMiter)
    padrao = (ctypes.c_char * 2)(5, 5)
    X.XSetDashes(dpy_p, ctypes.c_ulong(gc), 0, padrao, 2)
    esc = X.XKeysymToKeycode(dpy_p, ctypes.c_ulong(0xFF1B))
    X.XFlush(dpy_p)
    buf = ctypes.create_string_buffer(256)
    inicio = None
    desenhado = None
    resultado = None
    while True:
        X.XNextEvent(dpy_p, buf)
        tipo = ev_int(buf.raw, 0)
        xr = ev_int(buf.raw, 72)
        yr = ev_int(buf.raw, 76)
        if tipo == ButtonPress:
            botao = ev_int(buf.raw, 84) & 0xFFFFFFFF
            if botao == 3:
                resultado = None
                break
            if botao == 1 and inicio is None:
                inicio = (xr, yr)
        elif tipo == MotionNotify and inicio is not None:
            if desenhado is not None:
                desenhar_ret(gc, dpy, escudo, *desenhado[0], *desenhado[1])
            desenhar_ret(gc, dpy, escudo, inicio[0], inicio[1], xr, yr)
            desenhado = (inicio, (xr, yr))
        elif tipo == ButtonRelease:
            botao = ev_int(buf.raw, 84) & 0xFFFFFFFF
            if botao == 1 and inicio is not None:
                resultado = (inicio, (xr, yr))
                break
        elif tipo == KeyPress:
            codigo = ev_int(buf.raw, 84) & 0xFFFFFFFF
            if codigo == esc:
                resultado = None
                break
    # 4) Derruba o escudo; as janelas reais se redesenham e a
    #    foto sai da raiz, ao vivo.
    X.XDestroyWindow(dpy_p, ctypes.c_ulong(escudo))
    X.XFreePixmap(dpy_p, ctypes.c_ulong(pix))
    X.XFreeGC(dpy_p, ctypes.c_ulong(gc))
    X.XSync(dpy_p, False)
    if resultado is None:
        with open(geom_arq, "w") as f:
            f.write("cancelado\n")
        print("CANCELADO")
        return True
    (x1, y1), (x2, y2) = resultado
    xa, xb = min(x1, x2), max(x1, x2)
    ya, yb = min(y1, y2), max(y1, y2)
    larg = xb - xa + 1
    alt = yb - ya + 1
    if larg < 8 or alt < 8:
        with open(geom_arq, "w") as f:
            f.write("cancelado\n")
        print("CANCELADO")
        return True
    time.sleep(0.12)
    if not foto(dpy, root, saida, xa, ya, larg, alt):
        return False
    with open(geom_arq, "w") as f:
        f.write("%d %d %d %d\n" % (xa, ya, larg, alt))
    print("OK %d %d %d %d" % (xa, ya, larg, alt))
    return True


def main():
    if len(sys.argv) < 3:
        print("uso: captura.py foto <saida.png> [x y larg alt] | "
              "selecionar <saida.png> <geom.txt>")
        return 2
    modo = sys.argv[1]
    dpy, scr, root = abrir()
    if modo == "foto":
        time.sleep(0.35)
        if len(sys.argv) >= 7:
            x, y, l, a = (int(v) for v in sys.argv[3:7])
            ok = foto(dpy, root, sys.argv[2], x, y, l, a)
        else:
            ok = foto(dpy, root, sys.argv[2])
        if ok:
            print("OK")
            return 0
        return 1
    if modo == "selecionar" and len(sys.argv) >= 4:
        return 0 if selecionar(dpy, scr, root, sys.argv[2], sys.argv[3]) else 1
    print("uso: captura.py foto|selecionar ...")
    return 2


if __name__ == "__main__":
    sys.exit(main())
