// clique sintetico: XSendEvent de ButtonPress/Release na janela-folha
// sob o ponto (x, y) da raiz. Uso: clique <x> <y> [botao]
#include <X11/Xlib.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

static Window folha(Display *d, Window w, int x, int y, int *ox, int *oy) {
    Window raiz, pai, *filhos = NULL;
    unsigned int n = 0, i;
    if (!XQueryTree(d, w, &raiz, &pai, &filhos, &n)) return w;
    Window achada = w;
    for (i = 0; i < n; i++) {
        XWindowAttributes a;
        XGetWindowAttributes(d, filhos[i], &a);
        if (a.map_state != IsViewable) continue;
        if (x >= a.x && x < a.x + a.width && y >= a.y && y < a.y + a.height) {
            int nx = x - a.x, ny = y - a.y;
            achada = folha(d, filhos[i], nx, ny, ox, oy);
            if (achada != filhos[i] && achada != w) { XFree(filhos); return achada; }
            *ox = nx; *oy = ny;
            XFree(filhos);
            return filhos[i] == achada ? achada : achada;
        }
    }
    if (filhos) XFree(filhos);
    *ox = x; *oy = y;
    return w;
}

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "uso: clique x y [botao]\n"); return 2; }
    int x = atoi(argv[1]), y = atoi(argv[2]);
    int botao = argc > 3 ? atoi(argv[3]) : 1;
    Display *d = XOpenDisplay(NULL);
    if (!d) { fprintf(stderr, "sem display\n"); return 1; }
    Window raiz = DefaultRootWindow(d);
    int lx = x, ly = y;
    Window alvo = folha(d, raiz, x, y, &lx, &ly);
    XEvent ev;
    ev.xbutton.type = ButtonPress;
    ev.xbutton.window = alvo;
    ev.xbutton.root = raiz;
    ev.xbutton.subwindow = None;
    ev.xbutton.x = lx; ev.xbutton.y = ly;
    ev.xbutton.x_root = x; ev.xbutton.y_root = y;
    ev.xbutton.state = 0;
    ev.xbutton.button = botao;
    ev.xbutton.same_screen = True;
    XSendEvent(d, alvo, True, ButtonPressMask, &ev);
    XFlush(d);
    usleep(120000);
    ev.xbutton.type = ButtonRelease;
    XSendEvent(d, alvo, True, ButtonReleaseMask, &ev);
    XFlush(d);
    XCloseDisplay(d);
    return 0;
}
