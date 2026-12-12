// Propria v9.18 - motor nativo em C (interpretador de arvore).
// Implementa a mesma linguagem do motor Python (ESPECIFICACAO.md),
// sem depender do Python. Memoria: contagem de referencias (v7.1);
// limites conhecidos no ROADMAP. Primitivas graficas via Xlib, so
// neste motor por enquanto - ver GUI.md. v9.0: janela/rotulo/botao/
// mostrar/fechar. v9.1 (passo 2): campo de texto, lista, mudar_texto,
// valor, temporizador e janelas multiplas no mesmo laco de eventos.
// v9.2 (passo 3): posicao() move a janela para (x, y) - e a peca que
// faltava para o prototipo do desktop em Propria (barra inferior).
// v9.3 (passo 4): imagem() carrega PNG/JPEG do disco (libpng +
// libjpeg-turbo), escala para a caixa pedida e desenha na janela -
// e a peca que faltava para o app Fotos e Videos.
// v9.4 (Propria UX): texto com Xft (UTF-8 de verdade, antialiased,
// com fallback para a fonte core), tela() devolve o tamanho real
// da tela, tema() troca a paleta em runtime, painel() marca a
// janela como barra (classe propria-barra; a camada Dock vem do
// winoptions) e o builtin sha256() (nucleo, espelho no Python).
// v9.5 (desktop): area_clique(janela, x, y, largura, altura,
// funcao, argumento) - regiao clicavel invisivel (janela filha
// InputOnly) que chama a funcao com o argumento ao ser clicada;
// e a peca para alvos de clique maiores que o elemento desenhado
// (a linha inteira de um menu, nao so o icone). EWMH minimo para
// a barra listar as janelas da sessao: janelas_abertas() devolve
// [{id, titulo, minimizada}] do _NET_CLIENT_LIST da raiz e
// ativar_janela(id) pede a ativacao via _NET_ACTIVE_WINDOW.
// v9.7 (build112, user-space em Propria): a PONTE MINIMA com o
// kernel - abrir/fechar_fd/ler_bytes/escrever_bytes, ioctl e
// ioctl_ref (buffers de tamanho fixo validados, errno tratavel,
// nenhum ponteiro cru exposto), empacotar/desempacotar estilo
// struct, poll e soquete (netlink). NENHUMA logica de hardware
// mora aqui: ela vive nas bibliotecas .propria (sis, disco,
// entrada, rede2, barramento), corrigiveis por OTA de texto.
// Para os textos binarios da ponte, o cabecalho do texto passa
// a guardar tambem o comprimento em bytes (antes so o rc).
// v9.8 (build118, rodada de UX parte 2): o visual Fluent do fork
// do dono (propria-ui-fluent.c, base 9.5) PORTADO para cima desta
// linha - nunca uma linha paralela de motor. Entram: cartao()
// (painel arredondado com fundo/borda proprios, desenhado atras
// dos rotulos), barra_progresso() + mudar_progresso() (barra
// arredondada com % 0..100 guardado no elemento) e o PNG com
// alfa de verdade: o decodificador mantem o canal alfa e mistura
// cada pixel contra o RGB do fundo do tema corrente (antes o
// alfa era simplesmente descartado com png_set_strip_alpha).
// O numero 9.8 ficou com este porte; a rodada que o dono
// chamava de "ponte 9.8" (buscar/lseek + abrir privado) NAO
// esta aqui - continua rodada separada e pegara o proximo
// numero livre quando acontecer (ver NOTAS-118).
// v9.9 (build119, rodada do dono): clique_botao() - o despacho de
// ButtonPress guarda o botao do mouse (1/2/3) e o builtin o expoe
// aos callbacks de clique, SEM mudar o contrato deles. E a peca
// que faltava para o clique DIREITO da sessao (relogio da barra
// -> secao Data e Hora das Configuracoes; icone USB da bandeja
// -> menu de remover com seguranca). E a LISTA ganha rolagem:
// roda do mouse (botoes 4/5) desloca a janela visivel e a barra
// de rolagem classica e desenhada quando os itens excedem a
// altura (antes o excedente simplesmente nao aparecia). A
// "ponte" (buscar/lseek + abrir privado) continua fora e
// pegara o proximo numero livre.
// v9.10 (build125, rodada do dono - a tela da conversa da IA):
// a area_clique aprende o ARRASTAR - a janela dela passa a
// escutar ButtonRelease e Button1Motion, e o despacho chama o
// MESMO callback nesses eventos (com estrangulamento de ~3px
// no arrastar, para nao inundar o interpretador). Tres
// builtins novos expoem o ultimo evento de ponteiro numa
// area_clique: clique_x()/clique_y() (coordenadas relativas a
// area) e clique_tipo() (1 = pressionar, 2 = arrastar,
// 3 = soltar). E medir_texto(texto) devolve a largura REAL em
// pixels do texto na fonte da GUI (a mesma medicao Xft que o
// motor usa para desenhar) - os apps pararam de chutar
// 8 px/caractere para quebrar linhas e mapear cliques. A
// "ponte" foi renumerada de novo: pega o proximo numero livre
// (9.11), como ja aconteceu no 9.8/9.9.
// v9.11 (build125, achado do aceite): temporizador() passa a
// REAPROVEITAR a vaga de um temporizador cancelado (janela
// fechada) antes de consumir vaga nova - registrar a cada
// remontagem de tela, o padrao certo desde a v9.6, nao
// esgota mais as 8 vagas. A "ponte" pega o 9.12.
// v9.12 (build125, segundo achado do aceite): janela() ganha
// o MESMO reaproveitamento - a vaga de uma janela ja fechada
// e reutilizada antes de consumir vaga nova. Sem isto, um
// app que remonta a tela a cada estado morria com
// "janela(): limite de janelas atingido" depois de 32
// remontagens (a conversa da IA morreu assim no aceite,
// linha 1492 do app). O erro so ocorre com 32 janelas VIVAS
// ao mesmo tempo. A "ponte" pega o proximo numero livre.
// v9.13 (build126, rodada dos defeitos do hardware real):
// (Frente 1) COLAR nos campos de texto - Ctrl+V/Shift+Insert
// pedem a CLIPBOARD e o clique do meio pede a PRIMARY, pelo
// protocolo de selecoes do X11 dentro do motor (a resposta
// chega por SelectionNotify e e anexada ao fim do campo,
// saneada para uma linha, teto de 8000 bytes). Bump de motor
// justificado: so o motor ve as teclas/cliques do campo e e
// dono do conteudo dele - o ajudante X que a build125 provou
// para COPIAR nao tem como injetar texto no estado interno
// do campo. (Frente 9) builtin selecionar_lista(lista,
// indice) restaura a selecao apos remontagens e rola ate o
// item; a linha selecionada da lista ganha contorno de 2 px
// na cor de destaque (#e95420) - selecionado VISIVEL.
// v9.16 (build133, F4 pos-aceite - PLANO B do alfa, espec.
// F4-revisao.md §4.2.3, decidido pela foto do aceite
// consolidado f4-02): o degrau A do 9.15 (XRender/ARGB32)
// foi REPROVADO no ambiente real - no IceWM NAO ha
// compositor, e sem compositor nada mistura a janela ARGB
// com o que esta atras dela: o RGB guardado do pixel
// transparente e (0,0,0), e os cantos dos icones sairam
// PRETOS sobre o gradiente Luna (o centro a=128 saiu azul
// escuro = pre-multiplicado contra preto, nao contra o
// gradiente). Sai o degrau A inteiro (visual ARGB, Picture,
// PictOpOver) e entra o PLANO B: imagem com transparencia
// (algum a<255 no buffer escalado) ganha janela-filha no
// visual padrao RECORTADA por mascara XShape de 1 bit
// (XShapeCombineMask, ShapeBounding; a>=128 dentro,
// a<128 fora). Dentro da mascara desenha-se a cor CRUA
// (sem mistura); fora dela a janela nao existe e aparece
// o fundo real (o gradiente) - transparencia de verdade
// sem compositor. Sem a extensao SHAPE no servidor, cai
// no fallback de sempre (mistura contra gui_fundo_* +
// XPutImage opaco). Imagem opaca (PNG sem alfa, JPEG) nao
// muda em nada: mesmo XImage, mesmos pixels de sempre.
// Nenhuma builtin nova (81 = 81 contra o 9.15).
// v9.17 (build134, rodada do motor - defeitos do hardware real
// + P1 da auditoria de 2026-12-06): (M1) FIM DO PISCAR -
// gui_desenhar_rotulos/botao/campo/lista desenham num PIXMAP
// (buffer duplo) e mostram o resultado pronto com UM
// XCopyArea; area_clique sem cor_hover nao redesenha mais no
// Enter/Leave (o estado hover continua registrado); mudar_
// texto nao apaga mais direto na janela (o redesenho
// bufferizado cobre o texto antigo) e mudar_progresso
// redesenha pela via bufferizada. (M2) CURSOR DE MAO
// (XC_hand2) em botao/botao_cor, lista, imagem clicavel e
// area_clique, e cursor de texto (XC_xterm) no campo -
// criados uma vez no gui_abrir e aplicados na criacao de
// cada elemento. (M3) builtin nova dica(elemento, texto):
// balao de legenda que aparece apos 600 ms de mouse parado
// sobre o elemento (tipos com janela propria: 2, 3, 4, 5 e
// 6; no rotulo, tipo 1, a dica fica guardada mas NAO dispara
// - sem janela propria, o pai nao segue o ponteiro).
// (M4) CONTENCAO (auditoria, itens 1-3): os callbacks de
// evento (clique de botao/imagem/area, selecao da lista,
// arrastar/soltar da area e o Enter do campo) passam pela
// rede gui_chamar_seguro - erro no callback vira aviso no
// stderr e NAO mata o app (a rede do temporizador ja
// existia); a pilha de tratadores (128) ganha trava nos
// DOIS pontos que empilham: no tentar/erro, o estouro vira
// o erro TRATAVEL "tentar/erro aninhado demais (limite de
// 128)"; no temporizador, avisa no stderr e nao dispara.
// juntar() confere a aridade e o tipo do 1o argumento (com
// texto era SIGSEGV incapturavel). UMA builtin nova
// (82 = 81 + dica); nenhuma assinatura muda.
// v9.18 (build140, auditoria de 2026-12-13, itens 2.14-2.18,
// 5.5 e 5.6): cartao() decrefa as strings de cor de fmt();
// temporizador() libera o callback anterior ao sobrescrever
// e gui_destruir() libera os callbacks dos timers que cancela;
// lista ganha o teto GUI_MAX_ITENS (10000) com die protetor;
// salvar() levanta erro com a causa (die_fmt), igual a
// carregar(), em vez de devolver falso em silencio (o sucesso
// continua devolvendo verdadeiro); builtin nova erros_x()
// expoe a contagem de erros X ignorados, despejada no stderr
// ao fechar a ultima janela, e ativar_janela() devolve falso
// se o XSendEvent falhar; o campo env_cb (morto, nunca lido)
// sai de GuiWidget e GuiTimer e o parametro morto sai de
// chamar() - os callbacks sempre resolveram pelo defenv da
// funcao (ver chamar()); a mensagem do guarda de tratadores
// cheio do gui_chamar_seguro diz a causa real. UMA builtin
// nova (83 = 82 + erros_x).
// v9.15 (build133, Frente F4): gui_desenhar_lista() passa a
// TRUNCAR o texto DESENHADO de cada item para caber na faixa
// util da lista (largura menos a faixa da barra de rolagem,
// quando ela existe, menos as margens), cortando em fronteira
// UTF-8 e acrescentando "..." (U+2026) quando corta. Ate a
// 9.14 a faixa util (larg_util) so era respeitada pelo
// preenchimento da linha selecionada: o texto era desenhado
// integral a partir de x=6, atravessava a faixa da barra (que
// e desenhada depois, por cima dele) e era cortado a seco na
// borda fisica da janela-filha - o "atropelo" da tela Modelos
// no hardware real. O item GUARDADO nao muda: valor() e o
// callback de selecao continuam recebendo o texto integral.
// Nenhuma builtin nova, nenhum contrato novo. (O pisca da
// tela Modelos a cada selecao NAO e do motor: o clique e o
// selecionar_lista() redesenham so a janela-filha da lista;
// quem fecha e remonta a janela inteira e o callback do app -
// ver build133/frentes/F4-diagnostico.md.)
// v9.15 (build133, F4 fechamento - alfa, achado da F1, espec.
// no F4-revisao.md §4.2; o 9.15 nunca saiu desta casa, por
// isso o alfa entra no MESMO 9.15, sem virar 9.16): o PNG
// deixa de ser misturado contra o fundo do tema na CARGA
// (gui_png_decod devolve RGBA reto, 4 bytes/px; JPEG idem
// com a=255). A escala carrega o 4o byte sem pre-multiplicar
// o buffer guardado. A apresentacao tem dois degraus: (A)
// XRender/ARGB32 - janela-filha em visual de 32 bits com
// fundo transparente, Picture da imagem escalada com pixels
// pre-multiplicados (PictStandardARGB32) e PictOpOver, o
// servidor compoe contra o que esta de fato atras (o
// gradiente Luna); (B) sem visual de 32 bits, o caminho de
// hoje intacto (mistura contra gui_fundo_* na escala +
// XPutImage opaco). Icone opaco e JPEG saem bit a bit
// iguais aos de hoje (over com a=255 e identidade). O
// degrau de mascara XShape (plano B do §4.2) NAO entra
// nesta rodada: so e decidido se a foto do guest reprovar
// o degrau A. Nenhuma builtin nova (81 = 81 contra o 9.14).
// v9.14 (build129, rodada Luna): o visual XP Luna do pacote do
// dono PORTADO para cima desta linha (regra Fluent: nunca uma
// linha paralela). Entram rotulo_cor()/botao_cor() (cores por
// elemento), caixa() (fundo solido desenhado na janela),
// gradiente() (degrade vertical por linhas RGB), caixa_
// arredondada() (fundo + borda com raio) e os estados hover/
// pressionado de botao_cor e de area_clique com cor_hover
// opcional (8o argumento). Os tipos novos sao 9/10/11: os tipos
// 7/8 continuam cartao/barra_progresso da v9.8, sem colisao.
#define _POSIX_C_SOURCE 200809L
#define _DEFAULT_SOURCE 1
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <math.h>
#include <setjmp.h>
#include <time.h>
#include <errno.h>
#include <unistd.h>
#include <limits.h>
#include <stdint.h>
#include <fcntl.h>
#include <poll.h>
#include <sys/stat.h>
#include <sys/select.h>
#include <sys/wait.h>
#include <sys/socket.h>
#include <sys/ioctl.h>
#include <sys/types.h>
#include <netdb.h>
// Sem <linux/*.h>: a ponte define localmente o que usa do netlink
// (o layout do sockaddr_nl e estavel e pequeno) - um cabecalho a
// menos para auditar e nenhum pacote de headers do kernel exigido.
#ifndef AF_NETLINK
#define AF_NETLINK 16
#endif
#ifndef AF_PACKET
#define AF_PACKET 17
#endif
struct ponte_nl_addr { unsigned short familia; unsigned short reserva; unsigned int pid; unsigned int grupos; };
#include <openssl/ssl.h>
#include <openssl/sha.h>
#include <openssl/err.h>
#include <X11/Xlib.h>
#include <X11/Xatom.h>
#include <X11/Xutil.h>
#include <X11/keysym.h>
#include <X11/cursorfont.h>
#include <X11/Xft/Xft.h>
#include <X11/extensions/shape.h>

#include <png.h>
#include <jpeglib.h>

static void *xmalloc(size_t n) { void *p = malloc(n ? n : 1); if (!p) { fprintf(stderr, "sem memoria\n"); exit(1); } return p; }
static void *xrealloc(void *p, size_t n) { void *q = realloc(p, n ? n : 1); if (!q) { fprintf(stderr, "sem memoria\n"); exit(1); } return q; }
// Textos tem um cabecalho {rc, tam} logo antes dos dados: rc e a
// contagem de referencias; tam e o comprimento EM BYTES (v9.7 -
// textos binarios com NUL, vindos da ponte, precisam dele).
typedef struct { int rc; int tam; } StrHdr;
static char *str_base(char *s) { return s - sizeof(StrHdr); }
static int *str_rc(char *s) { return &((StrHdr *)(s - sizeof(StrHdr)))->rc; }
static int str_tam(const char *s) { return ((const StrHdr *)(s - sizeof(StrHdr)))->tam; }
static void str_definir_tam(char *s, int tam) { ((StrHdr *)(s - sizeof(StrHdr)))->tam = tam; }
static char *str_alloc(size_t len) { char *base = xmalloc(sizeof(StrHdr) + len + 1); StrHdr *h = (StrHdr *)base; h->rc = 1; h->tam = (int)len; char *s = base + sizeof(StrHdr); s[len] = 0; return s; }
static char *xstrndup(const char *s, size_t n) { char *p = str_alloc(n); memcpy(p, s, n); return p; }
static char *xstrdup(const char *s) { return xstrndup(s, strlen(s)); }

// ---------- string builder ----------
typedef struct { char *buf; size_t n, cap; } SB;
static void sb_init(SB *sb) { sb->cap = 64; sb->n = 0; sb->buf = str_alloc(sb->cap - 1); sb->buf[0] = 0; str_definir_tam(sb->buf, 0); }
static void sb_addn(SB *sb, const char *s, size_t len) {
    if (sb->n + len + 1 > sb->cap) { while (sb->n + len + 1 > sb->cap) sb->cap *= 2; char *nb = xrealloc(str_base(sb->buf), sizeof(StrHdr) + sb->cap); sb->buf = nb + sizeof(StrHdr); }
    memcpy(sb->buf + sb->n, s, len); sb->n += len; sb->buf[sb->n] = 0; str_definir_tam(sb->buf, (int)sb->n);
}
static void sb_add(SB *sb, const char *s) { sb_addn(sb, s, strlen(s)); }
static void sb_addc(SB *sb, char c) { sb_addn(sb, &c, 1); }

// ---------- valores ----------
typedef enum { V_NULO, V_INT, V_FLOAT, V_BOOL, V_STR, V_LIST, V_DICT, V_BIG } Tipo;
typedef struct Valor Valor;
typedef struct { Valor *itens; int n, cap; int rc; } Lista;
typedef struct { char **chaves; Valor *vals; int n, cap; int rc; } Dicio;
typedef struct { int sinal; unsigned int *d; int n, cap; int rc; } Big;
struct Valor { Tipo t; long long i; double f; int b; char *s; Lista *lista; Dicio *dicio; Big *big; };

static Valor v_nulo(void) { Valor v; memset(&v, 0, sizeof v); v.t = V_NULO; return v; }
static Valor v_int(long long i) { Valor v = v_nulo(); v.t = V_INT; v.i = i; return v; }
static Valor v_float(double f) { Valor v = v_nulo(); v.t = V_FLOAT; v.f = f; return v; }
static Valor v_bool(int b) { Valor v = v_nulo(); v.t = V_BOOL; v.b = !!b; return v; }
static Valor v_str(char *s) { Valor v = v_nulo(); v.t = V_STR; v.s = s; return v; }
static Valor v_lista(void) { Valor v = v_nulo(); v.t = V_LIST; v.lista = xmalloc(sizeof(Lista)); v.lista->itens = NULL; v.lista->n = v.lista->cap = 0; v.lista->rc = 1; return v; }
static Valor v_big(Big *b) { Valor v = v_nulo(); v.t = V_BIG; v.big = b; return v; }
static Valor v_dicio(void) { Valor v = v_nulo(); v.t = V_DICT; v.dicio = xmalloc(sizeof(Dicio)); v.dicio->chaves = NULL; v.dicio->vals = NULL; v.dicio->n = v.dicio->cap = 0; v.dicio->rc = 1; return v; }

static void valor_incref(Valor v) {
    if (v.t == V_STR && v.s) (*str_rc(v.s))++;
    else if (v.t == V_LIST) v.lista->rc++;
    else if (v.t == V_DICT) v.dicio->rc++;
    else if (v.t == V_BIG) v.big->rc++;
}
static void valor_decref(Valor v) {
    if (v.t == V_STR && v.s) { if (--(*str_rc(v.s)) <= 0) free(str_base(v.s)); }
    else if (v.t == V_LIST) {
        if (--v.lista->rc <= 0) {
            for (int i = 0; i < v.lista->n; i++) valor_decref(v.lista->itens[i]);
            free(v.lista->itens); free(v.lista);
        }
    } else if (v.t == V_BIG) {
        if (--v.big->rc <= 0) { free(v.big->d); free(v.big); }
    } else if (v.t == V_DICT) {
        if (--v.dicio->rc <= 0) {
            for (int i = 0; i < v.dicio->n; i++) {
                if (--(*str_rc(v.dicio->chaves[i])) <= 0) free(str_base(v.dicio->chaves[i]));
                valor_decref(v.dicio->vals[i]);
            }
            free(v.dicio->chaves); free(v.dicio->vals); free(v.dicio);
        }
    }
}
static void lista_add(Valor lv, Valor item) {
    Lista *l = lv.lista;
    if (l->n == l->cap) { l->cap = l->cap ? l->cap * 2 : 8; l->itens = xrealloc(l->itens, sizeof(Valor) * l->cap); }
    l->itens[l->n++] = item;
    valor_incref(item);
}
static void lista_add_owned(Valor lv, Valor item) { lista_add(lv, item); valor_decref(item); }
static int dicio_find(Valor dv, const char *chave) {
    for (int i = 0; i < dv.dicio->n; i++) if (strcmp(dv.dicio->chaves[i], chave) == 0) return i;
    return -1;
}
static void dicio_set(Valor dv, const char *chave, Valor val) {
    int i = dicio_find(dv, chave);
    if (i >= 0) { valor_decref(dv.dicio->vals[i]); dv.dicio->vals[i] = val; valor_incref(val); return; }
    Dicio *d = dv.dicio;
    if (d->n == d->cap) { d->cap = d->cap ? d->cap * 2 : 8; d->chaves = xrealloc(d->chaves, sizeof(char*) * d->cap); d->vals = xrealloc(d->vals, sizeof(Valor) * d->cap); }
    d->chaves[d->n] = xstrdup(chave); d->vals[d->n] = val; d->n++;
    valor_incref(val);
}
static int eh_num(Valor v) { return v.t == V_INT || v.t == V_FLOAT; }
static double big_para_double(const Big *b);
static double como_float(Valor v) { if (v.t == V_BIG) return big_para_double(v.big); return v.t == V_INT ? (double)v.i : v.f; }
static int verdade(Valor v) {
    switch (v.t) {
        case V_NULO: return 0;
        case V_BOOL: return v.b;
        case V_INT: return v.i != 0;
        case V_FLOAT: return v.f != 0.0;
        case V_STR: return v.s[0] != 0;
        case V_BIG: return v.big->n > 0;
        case V_LIST: return v.lista->n > 0;
        case V_DICT: return v.dicio->n > 0;
    }
    return 0;
}

// ---------- fmt (igual ao motor Python) ----------
static char *big_para_texto(const Big *b);
static double big_para_double(const Big *b);
static Big *para_big(Valor v);
static void big_soltar(Big *b);
static int big_cmp(const Big *a, const Big *b);
static void fmt_sb(SB *sb, Valor v);
static void fmt_num_sb(SB *sb, Valor v) {
    char tmp[64];
    if (v.t == V_INT) { snprintf(tmp, sizeof tmp, "%lld", v.i); sb_add(sb, tmp); return; }
    if (v.f == floor(v.f) && fabs(v.f) < 9e15) { snprintf(tmp, sizeof tmp, "%lld", (long long)v.f); sb_add(sb, tmp); return; }
    snprintf(tmp, sizeof tmp, "%.10g", v.f);
    sb_add(sb, tmp);
}
static void fmt_sb(SB *sb, Valor v) {
    switch (v.t) {
        case V_NULO: sb_add(sb, "None"); break;
        case V_BOOL: sb_add(sb, v.b ? "verdadeiro" : "falso"); break;
        case V_INT: case V_FLOAT: fmt_num_sb(sb, v); break;
        case V_BIG: { char *t = big_para_texto(v.big); sb_add(sb, t); valor_decref(v_str(t)); } break;
        case V_STR: sb_add(sb, v.s); break;
        case V_LIST:
            sb_addc(sb, '[');
            for (int i = 0; i < v.lista->n; i++) { if (i) sb_add(sb, ", "); fmt_sb(sb, v.lista->itens[i]); }
            sb_addc(sb, ']'); break;
        case V_DICT:
            sb_addc(sb, '{');
            for (int i = 0; i < v.dicio->n; i++) {
                if (i) sb_add(sb, ", ");
                sb_addc(sb, '"'); sb_add(sb, v.dicio->chaves[i]); sb_add(sb, "\": ");
                fmt_sb(sb, v.dicio->vals[i]);
            }
            sb_addc(sb, '}'); break;
    }
}
static char *fmt(Valor v) { SB sb; sb_init(&sb); fmt_sb(&sb, v); return sb.buf; }

static int valor_igual(Valor a, Valor b) {
    if ((a.t == V_BIG || b.t == V_BIG) && (eh_num(a) || a.t == V_BIG) && (eh_num(b) || b.t == V_BIG)) {
        if (a.t == V_FLOAT || b.t == V_FLOAT) return como_float(a) == como_float(b);
        Big *ba = para_big(a), *bb = para_big(b);
        int ig = big_cmp(ba, bb) == 0;
        big_soltar(ba); big_soltar(bb);
        return ig;
    }
    if (eh_num(a) && eh_num(b)) return como_float(a) == como_float(b);
    if (a.t != b.t) return 0;
    switch (a.t) {
        case V_NULO: return 1;
        case V_BOOL: return a.b == b.b;
        case V_STR: return str_tam(a.s) == str_tam(b.s) && memcmp(a.s, b.s, (size_t)str_tam(a.s)) == 0;
        case V_LIST:
            if (a.lista->n != b.lista->n) return 0;
            for (int i = 0; i < a.lista->n; i++) if (!valor_igual(a.lista->itens[i], b.lista->itens[i])) return 0;
            return 1;
        case V_DICT:
            if (a.dicio->n != b.dicio->n) return 0;
            for (int i = 0; i < a.dicio->n; i++) {
                int j = dicio_find(b, a.dicio->chaves[i]);
                if (j < 0 || !valor_igual(a.dicio->vals[i], b.dicio->vals[j])) return 0;
            }
            return 1;
        default: return 0;
    }
}


// ---------- inteiros grandes (bigint, base 2^32) ----------
static Big *big_novo(int cap) { Big *b = xmalloc(sizeof(Big)); b->sinal = 1; b->cap = cap > 0 ? cap : 4; b->d = xmalloc(sizeof(unsigned int) * b->cap); b->n = 0; b->rc = 1; return b; }
static void big_soltar(Big *b) { if (--b->rc <= 0) { free(b->d); free(b); } }
static void big_norm(Big *b) { while (b->n > 0 && b->d[b->n - 1] == 0) b->n--; if (b->n == 0) b->sinal = 1; }
static Big *big_copia(const Big *b) { Big *r = big_novo(b->n); memcpy(r->d, b->d, sizeof(unsigned int) * b->n); r->n = b->n; r->sinal = b->sinal; return r; }
static Big *big_de_i64(long long v) { Big *b = big_novo(2); unsigned long long u = v < 0 ? (unsigned long long)(-(v + 1)) + 1 : (unsigned long long)v; b->sinal = v < 0 ? -1 : 1; while (u) { b->d[b->n++] = (unsigned int)u; u >>= 32; } big_norm(b); return b; }
static Big *big_de_texto(const char *s) {
    int sinal = 1;
    if (*s == '-') { sinal = -1; s++; } else if (*s == '+') s++;
    Big *b = big_novo(2);
    while (*s && isdigit((unsigned char)*s)) {
        unsigned long long carry = (unsigned)(*s - '0');
        for (int i = 0; i < b->n; i++) { unsigned long long cur = (unsigned long long)b->d[i] * 10 + carry; b->d[i] = (unsigned int)cur; carry = cur >> 32; }
        while (carry) { if (b->n == b->cap) { b->cap *= 2; b->d = xrealloc(b->d, sizeof(unsigned int) * b->cap); } b->d[b->n++] = (unsigned int)carry; carry >>= 32; }
        s++;
    }
    b->sinal = sinal; big_norm(b); return b;
}
static int big_cmp_mag(const Big *a, const Big *b) {
    if (a->n != b->n) return a->n < b->n ? -1 : 1;
    for (int i = a->n - 1; i >= 0; i--) if (a->d[i] != b->d[i]) return a->d[i] < b->d[i] ? -1 : 1;
    return 0;
}
static int big_cmp(const Big *a, const Big *b) {
    if (a->sinal != b->sinal) return a->sinal < b->sinal ? -1 : 1;
    int m = big_cmp_mag(a, b);
    return a->sinal > 0 ? m : -m;
}
static Big *big_add_mag(const Big *a, const Big *b) {
    int n = a->n > b->n ? a->n : b->n;
    Big *r = big_novo(n + 1);
    unsigned long long carry = 0;
    for (int i = 0; i < n; i++) { unsigned long long s = carry + (i < a->n ? a->d[i] : 0) + (i < b->n ? b->d[i] : 0); r->d[i] = (unsigned int)s; carry = s >> 32; }
    r->n = n; if (carry) r->d[r->n++] = (unsigned int)carry;
    big_norm(r); return r;
}
static Big *big_sub_mag(const Big *a, const Big *b) {
    Big *r = big_novo(a->n);
    long long borrow = 0;
    for (int i = 0; i < a->n; i++) { long long cur = (long long)a->d[i] - (i < b->n ? (long long)b->d[i] : 0) - borrow; if (cur < 0) { cur += 1LL << 32; borrow = 1; } else borrow = 0; r->d[i] = (unsigned int)cur; }
    r->n = a->n; big_norm(r); return r;
}
static Big *big_add(const Big *a, const Big *b) {
    if (a->sinal == b->sinal) { Big *r = big_add_mag(a, b); r->sinal = a->sinal; big_norm(r); return r; }
    int c = big_cmp_mag(a, b);
    if (c == 0) return big_novo(1);
    if (c > 0) { Big *r = big_sub_mag(a, b); r->sinal = a->sinal; big_norm(r); return r; }
    Big *r = big_sub_mag(b, a); r->sinal = b->sinal; big_norm(r); return r;
}
static Big *big_sub(const Big *a, const Big *b) { Big *nb = big_copia(b); nb->sinal = -nb->sinal; if (nb->n == 0) nb->sinal = 1; Big *r = big_add(a, nb); big_soltar(nb); return r; }
static Big *big_mul(const Big *a, const Big *b) {
    if (a->n == 0 || b->n == 0) return big_novo(1);
    Big *r = big_novo(a->n + b->n);
    memset(r->d, 0, sizeof(unsigned int) * (a->n + b->n));
    for (int i = 0; i < a->n; i++) {
        unsigned long long carry = 0;
        for (int j = 0; j < b->n; j++) { unsigned long long cur = r->d[i + j] + (unsigned long long)a->d[i] * b->d[j] + carry; r->d[i + j] = (unsigned int)cur; carry = cur >> 32; }
        int k = i + b->n;
        while (carry) { unsigned long long cur = (unsigned long long)r->d[k] + carry; r->d[k] = (unsigned int)cur; carry = cur >> 32; k++; }
    }
    r->n = a->n + b->n; r->sinal = a->sinal * b->sinal; big_norm(r); return r;
}
static void big_shl1(Big *b) {
    unsigned int carry = 0;
    for (int i = 0; i < b->n; i++) { unsigned int nc = b->d[i] >> 31; b->d[i] = (b->d[i] << 1) | carry; carry = nc; }
    if (carry) { if (b->n == b->cap) { b->cap *= 2; b->d = xrealloc(b->d, sizeof(unsigned int) * b->cap); } b->d[b->n++] = carry; }
}
static int big_bits(const Big *b) { if (b->n == 0) return 0; int bits = (b->n - 1) * 32; unsigned int v = b->d[b->n - 1]; while (v) { bits++; v >>= 1; } return bits; }
static void big_divmod_mag(const Big *a, const Big *b, Big **q_out, Big **r_out) {
    Big *q = big_novo(2); Big *r = big_novo(2);
    for (int i = big_bits(a) - 1; i >= 0; i--) {
        big_shl1(r);
        int bit = (i / 32 < a->n) ? (int)((a->d[i / 32] >> (i % 32)) & 1u) : 0;
        if (bit) { if (r->n == 0) { r->d[0] = 1; r->n = 1; } else r->d[0] |= 1; }
        if (big_cmp_mag(r, b) >= 0) {
            Big *nr = big_sub_mag(r, b); big_soltar(r); r = nr;
            int limb = i / 32, off = i % 32;
            if (limb >= q->cap) { int ncap = limb + 2; q->d = xrealloc(q->d, sizeof(unsigned int) * ncap); for (int k = q->cap; k < ncap; k++) q->d[k] = 0; q->cap = ncap; }
            if (limb >= q->n) { for (int k = q->n; k <= limb; k++) q->d[k] = 0; q->n = limb + 1; }
            q->d[limb] |= (1u << off);
        }
    }
    big_norm(q); big_norm(r);
    *q_out = q; *r_out = r;
}
static unsigned int big_divmod_small(Big *a, unsigned int div) {
    unsigned long long rem = 0;
    for (int i = a->n - 1; i >= 0; i--) { unsigned long long cur = (rem << 32) | a->d[i]; a->d[i] = (unsigned int)(cur / div); rem = cur % div; }
    big_norm(a); return (unsigned int)rem;
}
static char *big_para_texto(const Big *b) {
    if (b->n == 0) return xstrdup("0");
    Big *c = big_copia(b);
    char grupos[600][16]; int ng = 0;
    while (c->n > 0 && ng < 600) { unsigned int r = big_divmod_small(c, 1000000000); snprintf(grupos[ng], 16, "%u", r); ng++; }
    big_soltar(c);
    SB sb; sb_init(&sb);
    if (b->sinal < 0) sb_addc(&sb, '-');
    sb_add(&sb, grupos[ng - 1]);
    for (int i = ng - 2; i >= 0; i--) { int falta = 9 - (int)strlen(grupos[i]); while (falta-- > 0) sb_addc(&sb, '0'); sb_add(&sb, grupos[i]); }
    return sb.buf;
}
static double big_para_double(const Big *b) {
    double d = 0;
    for (int i = b->n - 1; i >= 0; i--) d = d * 4294967296.0 + b->d[i];
    return b->sinal * d;
}
static Big *para_big(Valor v) { return v.t == V_BIG ? big_copia(v.big) : big_de_i64(v.i); }
static int cmp_num(Valor a, Valor b) {
    if ((a.t == V_BIG || b.t == V_BIG) && a.t != V_FLOAT && b.t != V_FLOAT) {
        Big *ba = para_big(a), *bb = para_big(b);
        int c = big_cmp(ba, bb);
        big_soltar(ba); big_soltar(bb);
        return c;
    }
    double da = como_float(a), db = como_float(b);
    return da < db ? -1 : da > db ? 1 : 0;
}

// ---------- erros (tentar/erro via setjmp) ----------
static char erro_msg[2048];
static jmp_buf tratadores[128];
static int n_tratadores = 0;
static void die(int linha, const char *msg) {
    snprintf(erro_msg, sizeof erro_msg, "linha %d: %s", linha, msg);
    if (n_tratadores > 0) longjmp(tratadores[n_tratadores - 1], 1);
    fprintf(stderr, "Erro: %s\n", erro_msg);
    exit(1);
}
static void die_fmt(int linha, const char *formato, const char *detalhe) {
    char buf[1024]; snprintf(buf, sizeof buf, formato, detalhe); die(linha, buf);
}

// ---------- ambientes (escopo) ----------
typedef struct Env {
    struct Env *pai;
    char **nomes; Valor *vals; int n, cap;
    int capturado;
} Env;
static Env *env_novo(Env *pai) { Env *e = xmalloc(sizeof(Env)); e->pai = pai; e->nomes = NULL; e->vals = NULL; e->n = e->cap = 0; e->capturado = 0; return e; }
static int env_find_local(Env *e, const char *nome) {
    for (int i = 0; i < e->n; i++) if (strcmp(e->nomes[i], nome) == 0) return i;
    return -1;
}
static void env_set(Env *e, const char *nome, Valor v) {
    int i = env_find_local(e, nome);
    if (i >= 0) { valor_decref(e->vals[i]); e->vals[i] = v; valor_incref(v); return; }
    if (e->n == e->cap) { e->cap = e->cap ? e->cap * 2 : 16; e->nomes = xrealloc(e->nomes, sizeof(char*) * e->cap); e->vals = xrealloc(e->vals, sizeof(Valor) * e->cap); }
    e->nomes[e->n] = xstrdup(nome); e->vals[e->n] = v; e->n++;
    valor_incref(v);
}
static void env_set_reassign(Env *e, const char *nome, Valor v) {
    Env *alvo = e;
    while (alvo && env_find_local(alvo, nome) < 0) alvo = alvo->pai;
    env_set(alvo ? alvo : e, nome, v);
}
static Valor env_get(Env *e, const char *nome, int linha) {
    int i = env_find_local(e, nome);
    if (i >= 0) return e->vals[i];
    if (e->pai) return env_get(e->pai, nome, linha);
    die_fmt(linha, "variavel nao definida: %s", nome);
    return v_nulo();
}
static int env_tem(Env *e, const char *nome) {
    if (env_find_local(e, nome) >= 0) return 1;
    return e->pai ? env_tem(e->pai, nome) : 0;
}

// ---------- globais da execucao ----------
static long long passos = 0, limite_passos = 50000000;
static void contar_passo(int linha) {
    if (++passos > limite_passos) die(linha, "limite de passos excedido - possivel loop infinito");
}
static char **prog_args; static int n_prog_args = 0;
static char importados[256][PATH_MAX]; static int n_importados = 0;
static int ja_importado(const char *p) { for (int i = 0; i < n_importados; i++) if (strcmp(importados[i], p) == 0) return 1; return 0; }
static void marcar_importado(const char *p) { if (n_importados < 256) { strncpy(importados[n_importados], p, PATH_MAX - 1); n_importados++; } }

// ---------- lexer ----------
typedef enum { T_NUM_I, T_NUM_F, T_NUM_BIG, T_TEXTO, T_NOME, T_KW, T_OP, T_FIM } TokTipo;
typedef struct { TokTipo t; char *s; long long i; double f; int linha; } Tok;
static Tok *toks = NULL; static int n_toks = 0, cap_toks = 0;
static void tok_add(TokTipo t, char *s, long long i, double f, int linha) {
    if (n_toks == cap_toks) { cap_toks = cap_toks ? cap_toks * 2 : 256; toks = xrealloc(toks, sizeof(Tok) * cap_toks); }
    toks[n_toks].t = t; toks[n_toks].s = s; toks[n_toks].i = i; toks[n_toks].f = f; toks[n_toks].linha = linha; n_toks++;
}
static const char *PALAVRAS[] = {"seja","mostre","se","senao","enquanto","funcao","retorne","verdadeiro","falso","e","ou","nao","para","em","tentar","erro","importar", NULL};
static int eh_palavra(const char *s) { for (int i = 0; PALAVRAS[i]; i++) if (strcmp(PALAVRAS[i], s) == 0) return 1; return 0; }

static void lexer(const char *src) {
    int linha = 1; size_t n = strlen(src), i = 0;
    while (i < n) {
        char c = src[i];
        if (isspace((unsigned char)c)) { if (c == '\n') linha++; i++; continue; }
        if (c == '#') { while (i < n && src[i] != '\n') i++; continue; }
        if (c == '"') {
            SB sb; sb_init(&sb); i++;
            int fechou = 0;
            while (i < n) {
                if (src[i] == '"') { fechou = 1; i++; break; }
                if (src[i] == '\\' && i + 1 < n) {
                    char e = src[i + 1];
                    sb_addc(&sb, e == 'n' ? '\n' : e == 't' ? '\t' : e);
                    i += 2;
                } else { if (src[i] == '\n') linha++; sb_addc(&sb, src[i]); i++; }
            }
            if (!fechou) die(linha, "texto sem aspas de fechamento");
            tok_add(T_TEXTO, sb.buf, 0, 0, linha); continue;
        }
        if (isdigit((unsigned char)c)) {
            size_t j = i; int dot = 0;
            while (j < n && (isdigit((unsigned char)src[j]) || (src[j] == '.' && !dot))) { if (src[j] == '.') dot = 1; j++; }
            char *txt = xstrndup(src + i, j - i);
            if (dot) tok_add(T_NUM_F, NULL, 0, strtod(txt, NULL), linha);
            else { errno = 0; long long vv = strtoll(txt, NULL, 10); if (errno == ERANGE) tok_add(T_NUM_BIG, txt, 0, 0, linha); else tok_add(T_NUM_I, NULL, vv, 0, linha); }
            i = j; continue;
        }
        if (isalpha((unsigned char)c) || c == '_' || (unsigned char)c >= 128) {
            size_t j = i;
            while (j < n && (isalnum((unsigned char)src[j]) || src[j] == '_' || (unsigned char)src[j] >= 128)) j++;
            char *w = xstrndup(src + i, j - i);
            tok_add(eh_palavra(w) ? T_KW : T_NOME, w, 0, 0, linha);
            i = j; continue;
        }
        if (i + 1 < n) {
            char dois[3] = {src[i], src[i + 1], 0};
            if (strcmp(dois, "==") == 0 || strcmp(dois, "!=") == 0 || strcmp(dois, "<=") == 0 || strcmp(dois, ">=") == 0) {
                tok_add(T_OP, xstrdup(dois), 0, 0, linha); i += 2; continue;
            }
        }
        if (strchr("+-*/%<>=(){}[],:", c)) { char um[2] = {c, 0}; tok_add(T_OP, xstrdup(um), 0, 0, linha); i++; continue; }
        char buf[64]; snprintf(buf, sizeof buf, "caractere inesperado: %c", c); die(linha, buf);
    }
    tok_add(T_FIM, NULL, 0, 0, linha);
}

// ---------- AST e parser ----------
enum {
    N_NUM_I, N_NUM_F, N_NUM_BIG, N_TXT, N_BOOL, N_VAR, N_NEG, N_NAO, N_BIN, N_E, N_OU,
    N_LISTA, N_DICIO, N_INDICE, N_CHAMA,
    N_SEJA, N_ATRIBUIR, N_ATRIBUIR_INDICE, N_MOSTRE, N_EXPR, N_SE,
    N_ENQUANTO, N_PARA, N_FUNCAO, N_RETORNE, N_TENTAR, N_IMPORTAR, N_BLOCO
};
typedef struct No {
    int k, linha;
    char *s;              // nome, operador ou chave
    long long i; double f;
    struct No **filhos; int n, cap;
    char **chaves;        // N_DICIO: chaves na ordem dos filhos
    char **params; int nparams; // N_FUNCAO
} No;
static No *no_novo(int k, int linha) { No *no = xmalloc(sizeof(No)); memset(no, 0, sizeof(No)); no->k = k; no->linha = linha; return no; }
static void no_add(No *no, No *filho) {
    if (no->n == no->cap) { no->cap = no->cap ? no->cap * 2 : 8; no->filhos = xrealloc(no->filhos, sizeof(No*) * no->cap); }
    no->filhos[no->n++] = filho;
}

static int ppos = 0;
static Tok *peek(void) { return &toks[ppos]; }
static int at_op(const char *v) { Tok *t = peek(); return t->t == T_OP && t->s && strcmp(t->s, v) == 0; }
static int at_kw(const char *v) { Tok *t = peek(); return t->t == T_KW && t->s && strcmp(t->s, v) == 0; }
static Tok *eat(void) { return &toks[ppos++]; }
static void espera_op(const char *v) {
    if (!at_op(v)) { char b[128]; snprintf(b, sizeof b, "esperado %s", v); die(peek()->linha, b); }
    ppos++;
}
static No *parse_expr(void);
static No *parse_bloco(void);
static No *parse_stmt(void);

static No *parse_atomo(void) {
    Tok *t = peek();
    No *no = NULL;
    if (t->t == T_NUM_I) { eat(); no = no_novo(N_NUM_I, t->linha); no->i = t->i; }
    else if (t->t == T_NUM_BIG) { eat(); no = no_novo(N_NUM_BIG, t->linha); no->s = t->s; }
    else if (t->t == T_NUM_F) { eat(); no = no_novo(N_NUM_F, t->linha); no->f = t->f; }
    else if (t->t == T_TEXTO) { eat(); no = no_novo(N_TXT, t->linha); no->s = t->s; }
    else if (at_kw("verdadeiro")) { eat(); no = no_novo(N_BOOL, t->linha); no->i = 1; }
    else if (at_kw("falso")) { eat(); no = no_novo(N_BOOL, t->linha); no->i = 0; }
    else if (at_op("[")) {
        eat(); no = no_novo(N_LISTA, t->linha);
        if (!at_op("]")) {
            no_add(no, parse_expr());
            while (at_op(",")) { eat(); no_add(no, parse_expr()); }
        }
        espera_op("]");
    } else if (at_op("{")) {
        eat(); no = no_novo(N_DICIO, t->linha);
        if (!at_op("}")) {
            while (1) {
                Tok *kt = peek();
                if (kt->t != T_TEXTO && kt->t != T_NOME) die(kt->linha, "chave de dicionario inesperada");
                eat();
                no->chaves = xrealloc(no->chaves, sizeof(char*) * (no->n + 1));
                no->chaves[no->n] = kt->s;
                espera_op(":");
                no_add(no, parse_expr());
                if (at_op(",")) { eat(); continue; }
                break;
            }
        }
        espera_op("}");
    } else if (t->t == T_NOME) {
        eat();
        if (at_op("(")) {
            eat(); no = no_novo(N_CHAMA, t->linha); no->s = t->s;
            if (!at_op(")")) {
                no_add(no, parse_expr());
                while (at_op(",")) { eat(); no_add(no, parse_expr()); }
            }
            espera_op(")");
        } else { no = no_novo(N_VAR, t->linha); no->s = t->s; }
    } else if (at_op("(")) {
        eat(); no = parse_expr(); espera_op(")");
    } else {
        die(t->linha, "expressao inesperada");
    }
    while (at_op("[")) {
        eat(); No *idx = parse_expr(); espera_op("]");
        No *in = no_novo(N_INDICE, t->linha); no_add(in, no); no_add(in, idx); no = in;
    }
    return no;
}
static No *parse_unario(void) {
    Tok *t = peek();
    if (at_kw("nao")) { eat(); No *no = no_novo(N_NAO, t->linha); no_add(no, parse_unario()); return no; }
    if (at_op("-")) { eat(); No *no = no_novo(N_NEG, t->linha); no_add(no, parse_unario()); return no; }
    return parse_atomo();
}
static No *parse_termo(void) {
    No *no = parse_unario();
    while (peek()->t == T_OP && peek()->s && (strcmp(peek()->s, "*") == 0 || strcmp(peek()->s, "/") == 0 || strcmp(peek()->s, "%") == 0)) {
        Tok *op = eat(); No *b = no_novo(N_BIN, op->linha); b->s = op->s; no_add(b, no); no_add(b, parse_unario()); no = b;
    }
    return no;
}
static No *parse_soma(void) {
    No *no = parse_termo();
    while (peek()->t == T_OP && peek()->s && (strcmp(peek()->s, "+") == 0 || strcmp(peek()->s, "-") == 0)) {
        Tok *op = eat(); No *b = no_novo(N_BIN, op->linha); b->s = op->s; no_add(b, no); no_add(b, parse_termo()); no = b;
    }
    return no;
}
static No *parse_cmp(void) {
    No *no = parse_soma();
    while (peek()->t == T_OP && peek()->s && (strcmp(peek()->s, "==") == 0 || strcmp(peek()->s, "!=") == 0 || strcmp(peek()->s, "<") == 0 || strcmp(peek()->s, "<=") == 0 || strcmp(peek()->s, ">") == 0 || strcmp(peek()->s, ">=") == 0)) {
        Tok *op = eat(); No *b = no_novo(N_BIN, op->linha); b->s = op->s; no_add(b, no); no_add(b, parse_soma()); no = b;
    }
    return no;
}
static No *parse_e(void) {
    No *no = parse_cmp();
    while (at_kw("e")) { Tok *op = eat(); No *b = no_novo(N_E, op->linha); no_add(b, no); no_add(b, parse_cmp()); no = b; }
    return no;
}
static No *parse_expr(void) {
    No *no = parse_e();
    while (at_kw("ou")) { Tok *op = eat(); No *b = no_novo(N_OU, op->linha); no_add(b, no); no_add(b, parse_e()); no = b; }
    return no;
}
static No *parse_bloco(void) {
    int linha = peek()->linha;
    espera_op("{");
    No *bl = no_novo(N_BLOCO, linha);
    while (!at_op("}")) no_add(bl, parse_stmt());
    espera_op("}");
    return bl;
}
static No *parse_stmt(void) {
    Tok *t = peek();
    if (at_kw("seja")) {
        eat(); Tok *nome = eat();
        if (nome->t != T_NOME) die(nome->linha, "esperado nome apos seja");
        espera_op("=");
        No *no = no_novo(N_SEJA, t->linha); no->s = nome->s; no_add(no, parse_expr()); return no;
    }
    if (at_kw("mostre")) { eat(); No *no = no_novo(N_MOSTRE, t->linha); no_add(no, parse_expr()); return no; }
    if (at_kw("se")) {
        eat(); No *no = no_novo(N_SE, t->linha);
        no_add(no, parse_expr()); no_add(no, parse_bloco());
        if (at_kw("senao")) { eat(); no_add(no, parse_bloco()); }
        return no;
    }
    if (at_kw("enquanto")) { eat(); No *no = no_novo(N_ENQUANTO, t->linha); no_add(no, parse_expr()); no_add(no, parse_bloco()); return no; }
    if (at_kw("para")) {
        eat(); Tok *nome = eat();
        if (nome->t != T_NOME) die(nome->linha, "esperado nome apos para");
        if (!at_kw("em")) die(peek()->linha, "esperado 'em'");
        eat();
        No *no = no_novo(N_PARA, t->linha); no->s = nome->s;
        no_add(no, parse_expr()); no_add(no, parse_bloco()); return no;
    }
    if (at_kw("funcao")) {
        eat(); Tok *nome = eat();
        if (nome->t != T_NOME) die(nome->linha, "esperado nome da funcao");
        No *no = no_novo(N_FUNCAO, t->linha); no->s = nome->s;
        espera_op("(");
        if (!at_op(")")) {
            while (1) {
                Tok *p = eat();
                if (p->t != T_NOME) die(p->linha, "esperado parametro");
                no->params = xrealloc(no->params, sizeof(char*) * (no->nparams + 1));
                no->params[no->nparams++] = p->s;
                if (at_op(",")) { eat(); continue; }
                break;
            }
        }
        espera_op(")");
        no_add(no, parse_bloco());
        return no;
    }
    if (at_kw("retorne")) { eat(); No *no = no_novo(N_RETORNE, t->linha); no_add(no, parse_expr()); return no; }
    if (at_kw("tentar")) {
        eat(); No *no = no_novo(N_TENTAR, t->linha);
        no_add(no, parse_bloco());
        if (!at_kw("erro")) die(peek()->linha, "esperado 'erro' apos bloco tentar");
        eat(); no_add(no, parse_bloco());
        return no;
    }
    if (at_kw("importar")) { eat(); No *no = no_novo(N_IMPORTAR, t->linha); no_add(no, parse_expr()); return no; }
    if (t->t == T_NOME) {
        // atribuicao simples: nome = expr
        if (ppos + 1 < n_toks && toks[ppos + 1].t == T_OP && toks[ppos + 1].s && strcmp(toks[ppos + 1].s, "=") == 0) {
            eat(); eat();
            No *no = no_novo(N_ATRIBUIR, t->linha); no->s = t->s; no_add(no, parse_expr()); return no;
        }
        // atribuicao por indice: alvo[...] = expr  (varredura de colchetes)
        if (ppos + 1 < n_toks && toks[ppos + 1].t == T_OP && toks[ppos + 1].s && strcmp(toks[ppos + 1].s, "[") == 0) {
            int i = ppos + 1, prof = 0, ok = 0;
            while (i < n_toks) {
                if (toks[i].t == T_OP && toks[i].s && strcmp(toks[i].s, "[") == 0) prof++;
                else if (toks[i].t == T_OP && toks[i].s && strcmp(toks[i].s, "]") == 0) {
                    prof--;
                    if (prof == 0) {
                        i++;
                        if (i < n_toks && toks[i].t == T_OP && toks[i].s && strcmp(toks[i].s, "[") == 0) continue;
                        break;
                    }
                }
                i++;
            }
            if (i < n_toks && toks[i].t == T_OP && toks[i].s && strcmp(toks[i].s, "=") == 0) ok = 1;
            if (ok) {
                No *alvo = parse_atomo();
                espera_op("=");
                No *no = no_novo(N_ATRIBUIR_INDICE, t->linha);
                no_add(no, alvo); no_add(no, parse_expr()); return no;
            }
        }
    }
    No *no = no_novo(N_EXPR, t->linha); no_add(no, parse_expr()); return no;
}
static No *parse_programa(void) {
    No *bl = no_novo(N_BLOCO, 1);
    while (peek()->t != T_FIM) no_add(bl, parse_stmt());
    return bl;
}

// ---------- funcoes registradas ----------
typedef struct { char *nome; char **params; int nparams; No *corpo; Env *defenv; } FuncDef;
static FuncDef funcs[512]; static int n_funcs = 0;
static void registrar_funcao(const char *nome, char **params, int nparams, No *corpo, Env *defenv) {
    defenv->capturado = 1;
    for (int i = 0; i < n_funcs; i++) if (strcmp(funcs[i].nome, nome) == 0) {
        funcs[i].params = params; funcs[i].nparams = nparams; funcs[i].corpo = corpo; funcs[i].defenv = defenv; return;
    }
    if (n_funcs >= 512) return;
    funcs[n_funcs].nome = xstrdup(nome); funcs[n_funcs].params = params; funcs[n_funcs].nparams = nparams;
    funcs[n_funcs].corpo = corpo; funcs[n_funcs].defenv = defenv; n_funcs++;
}
static FuncDef *achar_funcao(const char *nome) {
    for (int i = n_funcs - 1; i >= 0; i--) if (strcmp(funcs[i].nome, nome) == 0) return &funcs[i];
    return NULL;
}

// ---------- utilidades de texto ----------
static int utf8_len(const char *s) { int n = 0; while (*s) { if ((*s & 0xC0) != 0x80) n++; s++; } return n; }
static char *utf8_char_at(const char *s, long long idx) {
    long long n = 0;
    while (*s) {
        int len = (*s & 0x80) == 0 ? 1 : (*s & 0xE0) == 0xC0 ? 2 : (*s & 0xF0) == 0xE0 ? 3 : 4;
        if (n == idx) return xstrndup(s, len);
        s += len; n++;
    }
    return NULL;
}
static char *aparar_str(const char *s) {
    while (*s && isspace((unsigned char)*s)) s++;
    size_t n = strlen(s);
    while (n > 0 && isspace((unsigned char)s[n - 1])) n--;
    return xstrndup(s, n);
}
static Valor aplicar_indice(Valor base, Valor idx, int linha) {
    if (base.t == V_DICT) {
        if (idx.t != V_STR) die(linha, "chave de dicionario precisa ser texto");
        int i = dicio_find(base, idx.s);
        if (i < 0) die_fmt(linha, "chave nao encontrada: %s", idx.s);
        Valor r = base.dicio->vals[i]; valor_incref(r); return r;
    }
    if (base.t == V_STR) {
        if (idx.t != V_INT) die(linha, "posicao precisa ser numero inteiro");
        char *c = utf8_char_at(base.s, idx.i);
        if (!c) { char b[64]; snprintf(b, sizeof b, "posicao invalida: %lld", idx.i); die(linha, b); }
        return v_str(c);
    }
    if (base.t == V_LIST) {
        if (idx.t != V_INT || idx.i < 0 || idx.i >= base.lista->n) {
            char b[64]; snprintf(b, sizeof b, "posicao invalida: %lld", idx.t == V_INT ? idx.i : -1); die(linha, b);
        }
        Valor r = base.lista->itens[idx.i]; valor_incref(r); return r;
    }
    die(linha, "valor nao tem posicoes");
    return v_nulo();
}
static Valor aplicar_bin(const char *op, Valor x, Valor y, int linha) {
    if (strcmp(op, "+") == 0 && (x.t == V_STR || y.t == V_STR)) {
        // v9.7: texto + texto concatena pelos COMPRIMENTOS guardados
        // (binario-seguro: buffers da ponte com NUL nao truncam).
        // Para texto comum o resultado e identico ao de sempre.
        if (x.t == V_STR && y.t == V_STR) {
            SB sb; sb_init(&sb);
            sb_addn(&sb, x.s, (size_t)str_tam(x.s));
            sb_addn(&sb, y.s, (size_t)str_tam(y.s));
            return v_str(sb.buf);
        }
        char *a = fmt(x), *b = fmt(y);
        SB sb; sb_init(&sb); sb_add(&sb, a); sb_add(&sb, b);
        valor_decref(v_str(a)); valor_decref(v_str(b));
        return v_str(sb.buf);
    }
    if (strcmp(op, "==") == 0) return v_bool(valor_igual(x, y));
    if (strcmp(op, "!=") == 0) return v_bool(!valor_igual(x, y));
    if ((x.t == V_BIG || y.t == V_BIG) && (eh_num(x) || x.t == V_BIG) && (eh_num(y) || y.t == V_BIG) && x.t != V_FLOAT && y.t != V_FLOAT) {
        Big *bx = para_big(x), *by = para_big(y);
        Valor r;
        if (strcmp(op, "+") == 0) r = v_big(big_add(bx, by));
        else if (strcmp(op, "-") == 0) r = v_big(big_sub(bx, by));
        else if (strcmp(op, "*") == 0) r = v_big(big_mul(bx, by));
        else if (strcmp(op, "/") == 0 || strcmp(op, "%") == 0) {
            if (by->n == 0) { big_soltar(bx); big_soltar(by); die(linha, strcmp(op, "/") == 0 ? "divisao por zero" : "resto de divisao por zero"); }
            Big *am = big_copia(bx); am->sinal = 1;
            Big *bm = big_copia(by); bm->sinal = 1;
            Big *q, *resto;
            big_divmod_mag(am, bm, &q, &resto);
            if (strcmp(op, "/") == 0) {
                if (resto->n == 0) { q->sinal = bx->sinal * by->sinal; big_norm(q); r = v_big(q); big_soltar(resto); }
                else { r = v_float(big_para_double(bx) / big_para_double(by)); big_soltar(q); big_soltar(resto); }
            } else {
                resto->sinal = bx->sinal; big_norm(resto);
                r = v_big(resto); big_soltar(q);
            }
            big_soltar(am); big_soltar(bm);
        }
        else if (strcmp(op, "<") == 0) r = v_bool(big_cmp(bx, by) < 0);
        else if (strcmp(op, "<=") == 0) r = v_bool(big_cmp(bx, by) <= 0);
        else if (strcmp(op, ">") == 0) r = v_bool(big_cmp(bx, by) > 0);
        else if (strcmp(op, ">=") == 0) r = v_bool(big_cmp(bx, by) >= 0);
        else { big_soltar(bx); big_soltar(by); die(linha, "operacao nao suportada entre esses tipos"); }
        big_soltar(bx); big_soltar(by);
        return r;
    }
    if (eh_num(x) && eh_num(y)) {
        if (strcmp(op, "+") == 0) { if (x.t == V_INT && y.t == V_INT) { long long rr; if (__builtin_add_overflow(x.i, y.i, &rr)) return v_big(big_add(big_de_i64(x.i), big_de_i64(y.i))); return v_int(rr); } return v_float(como_float(x) + como_float(y)); }
        if (strcmp(op, "-") == 0) { if (x.t == V_INT && y.t == V_INT) { long long rr; if (__builtin_sub_overflow(x.i, y.i, &rr)) return v_big(big_sub(big_de_i64(x.i), big_de_i64(y.i))); return v_int(rr); } return v_float(como_float(x) - como_float(y)); }
        if (strcmp(op, "*") == 0) { if (x.t == V_INT && y.t == V_INT) { long long rr; if (__builtin_mul_overflow(x.i, y.i, &rr)) return v_big(big_mul(big_de_i64(x.i), big_de_i64(y.i))); return v_int(rr); } return v_float(como_float(x) * como_float(y)); }
        if (strcmp(op, "/") == 0) {
            if (como_float(y) == 0.0) die(linha, "divisao por zero");
            if (x.t == V_INT && y.t == V_INT && y.i != 0 && x.i % y.i == 0) return v_int(x.i / y.i);
            return v_float(como_float(x) / como_float(y));
        }
        if (strcmp(op, "%") == 0) {
            if (x.t == V_INT && y.t == V_INT) { if (y.i == 0) die(linha, "resto de divisao por zero"); return v_int(x.i % y.i); }
            if (como_float(y) == 0.0) die(linha, "resto de divisao por zero");
            return v_float(fmod(como_float(x), como_float(y)));
        }
        if (strcmp(op, "<") == 0) return v_bool(como_float(x) < como_float(y));
        if (strcmp(op, "<=") == 0) return v_bool(como_float(x) <= como_float(y));
        if (strcmp(op, ">") == 0) return v_bool(como_float(x) > como_float(y));
        if (strcmp(op, ">=") == 0) return v_bool(como_float(x) >= como_float(y));
    }
    if (x.t == V_STR && y.t == V_STR) {
        int c = strcmp(x.s, y.s);
        if (strcmp(op, "<") == 0) return v_bool(c < 0);
        if (strcmp(op, "<=") == 0) return v_bool(c <= 0);
        if (strcmp(op, ">") == 0) return v_bool(c > 0);
        if (strcmp(op, ">=") == 0) return v_bool(c >= 0);
    }
    die(linha, "operacao nao suportada entre esses tipos");
    return v_nulo();
}

// ---------- caminhos confinados (igual ao motor Python) ----------
static char *abspath_lex(const char *caminho) {
    char cwd[PATH_MAX];
    SB completo; sb_init(&completo);
    if (caminho[0] != '/') { if (!getcwd(cwd, sizeof cwd)) strcpy(cwd, "."); sb_add(&completo, cwd); sb_addc(&completo, '/'); }
    sb_add(&completo, caminho);
    // normaliza . e .. lexicalmente
    char *s = completo.buf;
    char *partes[1024]; int np = 0;
    char *tok = strtok(s, "/");
    while (tok) {
        if (strcmp(tok, "..") == 0) { if (np > 0) np--; }
        else if (strcmp(tok, ".") != 0 && tok[0]) partes[np++] = tok;
        tok = strtok(NULL, "/");
    }
    SB out; sb_init(&out);
    for (int i = 0; i < np; i++) { sb_addc(&out, '/'); sb_add(&out, partes[i]); }
    if (np == 0) sb_addc(&out, '/');
    valor_decref(v_str(completo.buf));
    return out.buf;
}
static char *caminho_permitido(const char *caminho) {
    const char *base_env = getenv("PROPRIA_BASE_DIR");
    char cwd[PATH_MAX];
    const char *base = base_env ? base_env : (getcwd(cwd, sizeof cwd) ? cwd : ".");
    char *base_abs = abspath_lex(base);
    char *alvo;
    if (caminho[0] == '/') alvo = abspath_lex(caminho);
    else { SB sb; sb_init(&sb); sb_add(&sb, base_abs); sb_addc(&sb, '/'); sb_add(&sb, caminho); alvo = abspath_lex(sb.buf); valor_decref(v_str(sb.buf)); }
    size_t bl = strlen(base_abs);
    int ok = strncmp(alvo, base_abs, bl) == 0 && (alvo[bl] == '/' || alvo[bl] == 0);
    valor_decref(v_str(base_abs));
    if (!ok) { valor_decref(v_str(alvo)); return NULL; }
    return alvo;
}
static char *ler_arquivo(const char *caminho, long *tam_out) {
    FILE *f = fopen(caminho, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END); long tam = ftell(f); fseek(f, 0, SEEK_SET);
    char *buf = xmalloc(tam + 1);
    if (tam > 0 && fread(buf, 1, tam, f) != (size_t)tam) { fclose(f); return NULL; }
    buf[tam] = 0; fclose(f);
    if (tam_out) *tam_out = tam;
    return buf;
}
static void criar_pastas(const char *caminho) {
    char tmp[PATH_MAX]; strncpy(tmp, caminho, sizeof tmp - 1); tmp[sizeof tmp - 1] = 0;
    for (char *p = tmp + 1; *p; p++) if (*p == '/') { *p = 0; mkdir(tmp, 0777); *p = '/'; }
}

// ---------- JSON ----------
static void json_sb(SB *sb, Valor v) {
    switch (v.t) {
        case V_NULO: sb_add(sb, "null"); break;
        case V_BOOL: sb_add(sb, v.b ? "true" : "false"); break;
        case V_INT: case V_FLOAT: case V_BIG: { char *n = fmt(v); sb_add(sb, n); valor_decref(v_str(n)); } break;
        case V_STR:
            sb_addc(sb, '"');
            for (const char *p = v.s; *p; p++) {
                if (*p == '"') sb_add(sb, "\\\"");
                else if (*p == '\\') sb_add(sb, "\\\\");
                else if (*p == '\n') sb_add(sb, "\\n");
                else if (*p == '\t') sb_add(sb, "\\t");
                else if (*p == '\r') sb_add(sb, "\\r");
                else sb_addc(sb, *p);
            }
            sb_addc(sb, '"'); break;
        case V_LIST:
            sb_addc(sb, '[');
            for (int i = 0; i < v.lista->n; i++) { if (i) sb_add(sb, ", "); json_sb(sb, v.lista->itens[i]); }
            sb_addc(sb, ']'); break;
        case V_DICT:
            sb_addc(sb, '{');
            for (int i = 0; i < v.dicio->n; i++) {
                if (i) sb_add(sb, ", ");
                Valor chave = v_str(v.dicio->chaves[i]); json_sb(sb, chave);
                sb_add(sb, ": "); json_sb(sb, v.dicio->vals[i]);
            }
            sb_addc(sb, '}'); break;
    }
}
typedef struct { const char *p; int ok; } JsonP;
static void json_skip(JsonP *j) { while (*j->p && isspace((unsigned char)*j->p)) j->p++; }
static Valor json_valor(JsonP *j);
static Valor json_texto(JsonP *j) {
    if (*j->p != '"') { j->ok = 0; return v_nulo(); }
    j->p++;
    SB sb; sb_init(&sb);
    while (*j->p && *j->p != '"') {
        if (*j->p == '\\' && j->p[1]) {
            j->p++;
            char e = *j->p;
            if (e == 'n') sb_addc(&sb, '\n');
            else if (e == 't') sb_addc(&sb, '\t');
            else if (e == 'r') sb_addc(&sb, '\r');
            else if (e == 'u') {
                // \uXXXX: converte BMP basico para UTF-8
                unsigned code = 0;
                for (int k = 0; k < 4 && isxdigit((unsigned char)j->p[1]); k++) {
                    j->p++;
                    char h = *j->p;
                    code = code * 16 + (isdigit((unsigned char)h) ? h - '0' : (h >= 'a' && h <= 'f') ? h - 'a' + 10 : h - 'A' + 10);
                }
                if (code < 0x80) sb_addc(&sb, (char)code);
                else if (code < 0x800) { sb_addc(&sb, 0xC0 | (code >> 6)); sb_addc(&sb, 0x80 | (code & 0x3F)); }
                else { sb_addc(&sb, 0xE0 | (code >> 12)); sb_addc(&sb, 0x80 | ((code >> 6) & 0x3F)); sb_addc(&sb, 0x80 | (code & 0x3F)); }
            }
            else sb_addc(&sb, e);
            j->p++;
        } else { sb_addc(&sb, *j->p); j->p++; }
    }
    if (*j->p != '"') { j->ok = 0; return v_nulo(); }
    j->p++;
    return v_str(sb.buf);
}
static Valor json_valor(JsonP *j) {
    json_skip(j);
    char c = *j->p;
    if (c == '{') {
        j->p++; Valor d = v_dicio(); json_skip(j);
        if (*j->p == '}') { j->p++; return d; }
        while (1) {
            json_skip(j); Valor k = json_texto(j);
            if (!j->ok) return v_nulo();
            json_skip(j);
            if (*j->p != ':') { j->ok = 0; return v_nulo(); }
            j->p++;
            Valor val = json_valor(j);
            if (!j->ok) return v_nulo();
            dicio_set(d, k.s, val); valor_decref(val); valor_decref(k);
            json_skip(j);
            if (*j->p == ',') { j->p++; continue; }
            if (*j->p == '}') { j->p++; return d; }
            j->ok = 0; return v_nulo();
        }
    }
    if (c == '[') {
        j->p++; Valor l = v_lista(); json_skip(j);
        if (*j->p == ']') { j->p++; return l; }
        while (1) {
            Valor val = json_valor(j);
            if (!j->ok) return v_nulo();
            lista_add_owned(l, val);
            json_skip(j);
            if (*j->p == ',') { j->p++; continue; }
            if (*j->p == ']') { j->p++; return l; }
            j->ok = 0; return v_nulo();
        }
    }
    if (c == '"') return json_texto(j);
    if (strncmp(j->p, "true", 4) == 0) { j->p += 4; return v_bool(1); }
    if (strncmp(j->p, "false", 5) == 0) { j->p += 5; return v_bool(0); }
    if (strncmp(j->p, "null", 4) == 0) { j->p += 4; return v_nulo(); }
    char *fim;
    double d = strtod(j->p, &fim);
    if (fim == j->p) { j->ok = 0; return v_nulo(); }
    int eh_int = 1;
    for (const char *p = j->p; p < fim; p++) if (*p == '.' || *p == 'e' || *p == 'E') eh_int = 0;
    if (eh_int && fim - j->p > 18) { char *copia = xstrndup(j->p, fim - j->p); Big *b = big_de_texto(copia); valor_decref(v_str(copia)); j->p = fim; return v_big(b); }
    j->p = fim;
    return eh_int ? v_int((long long)d) : v_float(d);
}

// ---------- HTTP (v7.0: rede no motor C, soquetes + OpenSSL) ----------
typedef struct { long status; char *corpo; char *cabecalhos; } HttpResp;

static int http_ler_tudo(int fd, SSL *ssl, SB *out) {
    char buf[8192];
    while (1) {
        int r = ssl ? SSL_read(ssl, buf, sizeof buf) : (int)recv(fd, buf, sizeof buf, 0);
        if (r <= 0) break;
        sb_addn(out, buf, r);
    }
    return 0;
}

// extrai o valor de um cabecalho (sem diferenciar maiusculas/minusculas)
static char *http_cabecalho(const char *cab, const char *nome) {
    size_t nl = strlen(nome);
    const char *p = cab;
    while (*p) {
        const char *fim = strstr(p, "\r\n");
        if (!fim) fim = p + strlen(p);
        if ((size_t)(fim - p) > nl + 1 && strncasecmp(p, nome, nl) == 0 && p[nl] == ':') {
            const char *v = p + nl + 1;
            while (*v == ' ' || *v == '\t') v++;
            return xstrndup(v, fim - v);
        }
        if (!*fim) break;
        p = fim + 2;
    }
    return NULL;
}

static HttpResp http_pedir(const char *metodo, const char *url, const char *cab_extra, const char *corpo, int linha, int redir) {
    int tls = 0;
    const char *resto = url;
    if (strncmp(url, "https://", 8) == 0) { tls = 1; resto = url + 8; }
    else if (strncmp(url, "http://", 7) == 0) { resto = url + 7; }
    else die(linha, "url invalida (precisa comecar com http:// ou https://)");
    const char *barra = strchr(resto, '/');
    char *host_port = barra ? xstrndup(resto, barra - resto) : xstrdup(resto);
    const char *caminho = barra ? barra : "/";
    char *host = host_port; char *porta = tls ? "443" : "80";
    char *dois = strrchr(host_port, ':');
    if (dois) { *dois = 0; porta = dois + 1; }

    struct addrinfo hints, *res = NULL;
    memset(&hints, 0, sizeof hints);
    hints.ai_family = AF_UNSPEC; hints.ai_socktype = SOCK_STREAM;
    if (getaddrinfo(host, porta, &hints, &res) != 0 || !res) die(linha, "nao consegui resolver o endereco do site");
    int fd = -1;
    for (struct addrinfo *ai = res; ai; ai = ai->ai_next) {
        fd = socket(ai->ai_family, ai->ai_socktype, ai->ai_protocol);
        if (fd < 0) continue;
        struct timeval tv = { 20, 0 };
        setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof tv);
        setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof tv);
        if (connect(fd, ai->ai_addr, ai->ai_addrlen) == 0) break;
        close(fd); fd = -1;
    }
    freeaddrinfo(res);
    if (fd < 0) die(linha, "nao consegui conectar ao site");

    SSL_CTX *ctx = NULL; SSL *ssl = NULL;
    if (tls) {
        ctx = SSL_CTX_new(TLS_client_method());
        SSL_CTX_set_default_verify_paths(ctx);
        ssl = SSL_new(ctx);
        SSL_set_fd(ssl, fd);
        SSL_set_tlsext_host_name(ssl, host);
        if (SSL_connect(ssl) != 1) { close(fd); die(linha, "falha na conexao segura (TLS)"); }
        if (SSL_get_verify_result(ssl) != X509_V_OK) { SSL_free(ssl); SSL_CTX_free(ctx); close(fd); die(linha, "certificado do site nao confiavel"); }
    }

    SB req; sb_init(&req);
    sb_add(&req, metodo); sb_addc(&req, ' '); sb_add(&req, caminho);
    sb_add(&req, " HTTP/1.1\r\nHost: "); sb_add(&req, host);
    sb_add(&req, "\r\nUser-Agent: Propria/7.0\r\nConnection: close\r\n");
    if (cab_extra) sb_add(&req, cab_extra);
    if (corpo) { char cl[64]; snprintf(cl, sizeof cl, "Content-Length: %zu\r\n", strlen(corpo)); sb_add(&req, cl); }
    sb_add(&req, "\r\n");
    if (corpo) sb_add(&req, corpo);
    const char *dados = req.buf; size_t falta = req.n;
    while (falta > 0) {
        int w = ssl ? SSL_write(ssl, dados, (int)falta) : (int)send(fd, dados, falta, 0);
        if (w <= 0) break;
        dados += w; falta -= w;
    }
    SB resp; sb_init(&resp);
    http_ler_tudo(fd, ssl, &resp);
    if (ssl) { SSL_shutdown(ssl); SSL_free(ssl); SSL_CTX_free(ctx); }
    close(fd);

    // separa cabecalhos do corpo
    char *sep = strstr(resp.buf, "\r\n\r\n");
    size_t off = sep ? (size_t)(sep - resp.buf) + 4 : 0;
    if (!sep) { sep = strstr(resp.buf, "\n\n"); off = sep ? (size_t)(sep - resp.buf) + 2 : 0; }
    char *cab = xstrndup(resp.buf, off ? off - 4 : 0);
    long status = 0;
    sscanf(resp.buf, "HTTP/%*s %ld", &status);
    char *corpo_txt = xstrndup(resp.buf + off, resp.n > off ? resp.n - off : 0);

    // corpo em pedacos (chunked)
    char *enc = http_cabecalho(cab, "Transfer-Encoding");
    if (enc && strstr(enc, "chunked")) {
        SB dec; sb_init(&dec);
        const char *p = corpo_txt;
        while (1) {
            char *fim;
            long tam = strtol(p, &fim, 16);
            if (fim == p || tam <= 0) break;
            const char *ini = strstr(fim, "\r\n");
            if (!ini) break;
            ini += 2;
            sb_addn(&dec, ini, tam);
            p = ini + tam;
            if (p[0] == '\r') p += 2; else if (p[0] == '\n') p += 1;
        }
        corpo_txt = dec.buf;
    } else {
        char *cl = http_cabecalho(cab, "Content-Length");
        if (cl) { long tam = strtol(cl, NULL, 10); if (tam >= 0 && (size_t)tam < strlen(corpo_txt)) corpo_txt[tam] = 0; }
    }

    // segue redirecionamentos (ate 5)
    if (status >= 300 && status < 400 && redir > 0) {
        char *loc = http_cabecalho(cab, "Location");
        if (loc) {
            char *nova;
            if (strncmp(loc, "http", 4) == 0) nova = loc;
            else if (loc[0] == '/') {
                SB u; sb_init(&u);
                sb_add(&u, tls ? "https://" : "http://"); sb_add(&u, host);
                if ((tls && strcmp(porta, "443") != 0) || (!tls && strcmp(porta, "80") != 0)) { sb_addc(&u, ':'); sb_add(&u, porta); }
                sb_add(&u, loc);
                nova = u.buf;
            } else nova = loc;
            return http_pedir(metodo, nova, cab_extra, corpo, linha, redir - 1);
        }
    }
    HttpResp r; r.status = status; r.corpo = corpo_txt; r.cabecalhos = cab;
    return r;
}

// transforma o bloco de cabecalhos cru num dicionario (chaves em minusculas;
// cabecalhos repetidos, como Set-Cookie, sao juntados com quebra de linha)
static Valor http_cabecalhos_dict(const char *cab) {
    Valor d = v_dicio();
    const char *p = cab;
    while (*p) {
        const char *fim = strstr(p, "\r\n");
        if (!fim) fim = p + strlen(p);
        if (fim == p) break;
        const char *dois = memchr(p, ':', fim - p);
        if (dois) {
            char *nome = xstrndup(p, dois - p);
            for (char *q = nome; *q; q++) if (*q >= 'A' && *q <= 'Z') *q += 32;
            const char *v = dois + 1;
            while (*v == ' ' || *v == '\t') v++;
            char *val = xstrndup(v, fim - v);
            int i = dicio_find(d, nome);
            if (i >= 0) {
                SB sb; sb_init(&sb); sb_add(&sb, d.dicio->vals[i].s); sb_addc(&sb, '\n'); sb_add(&sb, val);
                Valor nv = v_str(sb.buf); dicio_set(d, nome, nv); valor_decref(nv);
                valor_decref(v_str(val));
            } else {
                Valor nv = v_str(val); dicio_set(d, nome, nv); valor_decref(nv);
                // nv e val sao o mesmo texto: a referencia agora e do dicionario
            }
            valor_decref(v_str(nome));
        }
        if (!*fim) break;
        p = fim + 2;
    }
    return d;
}

// ---------- avaliacao ----------
static Valor avaliar(No *no, Env *env);
static int executar(No *bloco, Env *env);
static Valor retorno_valor;
static int prof_chamadas = 0;

static char *rodar_comando(const char *cmd, int linha) {
    if (getenv("PROPRIA_PERMITIR_SISTEMA") && strcmp(getenv("PROPRIA_PERMITIR_SISTEMA"), "0") == 0)
        die(linha, "sistema() desativado nesta execucao (PROPRIA_PERMITIR_SISTEMA=0)");
    FILE *p = popen(cmd, "r");
    if (!p) die(linha, "falha ao rodar comando");
    SB sb; sb_init(&sb);
    char buf[4096]; size_t r;
    while ((r = fread(buf, 1, sizeof buf, p)) > 0) sb_addn(&sb, buf, r);
    pclose(p);
    while (sb.n > 0 && sb.buf[sb.n - 1] == '\n') sb.buf[--sb.n] = 0;
    str_definir_tam(sb.buf, (int)sb.n);
    return sb.buf;
}

// ---------- GUI (v9.x: primitivas graficas via Xlib, so no motor C) ----------
// v9.0: janela/rotulo/botao/mostrar/fechar. v9.1: campo, lista,
// mudar_texto, valor, temporizador, janelas multiplas. v9.2: posicao.
// A linguagem comanda, o motor desenha (desenho do Python com Tk).
// janela() devolve um id inteiro (handle) que indexa o registro abaixo;
// os elementos (rotulo/botao/campo/lista) devolvem um id global unico
// (v9.1), usado por valor(), mudar_texto(), ao_enviar() e
// adicionar_item(). Como as funcoes da Propria nao sao valores de
// primeira classe neste motor (vivem na tabela global por nome), os
// retornos de chamada sao o NOME da funcao: texto ("minha_funcao") ou
// o identificador puro (minha_funcao), que o avaliador converte para
// texto na chamada.
static Valor chamar(const char *nome, Valor *args, int nargs, int linha);

#define GUI_MAX_JANELAS 32
#define GUI_MAX_WIDGETS 128
typedef struct {
    int tipo;              // 1 = rotulo, 2 = botao, 3 = campo, 4 = lista, 5 = imagem, 6 = area de clique (v9.5), 7 = cartao (v9.8), 8 = barra_progresso (v9.8), 9 = caixa (v9.14), 10 = gradiente (v9.14), 11 = caixa_arredondada (v9.14)
    int id;                // id global do elemento (v9.1)
    Window xwin;           // elemento filho: janela filha; rotulo: 0 (desenha no pai)
    int x, y, larg, alt;   // geometria; rotulo: posicao e tamanho do texto
    char *texto;           // rotulo/botao: texto; campo: conteudo (str_alloc)
    char *callback;        // botao: clique; campo: Enter (ao_enviar); lista: selecao (str_alloc) ou NULL
    // v9.18 (5.5): o campo env_cb saiu - era gravado no registro
    // e NUNCA lido: chamar() constroi o ambiente da funcao a
    // partir do defenv dela, nao do ambiente do registro. Quem
    // um dia quiser closures de verdade marca o defenv, nao
    // pendura o Env corrente do registro (que morre com a
    // funcao registradora: use-after-free latente).
    XImage *ximg;          // imagem (tipo 5): pixels ja escalados; o XImage e dono do buffer (malloc de verdade, liberado por XDestroyImage)
    // v9.16 (alfa, plano B): img_forma=1 -> a janela-filha da
    // imagem foi RECORTADA pela mascara XShape (a>=128) e os
    // pixels do ximg guardam a cor CRUA; img_forma=0 -> o
    // caminho opaco de sempre via ximg (imagem sem alfa, ou
    // fallback com mistura quando nao ha extensao SHAPE).
    // A forma mora no servidor (copiada na chamada) e morre
    // com a janela: nada a liberar no gui_destruir.
    int img_forma;
    char **itens;          // lista: textos dos itens (str_alloc cada um)
    int n_itens, cap_itens;
    int selecionado;       // lista: indice selecionado ou -1
    int rolagem;           // lista: primeiro item visivel (v9.9: rolagem com a roda do mouse + barra de rolagem desenhada)
    unsigned long cor_fundo, cor_borda; // cartao (tipo 7) e barra (tipo 8) - v9.8
    int valor_pct;         // barra_progresso (tipo 8): 0..100 - v9.8
    // v9.14 (Luna): cores/estado por elemento. cor_texto vale
    // para rotulo_cor/botao_cor; cor_fundo2 e o fim do gradiente;
    // bg*/bg2* guardam o RGB das duas pontas (o degrade e feito
    // por linhas no visual TrueColor); raio e da caixa_arredon-
    // dada; hover/pressionado sao alimentados por Enter/Leave e
    // ButtonPress/Release de botao_cor e area_clique.
    unsigned long cor_texto, cor_fundo2;
    int tem_cor_fundo, tem_cor_texto, tem_cor_borda;
    int bg_r, bg_g, bg_b, bg2_r, bg2_g, bg2_b;
    int raio, hover, pressionado;
    char hex_texto[32];
    // v9.17 (build134, M3): texto da DICA (balao de legenda)
    // do elemento, via builtin dica(elemento, texto);
    // str_alloc ou NULL = sem dica. Texto vazio limpa.
    char *dica;
} GuiWidget;
typedef struct {
    int ativa, mostrada, fechar_pedido;
    Window xwin;
    // v9.17 (build134, M1): o fundo REAL da janela (o pixel
    // com que janela() a criou) e o tamanho dela - o buffer
    // de gui_desenhar_rotulos se pre-preenche com este fundo
    // para a imagem final ser exatamente a de antes.
    unsigned long fundo;
    int larg, alt;
    char *titulo;          // str_alloc
    GuiWidget widgets[GUI_MAX_WIDGETS];
    int n_widgets;
} GuiJanela;
static Display *gui_dpy = NULL;
static XFontStruct *gui_fonte = NULL;
static XftFont *gui_xft_fonte = NULL;    // v9.4: fonte Xft (NULL = fallback core)
static XftFont *gui_xft_fallback = NULL; // v9.4: fonte CJK p/ glifos fora da principal
static XftColor gui_xft_cor;             // cor de texto do Xft (acompanha o tema)
static int gui_xft_cor_ok = 0;
static char gui_tema_texto[32] = "#e8f1f5";  // hex atual do texto (para o Xft)
static GC gui_gc = NULL;
static Atom gui_wm_delete = None;
static unsigned long gui_cor_fundo, gui_cor_texto, gui_cor_botao, gui_cor_borda;
static unsigned long gui_cor_destaque;   // v9.13: contorno do item selecionado (lista)
// v9.13 (build126, Frente 1): COLAR nos campos de texto. O
// motor nunca implementou colar - o dono nao conseguiu colar
// um prompt no campo da conversa da IA. O desenho e o do
// protocolo X11 de selecoes, dentro do proprio motor (so ele
// ve as teclas/cliques do campo e e dono do conteudo):
// Ctrl+V ou Shift+Insert pede a CLIPBOARD; o clique do MEIO
// num campo pede a PRIMARY; a resposta chega como
// SelectionNotify no laco de eventos e o texto e anexado ao
// fim do campo (o campo nao tem posicao de cursor - anexar
// ao fim e o mesmo contrato de digitar). Quebras de linha e
// controles viram espaco (campo e de UMA linha); o pedaco
// colado e limitado a 8000 bytes uteis.
static Atom gui_at_clipboard = None, gui_at_utf8 = None, gui_at_prop_colar = None;
static GuiWidget *gui_colar_alvo = NULL;   // campo esperando a resposta da selecao
static Atom gui_colar_sel = None;          // selecao pedida (CLIPBOARD ou PRIMARY)
static int gui_colar_utf8 = 1;             // 1 = pedimos UTF8_STRING; 0 = STRING (Latin-1)
static int gui_fundo_r = 30, gui_fundo_g = 58, gui_fundo_b = 76; // RGB do fundo p/ alpha blending de PNG (v9.8; padrao = fundo oceano #1e3a4c)
static GuiJanela gui_janelas[GUI_MAX_JANELAS];
static int gui_n_janelas = 0;
// v9.9 (build119): botao do mouse do ULTIMO clique despachado
// (1 = esquerdo, 2 = meio, 3 = direito - os numeros do X11).
// O despacho de ButtonPress grava aqui ANTES de chamar o
// callback, e o builtin clique_botao() expoe o valor ao
// programa: e assim que a sessao distingue o clique DIREITO
// (relogio -> Data e Hora; icone USB -> remover com seguranca)
// do esquerdo, sem mudar o contrato de 1 argumento dos
// callbacks de clique.
static int gui_ultimo_botao = 1;
// v9.10 (build125): o ultimo evento de ponteiro numa
// area_clique - coordenadas RELATIVAS a janela da area (e
// assim que o app mapeia o clique/arrasto para o que desenhou
// por baixo dela) e o tipo do evento (1 = pressionar,
// 2 = arrastar, 3 = soltar; 0 = nenhum ainda). O despacho
// grava os tres ANTES de chamar o callback da area, e os
// builtins clique_x()/clique_y()/clique_tipo() expoem ao
// programa, sem mudar o contrato de 1 argumento do callback.
// gui_arr_* e a ancora do estrangulamento do arrastar: um
// MotionNotify so vira callback quando o ponteiro andou
// ~3 px desde o ultimo despachado (arrastar gera dezenas de
// eventos por segundo; o app so precisa da trajetoria grossa
// e da posicao final, que o soltar sempre entrega).
static int gui_ultimo_x = 0, gui_ultimo_y = 0, gui_ultimo_tipo = 0;
static int gui_arr_x = -9999, gui_arr_y = -9999;
static int gui_prox_id = 1;              // proximo id global de elemento
static GuiWidget *gui_foco = NULL;       // campo com o foco de teclado
// v9.17 (build134, M2): cursores da sessao, criados UMA vez
// no gui_abrir: mao (elementos clicaveis) e texto (campo).
static Cursor gui_cursor_mao = None, gui_cursor_texto = None;
// v9.17 (build134, M3): estado do BALAO DE LEGENDA (dica).
// gui_dica_alvo = elemento sob o ponteiro que TEM dica;
// gui_dica_desde = instante (gui_agora_ms) do Enter; o laco
// mostra o balao 600 ms depois se o alvo continuar valido.
// A janela do balao nasce preguicosamente e e reutilizada.
static GuiWidget *gui_dica_alvo = NULL;
static long gui_dica_desde = 0;
static int gui_dica_x = 0, gui_dica_y = 0;   // ponteiro no Enter (raiz)
static int gui_dica_visivel = 0;
static Window gui_dica_win = None;
static void gui_dica_esconder(void);
static void gui_dica_mostrar(void);
static void gui_dica_desenhar(void);
// v9.17 (build134, M4): rede de seguranca dos callbacks de
// evento (definida junto do gui_disparar_timer).
static void gui_chamar_seguro(GuiWidget *w, Valor *arg, int linha);
// Temporizadores do temporizador(): disparam dentro do laco do mostrar().
#define GUI_MAX_TIMERS 8
// v9.18 (2.16): teto de itens por lista, no mesmo espirito dos
// demais guardas (janelas 32, widgets 128, timers 8, fds 64) -
// era o unico recurso grafico que crescia sem limite.
#define GUI_MAX_ITENS 10000
typedef struct {
    int ativo;
    long intervalo, proximo;   // milissegundos (CLOCK_MONOTONIC)
    char *callback;            // nome da funcao (str_alloc)
    int janela_idx;            // v9.6: indice da janela aberta na hora do
                               // registro (-1 = sem janela); fechar essa
                               // janela cancela o temporizador.
} GuiTimer;
static GuiTimer gui_timers[GUI_MAX_TIMERS];
static int gui_n_timers = 0;
static long gui_agora_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000L + ts.tv_nsec / 1000000L;
}

static unsigned long gui_cor(const char *nome, unsigned long padrao) {
    Colormap cm = DefaultColormap(gui_dpy, DefaultScreen(gui_dpy));
    XColor c;
    if (XParseColor(gui_dpy, cm, nome, &c) && XAllocColor(gui_dpy, cm, &c)) return c.pixel;
    return padrao;
}
// v9.14 (Luna): utilitarios de cor do porte. O degrade precisa
// do RGB numerico das pontas (nao basta o pixel alocado), e em
// visual TrueColor o pixel e montado direto das mascaras.
static int gui_clamp255(int v) { return v < 0 ? 0 : (v > 255 ? 255 : v); }
static int gui_parse_hex(const char *s, int *r, int *g, int *b) {
    if (!s || s[0] != '#' || strlen(s) < 7) return 0;
    unsigned int rv = 0, gv = 0, bv = 0;
    if (sscanf(s + 1, "%2x%2x%2x", &rv, &gv, &bv) != 3) return 0;
    *r = (int)rv; *g = (int)gv; *b = (int)bv;
    return 1;
}
static unsigned long gui_pixel_rgb(Visual *vis, int r, int g, int b);  // definida na secao de imagens (v9.8)
static void gui_desenhar_gradiente(Drawable d, int x, int y, int w, int h,
                                   int r1, int g1, int b1,
                                   int r2, int g2, int b2,
                                   unsigned long fallback) {
    if (w <= 0 || h <= 0) return;
    Visual *vis = DefaultVisual(gui_dpy, DefaultScreen(gui_dpy));
    if (vis->class == TrueColor && h > 1) {
        for (int row = 0; row < h; row++) {
            int cr = gui_clamp255(r1 + (r2 - r1) * row / (h - 1));
            int cg = gui_clamp255(g1 + (g2 - g1) * row / (h - 1));
            int cb = gui_clamp255(b1 + (b2 - b1) * row / (h - 1));
            XSetForeground(gui_dpy, gui_gc, gui_pixel_rgb(vis, cr, cg, cb));
            XDrawLine(gui_dpy, d, gui_gc, x, y + row, x + w - 1, y + row);
        }
    } else {
        XSetForeground(gui_dpy, gui_gc, fallback);
        XFillRectangle(gui_dpy, d, gui_gc, x, y, w, h);
    }
}
static char *gui_latin1(const char *s);
static void gui_xft_recor(void) {
    // (Re)aloca a cor de texto do Xft a partir do hex atual do tema.
    int tela = DefaultScreen(gui_dpy);
    Visual *vis = DefaultVisual(gui_dpy, tela);
    Colormap cm = DefaultColormap(gui_dpy, tela);
    if (gui_xft_cor_ok) XftColorFree(gui_dpy, vis, cm, &gui_xft_cor);
    gui_xft_cor_ok = XftColorAllocName(gui_dpy, vis, cm, gui_tema_texto, &gui_xft_cor);
}
// v9.14 (build129): erros X NAO podem matar o processo. O
// handler padrao da Xlib encerra o app em qualquer erro -
// inclusive um BadWindow benigno: uma janela que some entre
// a leitura do _NET_CLIENT_LIST e a do titulo dela (corrida
// real quando os slots da barra Luna consultam as janelas a
// cada tique e um painel se fecha no mesmo instante - foi
// assim que a sessao grafica morreu no aceite da build129).
// Com o handler proprio, o erro e so contado e a chamada
// que falhou devolve o seu status (as leituras conferem o
// retorno). O erro de E/S (o servidor X morreu) continua
// fatal pelo handler de IO padrao, como deve ser.
static int gui_erros_x = 0;
static int gui_x_erro(Display *d, XErrorEvent *e) {
    (void)d; (void)e;
    gui_erros_x++;
    return 0;
}
static void gui_abrir(int linha) {
    if (gui_dpy) return;
    gui_dpy = XOpenDisplay(NULL);
    if (!gui_dpy) die(linha, "nao consegui abrir a tela grafica (X11): verifique a variavel DISPLAY");
    XSetErrorHandler(gui_x_erro);
    // v9.4: Xft primeiro (texto UTF-8 antialiased via fontconfig);
    // se a fonte Xft nao abrir, a fonte core segue como fallback.
    gui_xft_fonte = XftFontOpenName(gui_dpy, DefaultScreen(gui_dpy), "DejaVu Sans:size=11");
    if (!gui_xft_fonte) gui_xft_fonte = XftFontOpenName(gui_dpy, DefaultScreen(gui_dpy), "sans:size=11");
    if (gui_xft_fonte) {
        gui_xft_recor();
        // Fallback por glifo: a DejaVu nao tem CJK; os caracteres que
        // faltarem nela sao desenhados com a Noto CJK (ver gui_texto).
        gui_xft_fallback = XftFontOpenName(gui_dpy, DefaultScreen(gui_dpy), "Noto Sans CJK JP:size=11");
        if (!gui_xft_fallback) gui_xft_fallback = XftFontOpenName(gui_dpy, DefaultScreen(gui_dpy), "Noto Sans JP:size=11");
        if (gui_xft_fallback == gui_xft_fonte) gui_xft_fallback = NULL;
    }
    gui_fonte = XLoadQueryFont(gui_dpy, "fixed");
    if (!gui_fonte) gui_fonte = XLoadQueryFont(gui_dpy, "9x15");
    if (!gui_fonte && !gui_xft_fonte) die(linha, "nenhuma fonte encontrada (Xft nem core fixed/9x15)");
    gui_gc = XCreateGC(gui_dpy, DefaultRootWindow(gui_dpy), 0, NULL);
    // v9.17 (build134, M2): os cursores nascem UMA vez aqui;
    // cada elemento clicavel recebe o seu na criacao.
    gui_cursor_mao = XCreateFontCursor(gui_dpy, XC_hand2);
    gui_cursor_texto = XCreateFontCursor(gui_dpy, XC_xterm);
    if (gui_fonte) XSetFont(gui_dpy, gui_gc, gui_fonte->fid);
    gui_wm_delete = XInternAtom(gui_dpy, "WM_DELETE_WINDOW", False);
    gui_at_clipboard = XInternAtom(gui_dpy, "CLIPBOARD", False);
    gui_at_utf8 = XInternAtom(gui_dpy, "UTF8_STRING", False);
    gui_at_prop_colar = XInternAtom(gui_dpy, "PROPRIA_COLAR", False);
    gui_cor_destaque = gui_cor("#e95420", WhitePixel(gui_dpy, DefaultScreen(gui_dpy)));
    gui_cor_fundo = gui_cor("#1e3a4c", BlackPixel(gui_dpy, DefaultScreen(gui_dpy)));
    gui_cor_texto = gui_cor("#e8f1f5", WhitePixel(gui_dpy, DefaultScreen(gui_dpy)));
    gui_cor_botao = gui_cor("#2f5d75", BlackPixel(gui_dpy, DefaultScreen(gui_dpy)));
    gui_cor_borda = gui_cor("#9fc4d4", WhitePixel(gui_dpy, DefaultScreen(gui_dpy)));
}
static int gui_ascent(void) { return gui_xft_fonte ? gui_xft_fonte->ascent : gui_fonte->ascent; }
static int gui_descent(void) { return gui_xft_fonte ? gui_xft_fonte->descent : gui_fonte->descent; }
// Desenha texto UTF-8 em (x, ybase): Xft quando disponivel (cor de
// texto do tema), senao o caminho core em Latin-1 de antes da v9.4.
// O chamador ja ajustou o foreground do GC para o caminho core.
static unsigned int gui_utf8_cp(const unsigned char *p, int *len) {
    if (*p < 0x80) { *len = 1; return *p; }
    if ((*p & 0xE0) == 0xC0) { *len = 2; return *p & 0x1F; }
    if ((*p & 0xF0) == 0xE0) { *len = 3; return *p & 0x0F; }
    if ((*p & 0xF8) == 0xF0) { *len = 4; return *p & 0x07; }
    *len = 1; return '?';
}
static XftFont *gui_fonte_de(unsigned int cp) {
    if (XftCharExists(gui_dpy, gui_xft_fonte, cp)) return gui_xft_fonte;
    if (gui_xft_fallback && XftCharExists(gui_dpy, gui_xft_fallback, cp)) return gui_xft_fallback;
    return gui_xft_fonte;
}
static int gui_larg_trecho(XftFont *f, const char *s, int n) {
    XGlyphInfo ext;
    XftTextExtentsUtf8(gui_dpy, f, (const FcChar8 *)s, n, &ext);
    return ext.xOff;
}
static void gui_texto_hex(Drawable d, int x, int ybase, const char *utf8, const char *hex_cor) {
    if (gui_xft_fonte && gui_xft_cor_ok) {
        int tela = DefaultScreen(gui_dpy);
        Visual *vis = DefaultVisual(gui_dpy, tela);
        Colormap cm = DefaultColormap(gui_dpy, tela);
        XftColor cor_tmp;
        XftColor *cor_usar = &gui_xft_cor;
        int alocou_tmp = 0;
        if (hex_cor && hex_cor[0] && XftColorAllocName(gui_dpy, vis, cm, hex_cor, &cor_tmp)) {
            cor_usar = &cor_tmp;
            alocou_tmp = 1;
        }
        XftDraw *xd = XftDrawCreate(gui_dpy, d, vis, cm);
        if (xd) {
            // Desenha em trechos de mesma fonte (principal ou CJK).
            const unsigned char *p = (const unsigned char *)utf8;
            int cx = x;
            while (*p) {
                int len; unsigned int cp0 = gui_utf8_cp(p, &len);
                // completa o codepoint para a decisao de glifo
                unsigned int cp = cp0;
                for (int k = 1; k < len && p[k]; k++) cp = (cp << 6) | (p[k] & 0x3F);
                XftFont *f = gui_fonte_de(cp);
                const unsigned char *ini = p;
                p += len;
                while (*p) {
                    int l2; unsigned int c2 = gui_utf8_cp(p, &l2);
                    unsigned int cpd = c2;
                    for (int k = 1; k < l2 && p[k]; k++) cpd = (cpd << 6) | (p[k] & 0x3F);
                    if (gui_fonte_de(cpd) != f) break;
                    p += l2;
                }
                int n = (int)(p - ini);
                XftDrawStringUtf8(xd, cor_usar, f, cx, ybase, (const FcChar8 *)ini, n);
                cx += gui_larg_trecho(f, (const char *)ini, n);
            }
            XftDrawDestroy(xd);
            if (alocou_tmp) XftColorFree(gui_dpy, vis, cm, &cor_tmp);
            return;
        }
        if (alocou_tmp) XftColorFree(gui_dpy, vis, cm, &cor_tmp);
    }
    char *l1 = gui_latin1(utf8);
    XDrawString(gui_dpy, d, gui_gc, x, ybase, l1, (int)strlen(l1));
    valor_decref(v_str(l1));
}
static void gui_texto(Drawable d, int x, int ybase, const char *utf8) {
    gui_texto_hex(d, x, ybase, utf8, NULL);
}
// Os textos da Propria sao UTF-8; o desenho basico do X11 (fontes core)
// trabalha em Latin-1. Converte: o que cabe em Latin-1 vai direto (cobre
// os acentos do portugues), o resto vira '?'. Resultado com str_alloc.
static char *gui_latin1(const char *s) {
    SB sb; sb_init(&sb);
    const unsigned char *p = (const unsigned char *)s;
    while (*p) {
        unsigned int cp; int len;
        if (*p < 0x80) { cp = *p; len = 1; }
        else if ((*p & 0xE0) == 0xC0) { cp = *p & 0x1F; len = 2; }
        else if ((*p & 0xF0) == 0xE0) { cp = *p & 0x0F; len = 3; }
        else if ((*p & 0xF8) == 0xF0) { cp = *p & 0x07; len = 4; }
        else { cp = '?'; len = 1; }
        for (int k = 1; k < len; k++) {
            if ((p[k] & 0xC0) != 0x80) { cp = '?'; len = k; break; }
            cp = (cp << 6) | (p[k] & 0x3F);
        }
        sb_addc(&sb, cp < 0x100 ? (char)cp : '?');
        p += len;
    }
    return sb.buf;
}
static int gui_larg_texto(const char *texto) {
    if (gui_xft_fonte) {
        const unsigned char *p = (const unsigned char *)texto;
        int total = 0;
        while (*p) {
            int len; unsigned int cp = gui_utf8_cp(p, &len);
            for (int k = 1; k < len && p[k]; k++) cp = (cp << 6) | (p[k] & 0x3F);
            XftFont *f = gui_fonte_de(cp);
            const unsigned char *ini = p;
            p += len;
            while (*p) {
                int l2; unsigned int c2 = gui_utf8_cp(p, &l2);
                unsigned int cpd = c2;
                for (int k = 1; k < l2 && p[k]; k++) cpd = (cpd << 6) | (p[k] & 0x3F);
                if (gui_fonte_de(cpd) != f) break;
                p += l2;
            }
            total += gui_larg_trecho(f, (const char *)ini, (int)(p - ini));
        }
        return total;
    }
    char *l1 = gui_latin1(texto);
    int w = XTextWidth(gui_fonte, l1, (int)strlen(l1));
    valor_decref(v_str(l1));
    return w;
}
static GuiJanela *gui_pegar(Valor v, int linha, const char *quem) {
    if (v.t != V_INT || v.i < 1 || v.i > gui_n_janelas || !gui_janelas[v.i - 1].ativa) {
        char b[128]; snprintf(b, sizeof b, "%s(): janela invalida ou ja fechada", quem);
        die(linha, b);
    }
    return &gui_janelas[v.i - 1];
}
// Acha um elemento pelo id global; se dono != NULL, devolve tambem a
// janela dona do elemento.
static GuiWidget *gui_pegar_widget(Valor v, int linha, const char *quem, GuiJanela **dono) {
    if (v.t == V_INT) {
        for (int i = 0; i < gui_n_janelas; i++) {
            GuiJanela *j = &gui_janelas[i];
            if (!j->ativa) continue;
            for (int k = 0; k < j->n_widgets; k++)
                if (j->widgets[k].id == (int)v.i) {
                    if (dono) *dono = j;
                    return &j->widgets[k];
                }
        }
    }
    char b[128]; snprintf(b, sizeof b, "%s(): elemento invalido ou de janela ja fechada", quem);
    die(linha, b);
    return NULL;
}
// v9.8 (porte Fluent): retangulos de cantos arredondados - a
// assinatura visual dos cartoes e da barra de progresso.
static void gui_fill_round_rect(Drawable d, int x, int y, int w, int h, int r) {
    if (r < 1 || w < 2 * r || h < 2 * r) { XFillRectangle(gui_dpy, d, gui_gc, x, y, w, h); return; }
    int dia = r * 2;
    XFillRectangle(gui_dpy, d, gui_gc, x + r, y, w - dia, h);
    XFillRectangle(gui_dpy, d, gui_gc, x, y + r, w, h - dia);
    XFillArc(gui_dpy, d, gui_gc, x, y, dia, dia, 90 * 64, 90 * 64);
    XFillArc(gui_dpy, d, gui_gc, x + w - dia - 1, y, dia, dia, 0, 90 * 64);
    XFillArc(gui_dpy, d, gui_gc, x, y + h - dia - 1, dia, dia, 180 * 64, 90 * 64);
    XFillArc(gui_dpy, d, gui_gc, x + w - dia - 1, y + h - dia - 1, dia, dia, 270 * 64, 90 * 64);
}
static void gui_draw_round_rect(Drawable d, int x, int y, int w, int h, int r) {
    if (r < 1 || w < 2 * r || h < 2 * r) { XDrawRectangle(gui_dpy, d, gui_gc, x, y, w - 1, h - 1); return; }
    int dia = r * 2;
    XDrawLine(gui_dpy, d, gui_gc, x + r, y, x + w - r - 1, y);
    XDrawLine(gui_dpy, d, gui_gc, x + r, y + h - 1, x + w - r - 1, y + h - 1);
    XDrawLine(gui_dpy, d, gui_gc, x, y + r, x, y + h - r - 1);
    XDrawLine(gui_dpy, d, gui_gc, x + w - 1, y + r, x + w - 1, y + h - r - 1);
    XDrawArc(gui_dpy, d, gui_gc, x, y, dia, dia, 90 * 64, 90 * 64);
    XDrawArc(gui_dpy, d, gui_gc, x + w - dia - 1, y, dia, dia, 0, 90 * 64);
    XDrawArc(gui_dpy, d, gui_gc, x, y + h - dia - 1, dia, dia, 180 * 64, 90 * 64);
    XDrawArc(gui_dpy, d, gui_gc, x + w - dia - 1, y + h - dia - 1, dia, dia, 270 * 64, 90 * 64);
}
static void gui_desenhar_barra(Drawable d, GuiWidget *w) {
    XSetForeground(gui_dpy, gui_gc, gui_cor_botao);
    gui_fill_round_rect(d, w->x, w->y, w->larg, w->alt, 4);
    int pct = w->valor_pct; if (pct < 0) pct = 0; if (pct > 100) pct = 100;
    int pw = (w->larg * pct) / 100;
    if (pw > 2) {
        XSetForeground(gui_dpy, gui_gc, w->cor_fundo ? w->cor_fundo : gui_cor_borda);
        gui_fill_round_rect(d, w->x, w->y, pw, w->alt, 4);
    }
    XSetForeground(gui_dpy, gui_gc, gui_cor_borda);
    gui_draw_round_rect(d, w->x, w->y, w->larg, w->alt, 4);
}
static void gui_desenhar_rotulos(GuiJanela *j) {
    // v9.17 (build134, M1): BUFFER DUPLO - a camada inteira
    // (decoracoes 7-11, realce da area 6, rotulos 1) e
    // renderizada num PIXMAP do tamanho da janela e mostrada
    // com UM XCopyArea no fim. Antes cada pedaco ia direto
    // para a janela e o usuario via os estados intermediarios
    // (o PISCAR do relogio da barra a cada segundo e do hover
    // sob carga de CPU). O pixmap nasce pre-preenchido com o
    // FUNDO da janela (j->fundo, o pixel da criacao): a
    // imagem final e exatamente a de antes, so que atomica.
    // Se o pixmap falhar, desenha direto na janela (o caminho
    // antigo) - degradado, nunca quebrado.
    int larg = j->larg, alt = j->alt;
    if (larg <= 0 || alt <= 0) {
        Window raiz; int gx, gy; unsigned int gl = 0, ga = 0, gb, gp;
        if (XGetGeometry(gui_dpy, j->xwin, &raiz, &gx, &gy, &gl, &ga, &gb, &gp) && gl && ga) { larg = (int)gl; alt = (int)ga; }
    }
    Pixmap pm = (larg > 0 && alt > 0)
        ? XCreatePixmap(gui_dpy, j->xwin, (unsigned)larg, (unsigned)alt,
                        (unsigned)DefaultDepth(gui_dpy, DefaultScreen(gui_dpy)))
        : None;
    Drawable alvo = pm ? (Drawable)pm : j->xwin;
    if (pm) {
        XSetForeground(gui_dpy, gui_gc, j->fundo);
        XFillRectangle(gui_dpy, alvo, gui_gc, 0, 0, larg, alt);
    }
    // 1) Fundos atras dos rotulos: cartoes (7) e barras (8) da
    // v9.8; caixa (9), gradiente (10), caixa_arredondada (11) e
    // o realce hover das areas de clique (6) da v9.14 (Luna).
    for (int i = 0; i < j->n_widgets; i++) {
        GuiWidget *w = &j->widgets[i];
        if (w->tipo == 7) {
            XSetForeground(gui_dpy, gui_gc, w->cor_fundo);
            gui_fill_round_rect(alvo, w->x, w->y, w->larg, w->alt, 8);
            XSetForeground(gui_dpy, gui_gc, w->cor_borda);
            gui_draw_round_rect(alvo, w->x, w->y, w->larg, w->alt, 8);
        } else if (w->tipo == 8) {
            gui_desenhar_barra(alvo, w);
        } else if (w->tipo == 9) {
            XSetForeground(gui_dpy, gui_gc, w->cor_fundo);
            XFillRectangle(gui_dpy, alvo, gui_gc, w->x, w->y, w->larg, w->alt);
        } else if (w->tipo == 10) {
            gui_desenhar_gradiente(alvo, w->x, w->y, w->larg, w->alt,
                                   w->bg_r, w->bg_g, w->bg_b,
                                   w->bg2_r, w->bg2_g, w->bg2_b, w->cor_fundo);
        } else if (w->tipo == 11) {
            XSetForeground(gui_dpy, gui_gc, w->cor_fundo);
            gui_fill_round_rect(alvo, w->x, w->y, w->larg, w->alt, w->raio);
            if (w->tem_cor_borda) {
                XSetForeground(gui_dpy, gui_gc, w->cor_borda);
                gui_draw_round_rect(alvo, w->x, w->y, w->larg, w->alt, w->raio);
            }
        } else if (w->tipo == 6 && (w->hover || w->pressionado) && w->tem_cor_fundo) {
            XSetForeground(gui_dpy, gui_gc, w->cor_fundo);
            gui_fill_round_rect(alvo, w->x, w->y, w->larg, w->alt, 6);
            XSetForeground(gui_dpy, gui_gc, w->tem_cor_borda ? w->cor_borda : gui_cor_borda);
            gui_draw_round_rect(alvo, w->x, w->y, w->larg, w->alt, 6);
        }
    }
    // 2) Rotulos (tipo 1) - v9.14: rotulo_cor usa a cor propria.
    for (int i = 0; i < j->n_widgets; i++) {
        GuiWidget *w = &j->widgets[i];
        if (w->tipo != 1) continue;
        XSetForeground(gui_dpy, gui_gc, w->tem_cor_texto ? w->cor_texto : gui_cor_texto);
        gui_texto_hex(alvo, w->x, w->y + gui_ascent(), w->texto,
                      w->tem_cor_texto ? w->hex_texto : NULL);
    }

    if (pm) {
        XCopyArea(gui_dpy, pm, j->xwin, gui_gc, 0, 0, (unsigned)larg, (unsigned)alt, 0, 0);
        XFreePixmap(gui_dpy, pm);
    }
}

static void gui_desenhar_botao(GuiWidget *w) {
    // v9.17 (build134, M1): BUFFER DUPLO - desenha num pixmap
    // do tamanho do elemento e mostra com UM XCopyArea (sem
    // o pisca de limpar-e-desenhar direto na janela). O Xft
    // (gui_texto/gui_texto_hex) cria o XftDraw a partir do
    // Drawable recebido e funciona igual sobre o pixmap.
    Pixmap pm = (w->larg > 0 && w->alt > 0)
        ? XCreatePixmap(gui_dpy, w->xwin, (unsigned)w->larg, (unsigned)w->alt,
                        (unsigned)DefaultDepth(gui_dpy, DefaultScreen(gui_dpy)))
        : None;
    Drawable d = pm ? (Drawable)pm : w->xwin;
    if (pm) {
        XSetForeground(gui_dpy, gui_gc, w->tem_cor_fundo ? w->cor_fundo : gui_cor_botao);
        XFillRectangle(gui_dpy, d, gui_gc, 0, 0, w->larg, w->alt);
    }
    if (w->tem_cor_fundo) {
        // v9.14 (Luna): botao_cor - degrade vertical a partir da
        // cor de fundo propria, brilho no hover, afundado quando
        // pressionado, borda arredondada e texto na cor propria.
        Visual *vis = DefaultVisual(gui_dpy, DefaultScreen(gui_dpy));
        int boost = w->pressionado ? -18 : (w->hover ? 22 : 0);
        int r_top = w->bg_r + boost + (w->pressionado ? -8 : 26);
        int g_top = w->bg_g + boost + (w->pressionado ? -8 : 26);
        int b_top = w->bg_b + boost + (w->pressionado ? -8 : 26);
        int r_bot = w->bg_r + boost + (w->pressionado ? 14 : -18);
        int g_bot = w->bg_g + boost + (w->pressionado ? 14 : -18);
        int b_bot = w->bg_b + boost + (w->pressionado ? 14 : -18);
        gui_desenhar_gradiente(d, 0, 0, w->larg, w->alt,
                               r_top, g_top, b_top, r_bot, g_bot, b_bot,
                               w->cor_fundo);
        if (vis->class == TrueColor) {
            unsigned long borda = w->hover
                ? gui_pixel_rgb(vis, 248, 184, 78)
                : gui_pixel_rgb(vis, gui_clamp255(w->bg_r - 35), gui_clamp255(w->bg_g - 35), gui_clamp255(w->bg_b - 35));
            XSetForeground(gui_dpy, gui_gc, borda);
            gui_draw_round_rect(d, 0, 0, w->larg, w->alt, 5);
            XSetForeground(gui_dpy, gui_gc, gui_pixel_rgb(vis, gui_clamp255(w->bg_r + 48), gui_clamp255(w->bg_g + 48), gui_clamp255(w->bg_b + 48)));
            if (w->larg > 8) XDrawLine(gui_dpy, d, gui_gc, 4, 1, w->larg - 5, 1);
        } else {
            XSetForeground(gui_dpy, gui_gc, gui_cor_borda);
            XDrawRectangle(gui_dpy, d, gui_gc, 0, 0, w->larg - 1, w->alt - 1);
        }
        int tw2 = gui_larg_texto(w->texto);
        int tx2 = (w->larg - tw2) / 2 + (w->pressionado ? 1 : 0); if (tx2 < 2) tx2 = 2;
        int ty2 = (w->alt - (gui_ascent() + gui_descent())) / 2 + gui_ascent() + (w->pressionado ? 1 : 0);
        XSetForeground(gui_dpy, gui_gc, w->tem_cor_texto ? w->cor_texto : gui_cor_texto);
        gui_texto_hex(d, tx2, ty2, w->texto, w->tem_cor_texto ? w->hex_texto : NULL);
        if (pm) {
            XCopyArea(gui_dpy, pm, w->xwin, gui_gc, 0, 0, (unsigned)w->larg, (unsigned)w->alt, 0, 0);
            XFreePixmap(gui_dpy, pm);
        }
        return;
    }
    XSetForeground(gui_dpy, gui_gc, gui_cor_botao);
    XFillRectangle(gui_dpy, d, gui_gc, 0, 0, w->larg, w->alt);
    XSetForeground(gui_dpy, gui_gc, gui_cor_borda);
    XDrawRectangle(gui_dpy, d, gui_gc, 0, 0, w->larg - 1, w->alt - 1);
    int tw = gui_larg_texto(w->texto);
    int tx = (w->larg - tw) / 2; if (tx < 2) tx = 2;
    int ty = (w->alt - (gui_ascent() + gui_descent())) / 2 + gui_ascent();
    XSetForeground(gui_dpy, gui_gc, gui_cor_texto);
    gui_texto(d, tx, ty, w->texto);

    if (pm) {
        XCopyArea(gui_dpy, pm, w->xwin, gui_gc, 0, 0, (unsigned)w->larg, (unsigned)w->alt, 0, 0);
        XFreePixmap(gui_dpy, pm);
    }
}

static int gui_linha_alt(void) { return gui_ascent() + gui_descent() + 6; }
static void gui_desenhar_campo(GuiWidget *w) {
    // v9.17 (build134, M1): BUFFER DUPLO - desenha num pixmap
    // do tamanho do elemento e mostra com UM XCopyArea (sem
    // o pisca de limpar-e-desenhar direto na janela). O Xft
    // (gui_texto/gui_texto_hex) cria o XftDraw a partir do
    // Drawable recebido e funciona igual sobre o pixmap.
    Pixmap pm = (w->larg > 0 && w->alt > 0)
        ? XCreatePixmap(gui_dpy, w->xwin, (unsigned)w->larg, (unsigned)w->alt,
                        (unsigned)DefaultDepth(gui_dpy, DefaultScreen(gui_dpy)))
        : None;
    Drawable d = pm ? (Drawable)pm : w->xwin;
    if (pm) {
        XSetForeground(gui_dpy, gui_gc, gui_cor_botao);
        XFillRectangle(gui_dpy, d, gui_gc, 0, 0, w->larg, w->alt);
    }
    int focado = (gui_foco == w);
    XSetForeground(gui_dpy, gui_gc, gui_cor_botao);
    XFillRectangle(gui_dpy, d, gui_gc, 0, 0, w->larg, w->alt);
    XSetForeground(gui_dpy, gui_gc, focado ? gui_cor_texto : gui_cor_borda);
    XDrawRectangle(gui_dpy, d, gui_gc, 0, 0, w->larg - 1, w->alt - 1);
    if (focado) XDrawRectangle(gui_dpy, d, gui_gc, 1, 1, w->larg - 3, w->alt - 3);
    int ty = (w->alt - (gui_ascent() + gui_descent())) / 2 + gui_ascent();
    XSetForeground(gui_dpy, gui_gc, gui_cor_texto);
    gui_texto(d, 6, ty, w->texto);
    if (focado) {   // cursor de texto no fim do conteudo
        int cx = 7 + gui_larg_texto(w->texto);
        if (cx < w->larg - 3) XDrawLine(gui_dpy, d, gui_gc, cx, 5, cx, w->alt - 6);
    }

    if (pm) {
        XCopyArea(gui_dpy, pm, w->xwin, gui_gc, 0, 0, (unsigned)w->larg, (unsigned)w->alt, 0, 0);
        XFreePixmap(gui_dpy, pm);
    }
}

// v9.15 (build133, F4): devolve uma copia (str_alloc) do texto
// truncada para caber em larg_max px MEDIDOS (gui_larg_texto, a
// mesma medicao do desenho), com reticencias no fim, ou NULL se
// o texto ja cabe inteiro. O corte anda por codepoints UTF-8
// inteiros - nunca parte uma sequencia no meio. Quem chama
// libera a copia com valor_decref(v_str(...)).
static char *gui_truncar_larg(const char *texto, int larg_max) {
    if (!texto) return NULL;
    if (gui_larg_texto(texto) <= larg_max) return NULL;
    const char *el = "\xE2\x80\xA6";   // "..." U+2026
    // v9.15 (fechamento, blindagem da ressalva latente do
    // F4-revisao §1.6): NULL tem UM sentido so ("ja cabe").
    // Se nao cabe e larg_max nao comporta nem as reticencias
    // (inclui larg_max <= 0, hoje inalcancavel pela trava de
    // 40 px de lista()), devolve copia VAZIA - o chamador
    // desenha "" em vez do texto integral, que seria o
    // contrario do pretendido.
    if (larg_max < gui_larg_texto(el)) return str_alloc(0);
    int alvo = larg_max - gui_larg_texto(el);
    if (alvo < 0) alvo = 0;
    int melhor = 0;
    const unsigned char *p = (const unsigned char *)texto;
    while (*p) {
        int len = (*p < 0x80) ? 1 : ((*p & 0xE0) == 0xC0) ? 2 : ((*p & 0xF0) == 0xE0) ? 3 : ((*p & 0xF8) == 0xF0) ? 4 : 1;
        int resta = (int)strlen(texto) - (int)(p - (const unsigned char *)texto);
        if (len > resta) len = resta;   // sequencia truncada no fim do texto
        char *trecho = xstrndup(texto, (size_t)((p - (const unsigned char *)texto) + len));
        int cabe = gui_larg_texto(trecho) <= alvo;
        valor_decref(v_str(trecho));
        if (!cabe) break;
        melhor = (int)((p - (const unsigned char *)texto) + len);
        p += len;
    }
    char *out = str_alloc((size_t)melhor + 3);
    memcpy(out, texto, (size_t)melhor);
    memcpy(out + melhor, el, 3);
    return out;
}
static void gui_desenhar_lista(GuiWidget *w) {
    // v9.17 (build134, M1): BUFFER DUPLO - desenha num pixmap
    // do tamanho do elemento e mostra com UM XCopyArea (sem
    // o pisca de limpar-e-desenhar direto na janela). O Xft
    // (gui_texto/gui_texto_hex) cria o XftDraw a partir do
    // Drawable recebido e funciona igual sobre o pixmap.
    Pixmap pm = (w->larg > 0 && w->alt > 0)
        ? XCreatePixmap(gui_dpy, w->xwin, (unsigned)w->larg, (unsigned)w->alt,
                        (unsigned)DefaultDepth(gui_dpy, DefaultScreen(gui_dpy)))
        : None;
    Drawable d = pm ? (Drawable)pm : w->xwin;
    if (pm) {
        XSetForeground(gui_dpy, gui_gc, gui_cor_fundo);
        XFillRectangle(gui_dpy, d, gui_gc, 0, 0, w->larg, w->alt);
    }
    // v9.9 (build119, adendo do dono): ROLAGEM de verdade - a
    // lista mostra a janela [rolagem, rolagem+vis) dos itens e,
    // quando ha mais itens do que cabem, desenha a BARRA DE
    // ROLAGEM na borda direita (trilho + polegar proporcional,
    // o visual classico tipo XP). A roda do mouse rola (o
    // despacho esta em gui_despachar); o clique continua
    // selecionando pelo indice real (rolagem + linha).
    int fh = gui_linha_alt();
    XSetForeground(gui_dpy, gui_gc, gui_cor_fundo);
    XFillRectangle(gui_dpy, d, gui_gc, 0, 0, w->larg, w->alt);
    int vis = w->alt / fh; if (vis < 1) vis = 1;
    int maxrol = w->n_itens - vis; if (maxrol < 0) maxrol = 0;
    if (w->rolagem > maxrol) w->rolagem = maxrol;
    if (w->rolagem < 0) w->rolagem = 0;
    int tem_barra = w->n_itens > vis;
    int larg_util = tem_barra ? w->larg - 15 : w->larg;
    for (int i = 0; i < vis; i++) {
        int idx = w->rolagem + i;
        if (idx >= w->n_itens) break;
        if (idx == w->selecionado) {
            XSetForeground(gui_dpy, gui_gc, gui_cor_botao);
            XFillRectangle(gui_dpy, d, gui_gc, 1, i * fh + 1, larg_util - 2, fh - 1);
            // v9.13 (build126, Frente 9): o selecionado CIRCULADO
            // - o preenchimento sozinho era sutil demais e o
            // dono nao via o que estava escolhido; agora a
            // linha ganha um contorno de 2 px na cor de
            // destaque por cima do preenchimento.
            XSetForeground(gui_dpy, gui_gc, gui_cor_destaque);
            XDrawRectangle(gui_dpy, d, gui_gc, 1, i * fh + 1, larg_util - 3, fh - 2);
            XDrawRectangle(gui_dpy, d, gui_gc, 2, i * fh + 2, larg_util - 5, fh - 4);
        }
        XSetForeground(gui_dpy, gui_gc, gui_cor_texto);
        // v9.15 (F4): o texto DESENHADO respeita a faixa util
        // (x=6 ate larg_util-6): item longo e truncado com
        // reticencias em vez de atravessar a barra de rolagem
        // e a borda. O item guardado (w->itens[idx]) nao muda.
        {
            char *vis = gui_truncar_larg(w->itens[idx], larg_util - 12);
            gui_texto(d, 6, i * fh + 3 + gui_ascent(), vis ? vis : w->itens[idx]);
            if (vis) valor_decref(v_str(vis));
        }
    }
    if (tem_barra) {
        int bx = w->larg - 13;
        XSetForeground(gui_dpy, gui_gc, gui_cor_borda);
        XFillRectangle(gui_dpy, d, gui_gc, bx, 1, 11, w->alt - 2);
        int polegar = (w->alt * vis) / w->n_itens; if (polegar < 18) polegar = 18;
        if (polegar > w->alt - 2) polegar = w->alt - 2;
        int py = 1;
        if (maxrol > 0) py = 1 + ((w->alt - 2 - polegar) * w->rolagem) / maxrol;
        XSetForeground(gui_dpy, gui_gc, gui_cor_botao);
        XFillRectangle(gui_dpy, d, gui_gc, bx + 1, py, 9, polegar);
    }
    XSetForeground(gui_dpy, gui_gc, gui_cor_borda);
    XDrawRectangle(gui_dpy, d, gui_gc, 0, 0, w->larg - 1, w->alt - 1);

    if (pm) {
        XCopyArea(gui_dpy, pm, w->xwin, gui_gc, 0, 0, (unsigned)w->larg, (unsigned)w->alt, 0, 0);
        XFreePixmap(gui_dpy, pm);
    }
}

// ---------- imagem (v9.3): PNG/JPEG -> RGBA -> apresentacao ----------
// v9.15 (alfa): os decodificadores devolvem RGBA RETO (nao
// premultiplicado), 4 bytes por pixel; a composicao contra o
// fundo real acontece so na apresentacao (ver imagem()).
// v9.16: a apresentacao e a mascara XShape (plano B) ou o
// XPutImage de sempre - ver o comentario na imagem().
// Os buffers de pixels sao malloc/free DE VERDADE (nao sao textos da
// Propria): o buffer decodificado e liberado logo apos a escala, e o
// buffer escalado passa a ser do XImage (XDestroyImage o libera no
// gui_destruir). Todo caminho de erro libera o que alocou.
struct GuiJpegErro { struct jpeg_error_mgr pub; jmp_buf jb; };
static void gui_jpeg_sair(j_common_ptr cinfo) {
    struct GuiJpegErro *e = (struct GuiJpegErro *)cinfo->err;
    longjmp(e->jb, 1);
}
static int gui_png_decod(FILE *f, unsigned char **out, int *ow, int *oh) {
    png_structp png = png_create_read_struct(PNG_LIBPNG_VER_STRING, NULL, NULL, NULL);
    if (!png) return 0;
    png_infop info = png_create_info_struct(png);
    if (!info) { png_destroy_read_struct(&png, NULL, NULL); return 0; }
    unsigned char *buf = NULL;
    png_bytep *linhas = NULL;
    if (setjmp(png_jmpbuf(png))) {
        free(buf); free(linhas);
        png_destroy_read_struct(&png, &info, NULL);
        return 0;
    }
    png_init_io(png, f);
    png_read_info(png, info);
    png_uint_32 w = 0, h = 0;
    int prof = 0, cor = 0;
    png_get_IHDR(png, info, &w, &h, &prof, &cor, NULL, NULL, NULL);
    if (w == 0 || h == 0 || w > 20000 || h > 20000) longjmp(png_jmpbuf(png), 1);
    png_set_expand(png);
    png_set_strip_16(png);
    // v9.8 (porte Fluent): mantem o canal alfa (preenche 0xff onde
    // o PNG nao tem). v9.15 (alfa, F4-revisao §4.2.1): NAO mistura
    // mais nada aqui - o buffer de saida e RGBA cru, 4 bytes/px,
    // com o alfa intacto; misturar na carga, contra o fundo solido
    // do tema, era o defeito da F1 (quadrado solido atras do icone
    // sobre qualquer fundo que nao fosse aquela cor exata).
    png_set_gray_to_rgb(png);
    png_set_add_alpha(png, 0xff, PNG_FILLER_AFTER);
    png_read_update_info(png, info);
    if (png_get_rowbytes(png, info) < w * 4) longjmp(png_jmpbuf(png), 1);
    buf = malloc((size_t)w * h * 4);
    linhas = malloc(sizeof(png_bytep) * h);
    if (!buf || !linhas) longjmp(png_jmpbuf(png), 1);
    for (png_uint_32 y = 0; y < h; y++) {
        png_bytep linha = png_malloc(png, png_get_rowbytes(png, info));
        png_read_row(png, linha, NULL);
        memcpy(buf + (size_t)y * w * 4, linha, (size_t)w * 4);
        png_free(png, linha);
    }
    free(linhas);
    png_destroy_read_struct(&png, &info, NULL);
    *out = buf; *ow = (int)w; *oh = (int)h;
    return 1;
}
static int gui_jpeg_decod(FILE *f, unsigned char **out, int *ow, int *oh) {
    struct jpeg_decompress_struct cinfo;
    struct GuiJpegErro err;
    unsigned char *buf = NULL;
    cinfo.err = jpeg_std_error(&err.pub);
    err.pub.error_exit = gui_jpeg_sair;
    if (setjmp(err.jb)) {
        free(buf);
        jpeg_destroy_decompress(&cinfo);
        return 0;
    }
    jpeg_create_decompress(&cinfo);
    jpeg_stdio_src(&cinfo, f);
    jpeg_read_header(&cinfo, TRUE);
    cinfo.out_color_space = JCS_RGB;
    jpeg_start_decompress(&cinfo);
    int w = (int)cinfo.output_width, h = (int)cinfo.output_height;
    if (w <= 0 || h <= 0 || w > 20000 || h > 20000 || cinfo.output_components != 3)
        longjmp(err.jb, 1);
    // v9.15 (alfa): mesmo formato de saida do PNG - RGBA com
    // a=255 em todo pixel (JPEG nao tem alfa; opaco por
    // definicao, sai bit a bit igual ao de hoje).
    buf = malloc((size_t)w * h * 4);
    if (!buf) longjmp(err.jb, 1);
    {
        unsigned char *linha_rgb = malloc((size_t)w * 3);
        if (!linha_rgb) longjmp(err.jb, 1);
        while (cinfo.output_scanline < cinfo.output_height) {
            JSAMPROW linha = linha_rgb;
            unsigned int y = cinfo.output_scanline;
            jpeg_read_scanlines(&cinfo, &linha, 1);
            for (int x = 0; x < w; x++) {
                buf[((size_t)y * w + x) * 4 + 0] = linha_rgb[x * 3 + 0];
                buf[((size_t)y * w + x) * 4 + 1] = linha_rgb[x * 3 + 1];
                buf[((size_t)y * w + x) * 4 + 2] = linha_rgb[x * 3 + 2];
                buf[((size_t)y * w + x) * 4 + 3] = 255;
            }
        }
        free(linha_rgb);
    }
    jpeg_finish_decompress(&cinfo);
    jpeg_destroy_decompress(&cinfo);
    *out = buf; *ow = w; *oh = h;
    return 1;
}
// Le o arquivo (PNG ou JPEG, pela assinatura) e devolve RGBA
// reto cru (4 bytes/px; o nome historico ficou - quem consome
// e so a imagem(), que propaga o 4o byte na escala).
static int gui_carregar_rgb(const char *caminho, unsigned char **out, int *ow, int *oh) {
    FILE *f = fopen(caminho, "rb");
    if (!f) return 0;
    unsigned char magic[8];
    size_t lidos = fread(magic, 1, 8, f);
    rewind(f);
    int ok = 0;
    if (lidos >= 4 && magic[0] == 0x89 && magic[1] == 'P' && magic[2] == 'N' && magic[3] == 'G')
        ok = gui_png_decod(f, out, ow, oh);
    else if (lidos >= 2 && magic[0] == 0xFF && magic[1] == 0xD8)
        ok = gui_jpeg_decod(f, out, ow, oh);
    fclose(f);
    return ok;
}
static unsigned long gui_pixel_rgb(Visual *vis, int r, int g, int b) {
    unsigned long masc[3] = { vis->red_mask, vis->green_mask, vis->blue_mask };
    int comp[3] = { r, g, b };
    unsigned long px = 0;
    for (int k = 0; k < 3; k++) {
        unsigned long m = masc[k];
        if (!m) continue;
        int desl = 0; while (desl < 24 && ((m >> desl) & 1) == 0) desl++;
        unsigned long maxv = m >> desl;
        px |= ((unsigned long)comp[k] * maxv / 255) << desl;
    }
    return px;
}
// v9.16 (alfa, plano B): a extensao SHAPE esta disponivel
// neste servidor? Consultado uma vez e guardado - o conjunto
// de extensoes nao muda no meio da sessao.
static int gui_shape_ok = -1;
static int gui_shape_disponivel(void) {
    if (gui_shape_ok < 0) {
        int ev = 0, err = 0;
        gui_shape_ok = XShapeQueryExtension(gui_dpy, &ev, &err) ? 1 : 0;
    }
    return gui_shape_ok;
}
static void gui_desenhar_imagem(GuiWidget *w) {
    // Um desenho so para os dois caminhos do tipo 5: XPutImage
    // do ximg ja escalado. No plano B (img_forma=1) os pixels
    // guardam a cor CRUA e quem recorta os cantos transpa-
    // rentes e a mascara XShape da janela-filha (aplicada na
    // imagem()): fora da mascara a janela nao existe e
    // aparece o que esta de fato atras - sem compositor.
    if (!w->ximg) return;
    XPutImage(gui_dpy, w->xwin, gui_gc, w->ximg, 0, 0, 0, 0, w->larg, w->alt);
}

// Acrescenta um item a lista; fica com a referencia de texto (str_alloc).
static void gui_lista_add(GuiWidget *w, char *texto, int linha) {
    if (w->n_itens >= GUI_MAX_ITENS) { valor_decref(v_str(texto)); die(linha, "lista(): limite de itens atingido"); }
    if (w->n_itens == w->cap_itens) {
        w->cap_itens = w->cap_itens ? w->cap_itens * 2 : 8;
        w->itens = xrealloc(w->itens, sizeof(char *) * w->cap_itens);
    }
    w->itens[w->n_itens++] = texto;
}
static void gui_focar(GuiWidget *w) {
    GuiWidget *antigo = gui_foco;
    gui_foco = w;
    if (antigo && antigo != w) gui_desenhar_campo(antigo);
    if (w) {
        XSetInputFocus(gui_dpy, w->xwin, RevertToParent, CurrentTime);
        gui_desenhar_campo(w);
    }
    XFlush(gui_dpy);
}
// v9.13: pede uma selecao (CLIPBOARD ou PRIMARY) ao dono dela,
// em nome do campo alvo. A resposta volta como SelectionNotify
// para a janela do campo (a janela requisitante) e o laco a
// entrega a gui_receber_colar(). Pedimos UTF8_STRING primeiro;
// se o dono nao tiver esse formato, a resposta vem com
// property == None e tentamos STRING (Latin-1).
static void gui_pedir_colar(GuiWidget *w, Atom selecao, int utf8) {
    if (!w || !w->xwin) return;
    gui_colar_alvo = w;
    gui_colar_sel = selecao;
    gui_colar_utf8 = utf8;
    XConvertSelection(gui_dpy, selecao, utf8 ? gui_at_utf8 : XA_STRING,
                      gui_at_prop_colar, w->xwin, CurrentTime);
    XFlush(gui_dpy);
}

// v9.13: anexa o pedaco colado ao fim do campo, saneado para
// um campo de UMA linha: quebras de linha, tab e demais
// controles viram espaco; no caminho Latin-1 (STRING), os
// bytes altos viram UTF-8 como na digitacao. Teto de 8000
// bytes uteis por colagem, sem cortar uma sequencia UTF-8
// no meio (a cauda parcial e descartada).
static void gui_colar_anexar(GuiWidget *w, const unsigned char *dados, long n, int latin1) {
    SB sb; sb_init(&sb);
    sb_addn(&sb, w->texto, strlen(w->texto));
    long uteis = 0;
    for (long i = 0; i < n && uteis < 8000; i++) {
        unsigned char c = dados[i];
        if (c < 0x20 || c == 0x7f) { sb_addn(&sb, " ", 1); uteis++; continue; }
        if (latin1) {
            if (c < 0x80) { sb_addn(&sb, (const char *)&c, 1); uteis++; }
            else {
                char add[2] = { (char)(0xC0 | (c >> 6)), (char)(0x80 | (c & 0x3F)) };
                sb_addn(&sb, add, 2); uteis += 2;
            }
            continue;
        }
        // UTF-8: copia a sequencia inteira (1-4 bytes), se
        // ela couber no teto e existir nos dados.
        int tam = (c < 0x80) ? 1 : (c & 0xE0) == 0xC0 ? 2 : (c & 0xF0) == 0xE0 ? 3 : (c & 0xF8) == 0xF0 ? 4 : 1;
        if (i + tam > n || uteis + tam > 8000) break;
        sb_addn(&sb, (const char *)(dados + i), tam);
        uteis += tam;
        i += tam - 1;
    }
    valor_decref(v_str(w->texto));
    w->texto = sb.buf;
    gui_desenhar_campo(w);
    XFlush(gui_dpy);
}

// v9.13: a resposta do pedido de colar (SelectionNotify).
static void gui_receber_colar(XSelectionEvent *sev) {
    GuiWidget *w = gui_colar_alvo;
    if (!w) return;
    if (sev->property == None) {
        // O dono nao tem a selecao ou nao no formato pedido:
        // UTF8 falhou -> tenta STRING uma vez; STRING falhou
        // -> desiste em silencio (nada a colar).
        if (gui_colar_utf8) { gui_pedir_colar(w, gui_colar_sel, 0); return; }
        gui_colar_alvo = NULL;
        return;
    }
    Atom tipo = None; int formato = 0;
    unsigned long n = 0, resto = 0; unsigned char *dados = NULL;
    long r = XGetWindowProperty(gui_dpy, sev->requestor, sev->property, 0, 65536, True,
                                AnyPropertyType, &tipo, &formato, &n, &resto, &dados);
    gui_colar_alvo = NULL;
    if (r == Success && dados && formato == 8 && n > 0)
        gui_colar_anexar(w, dados, (long)n, tipo == XA_STRING);
    if (dados) XFree(dados);
}

// Tecla dentro de um campo focado: Enter dispara ao_enviar; Backspace
// apaga o ultimo caractere (UTF-8); os demais caracteres Latin-1 do
// XLookupString sao anexados convertidos para UTF-8.
static void gui_tecla(GuiWidget *w, XKeyEvent *ev, int linha) {
    char buf[32]; KeySym ks = 0;
    int n = XLookupString(ev, buf, (int)sizeof buf - 1, &ks, NULL);
    // v9.13 (build126, Frente 1): COLAR - Ctrl+V (e Ctrl+Shift+V)
    // pede a CLIPBOARD; Shift+Insert tambem. O texto chega
    // depois, pelo SelectionNotify (gui_receber_colar).
    if (((ev->state & ControlMask) && (ks == XK_v || ks == XK_V)) ||
        (ks == XK_Insert && (ev->state & ShiftMask))) {
        gui_pedir_colar(w, gui_at_clipboard, 1);
        return;
    }
    if (ks == XK_Return || ks == XK_KP_Enter) {
        gui_chamar_seguro(w, NULL, linha);   // v9.17 (M4): Enter do campo com rede
        return;
    }
    if (ks == XK_BackSpace) {
        size_t len = strlen(w->texto);
        if (len) {
            size_t k = len - 1;
            while (k > 0 && (w->texto[k] & 0xC0) == 0x80) k--;
            char *novo = xstrndup(w->texto, k);
            valor_decref(v_str(w->texto));
            w->texto = novo;
            gui_desenhar_campo(w);
            XFlush(gui_dpy);
        }
        return;
    }
    if (ks == XK_Delete) return;   // sem posicao de cursor no passo 2
    int mudou = 0;
    for (int i = 0; i < n; i++) {
        unsigned char c = (unsigned char)buf[i];
        if (c < 0x20 || c == 0x7f) continue;
        char add[3]; int alen;
        if (c < 0x80) { add[0] = (char)c; alen = 1; }
        else { add[0] = (char)(0xC0 | (c >> 6)); add[1] = (char)(0x80 | (c & 0x3F)); alen = 2; }
        SB sb; sb_init(&sb);
        sb_addn(&sb, w->texto, strlen(w->texto));
        sb_addn(&sb, add, alen);
        valor_decref(v_str(w->texto));
        w->texto = sb.buf;
        mudou = 1;
    }
    if (mudou) { gui_desenhar_campo(w); XFlush(gui_dpy); }
}
static void gui_destruir(GuiJanela *j) {
    // v9.6: fechar a janela cancela os temporizadores registrados
    // durante ela (vinculo feito no temporizador()).
    {
        int idx = (int)(j - gui_janelas);
        for (int i = 0; i < gui_n_timers; i++)
            if (gui_timers[i].janela_idx == idx) {
                gui_timers[i].ativo = 0;
                // v9.18 (2.15): cancelar tambem LIBERA o callback,
                // como o destrutor ja fazia com os widgets abaixo.
                if (gui_timers[i].callback) { valor_decref(v_str(gui_timers[i].callback)); gui_timers[i].callback = NULL; }
            }
    }
    if (gui_foco) {
        for (int i = 0; i < j->n_widgets; i++)
            if (&j->widgets[i] == gui_foco) { gui_foco = NULL; break; }
    }
    if (gui_colar_alvo) {
        for (int i = 0; i < j->n_widgets; i++)
            if (&j->widgets[i] == gui_colar_alvo) { gui_colar_alvo = NULL; break; }
    }
    // v9.17 (build134, M3): se o alvo da dica mora nesta
    // janela, o balao some junto (nada de alvo pendurado).
    if (gui_dica_alvo) {
        for (int i = 0; i < j->n_widgets; i++)
            if (&j->widgets[i] == gui_dica_alvo) { gui_dica_esconder(); break; }
    }
    if (j->xwin) XDestroyWindow(gui_dpy, j->xwin);
    XFlush(gui_dpy);
    for (int i = 0; i < j->n_widgets; i++) {
        GuiWidget *w = &j->widgets[i];
        if (w->ximg) { XDestroyImage(w->ximg); w->ximg = NULL; }
        // v9.16: a mascara XShape (img_forma) mora no servidor
        // e morre com a janela-filha, destruida acima com a
        // mae - nada a liberar aqui.
        if (w->texto) valor_decref(v_str(w->texto));
        if (w->callback) valor_decref(v_str(w->callback));
        if (w->dica) valor_decref(v_str(w->dica));   // v9.17 (M3)
        for (int k = 0; k < w->n_itens; k++) valor_decref(v_str(w->itens[k]));
        free(w->itens);
    }
    valor_decref(v_str(j->titulo));
    j->ativa = 0; j->mostrada = 0; j->fechar_pedido = 0; j->xwin = 0; j->n_widgets = 0;
}
static void gui_fechar(Valor v, int linha) {
    GuiJanela *j = gui_pegar(v, linha, "fechar");
    if (j->mostrada) { j->fechar_pedido = 1; return; }  // o laco do mostrar destroi
    gui_destruir(j);
}
static GuiJanela *gui_janela_de(Window xw) {
    for (int i = 0; i < gui_n_janelas; i++)
        if (gui_janelas[i].ativa && gui_janelas[i].xwin == xw) return &gui_janelas[i];
    return NULL;
}
static GuiJanela *gui_dono_por_xwin(Window xw) {
    for (int i = 0; i < gui_n_janelas; i++) {
        GuiJanela *j = &gui_janelas[i];
        if (!j->ativa) continue;
        for (int k = 0; k < j->n_widgets; k++)
            if (j->widgets[k].xwin && j->widgets[k].xwin == xw) return j;
    }
    return NULL;
}
static GuiWidget *gui_widget_por_xwin(Window xw) {
    for (int i = 0; i < gui_n_janelas; i++) {
        GuiJanela *j = &gui_janelas[i];
        if (!j->ativa) continue;
        for (int k = 0; k < j->n_widgets; k++)
            if (j->widgets[k].xwin && j->widgets[k].xwin == xw) return &j->widgets[k];
    }
    return NULL;
}
static int gui_alguma_aberta(void) {
    for (int i = 0; i < gui_n_janelas; i++)
        if (gui_janelas[i].ativa && gui_janelas[i].mostrada) return 1;
    return 0;
}
static void gui_processar_fechamentos(void) {
    for (int i = 0; i < gui_n_janelas; i++) {
        GuiJanela *j = &gui_janelas[i];
        if (j->ativa && j->fechar_pedido) {
            j->fechar_pedido = 0;
            gui_destruir(j);
        }
    }
}
// ---------- v9.17 (build134, M3): o BALAO DE LEGENDA ----------
// O balao e uma janela filha da RAIZ com override_redirect
// (nenhum gerenciador a decora nem a move), fundo amarelo
// claro classico (#ffffe1), borda de 1 px e texto escuro.
// Ele nasce PRONTO: o conteudo e desenhado ANTES do
// XMapRaised, ainda com a janela desmapeada - sem flicker.
// Vale para os tipos com janela propria (2, 3, 4, 5, 6);
// o rotulo (tipo 1) guarda a dica mas nao dispara o balao.
static void gui_dica_esconder(void) {
    if (gui_dica_visivel && gui_dica_win) XUnmapWindow(gui_dpy, gui_dica_win);
    gui_dica_visivel = 0;
    gui_dica_alvo = NULL;
}
static void gui_dica_desenhar(void) {
    if (!gui_dica_win || !gui_dica_alvo || !gui_dica_alvo->dica) return;
    int larg = gui_larg_texto(gui_dica_alvo->dica) + 12;
    int alt = gui_ascent() + gui_descent() + 8;
    XSetForeground(gui_dpy, gui_gc, gui_cor("#ffffe1", WhitePixel(gui_dpy, DefaultScreen(gui_dpy))));
    XFillRectangle(gui_dpy, gui_dica_win, gui_gc, 0, 0, larg, alt);
    XSetForeground(gui_dpy, gui_gc, gui_cor_borda);
    XDrawRectangle(gui_dpy, gui_dica_win, gui_gc, 0, 0, larg - 1, alt - 1);
    XSetForeground(gui_dpy, gui_gc, gui_cor("#202020", BlackPixel(gui_dpy, DefaultScreen(gui_dpy))));
    gui_texto_hex(gui_dica_win, 6, 4 + gui_ascent(), gui_dica_alvo->dica, "#202020");
}
static void gui_dica_mostrar(void) {
    if (!gui_dica_alvo || !gui_dica_alvo->dica) { gui_dica_alvo = NULL; return; }
    int tela = DefaultScreen(gui_dpy);
    int larg = gui_larg_texto(gui_dica_alvo->dica) + 12;
    int alt = gui_ascent() + gui_descent() + 8;
    int x = gui_dica_x + 12, y = gui_dica_y + 18;
    // Aparado para caber na tela inteira.
    if (x + larg > DisplayWidth(gui_dpy, tela)) x = DisplayWidth(gui_dpy, tela) - larg - 2;
    if (y + alt > DisplayHeight(gui_dpy, tela)) y = DisplayHeight(gui_dpy, tela) - alt - 2;
    if (x < 0) x = 0;
    if (y < 0) y = 0;
    if (!gui_dica_win) {
        XSetWindowAttributes at;
        memset(&at, 0, sizeof at);
        at.override_redirect = True;
        at.background_pixel = gui_cor("#ffffe1", WhitePixel(gui_dpy, tela));
        at.border_pixel = gui_cor_borda;
        at.event_mask = ExposureMask;
        gui_dica_win = XCreateWindow(gui_dpy, RootWindow(gui_dpy, tela), x, y,
                                     (unsigned)larg, (unsigned)alt, 1,
                                     CopyFromParent, InputOutput, CopyFromParent,
                                     CWOverrideRedirect | CWBackPixel | CWBorderPixel | CWEventMask, &at);
        if (!gui_dica_win) { gui_dica_alvo = NULL; return; }
    } else {
        XMoveResizeWindow(gui_dpy, gui_dica_win, x, y, (unsigned)larg, (unsigned)alt);
    }
    gui_dica_desenhar();          // desenha ANTES de mapear: nasce pronto
    XMapRaised(gui_dpy, gui_dica_win);
    gui_dica_visivel = 1;
    XFlush(gui_dpy);
}

static void gui_despachar(XEvent *ev, int linha) {
    if (ev->type == Expose && gui_dica_win && ev->xexpose.window == gui_dica_win) {
        if (ev->xexpose.count == 0) gui_dica_desenhar();
        return;
    }
    if (ev->type == Expose && ev->xexpose.count == 0) {
        GuiJanela *j = gui_janela_de(ev->xexpose.window);
        if (j) { gui_desenhar_rotulos(j); return; }
        GuiWidget *w = gui_widget_por_xwin(ev->xexpose.window);
        if (!w) return;
        if (w->tipo == 2) gui_desenhar_botao(w);
        else if (w->tipo == 3) gui_desenhar_campo(w);
        else if (w->tipo == 4) gui_desenhar_lista(w);
        else if (w->tipo == 5) gui_desenhar_imagem(w);
    } else if (ev->type == EnterNotify || ev->type == LeaveNotify) {
        // v9.14 (Luna): hover de botao_cor e de area_clique com
        // cor_hover. Enter/Leave so mudam o ESTADO visual -
        // nenhum callback da linguagem e chamado por passar o
        // mouse (o contrato de clique segue pressionar/soltar/
        // arrastar, como a build128 provou).
        GuiWidget *w = gui_widget_por_xwin(ev->xcrossing.window);
        if (!w) return;
        // v9.17 (build134, M3): a maquina da DICA - no Enter de
        // elemento COM dica, registra alvo + instante +
        // posicao do ponteiro (o laco mostra o balao 600 ms
        // depois); no Leave do alvo, o balao some.
        if (ev->type == EnterNotify) {
            if (w->dica) {
                if (gui_dica_alvo != w) {
                    gui_dica_esconder();
                    gui_dica_alvo = w;
                    gui_dica_desde = gui_agora_ms();
                    gui_dica_x = ev->xcrossing.x_root;
                    gui_dica_y = ev->xcrossing.y_root;
                }
            } else if (gui_dica_alvo == w) {
                gui_dica_esconder();
            }
        } else {
            if (gui_dica_alvo == w) gui_dica_esconder();
        }
        if (w->tipo == 2 || w->tipo == 6) {
            int novo = (ev->type == EnterNotify) ? 1 : 0;
            if (w->hover != novo) {
                w->hover = novo;
                if (w->tipo == 2) {
                    if (w->tem_cor_fundo) { gui_desenhar_botao(w); XFlush(gui_dpy); }
                } else if (w->tem_cor_fundo) {
                    // v9.17 (build134, M1): area SEM cor_hover
                    // NAO redesenha mais nada no Enter/Leave -
                    // nada visual muda, e o redesenho total a
                    // cada travessia do mouse era metade do
                    // piscar. O estado hover segue registrado
                    // (o cursor de mao ja foi definido na
                    // criacao; o pressionado segue pelo clique).
                    GuiJanela *dono = gui_dono_por_xwin(ev->xcrossing.window);
                    if (dono) { gui_desenhar_rotulos(dono); XFlush(gui_dpy); }
                }
            }
        }
    } else if (ev->type == ButtonPress) {
        gui_dica_esconder();   // v9.17 (M3): clicou, o balao some
        gui_ultimo_botao = (int)ev->xbutton.button;  // v9.9: clique_botao()
        GuiWidget *w = gui_widget_por_xwin(ev->xbutton.window);
        if (!w) return;
        if (w->tipo == 2) {
            if (w->tem_cor_fundo) { w->pressionado = 1; gui_desenhar_botao(w); XFlush(gui_dpy); }
            gui_chamar_seguro(w, NULL, linha);   // v9.17 (M4): erro no clique nao mata o app
        } else if (w->tipo == 3) {
            gui_focar(w);
            // v9.13: clique do MEIO num campo = colar a PRIMARY
            // (o gesto classico do X11).
            if (ev->xbutton.button == 2) gui_pedir_colar(w, XA_PRIMARY, 1);
        } else if (w->tipo == 5) {
            if (w->callback) {
                Valor arg = v_str(xstrdup(w->texto));
                gui_chamar_seguro(w, &arg, linha);   // v9.17 (M4)
                valor_decref(arg);
            }
        } else if (w->tipo == 6) {
            // Area de clique (v9.5): mesmo contrato da imagem - a
            // funcao recebe o texto guardado (o argumento pedido).
            // v9.10: grava o pressionar (coordenadas + tipo)
            // ANTES do callback - clique_x()/clique_y()/
            // clique_tipo() leem dai, e a ancora do arrastar
            // recomeca a cada pressionar.
            gui_ultimo_x = ev->xbutton.x;
            gui_ultimo_y = ev->xbutton.y;
            gui_ultimo_tipo = 1;
            gui_arr_x = ev->xbutton.x;
            gui_arr_y = ev->xbutton.y;
            if (w->tem_cor_fundo && !w->pressionado) {
                w->pressionado = 1;
                GuiJanela *dono6 = gui_dono_por_xwin(ev->xbutton.window);
                if (dono6) { gui_desenhar_rotulos(dono6); XFlush(gui_dpy); }
            }
            if (w->callback) {
                Valor arg = v_str(xstrdup(w->texto));
                gui_chamar_seguro(w, &arg, linha);   // v9.17 (M4)
                valor_decref(arg);
            }
        } else if (w->tipo == 4) {
            int fh = gui_linha_alt();
            int vis = w->alt / fh; if (vis < 1) vis = 1;
            int maxrol = w->n_itens - vis; if (maxrol < 0) maxrol = 0;
            // v9.9: roda do mouse (botoes 4/5) rola a lista -
            // sem selecionar nada e sem disparar o callback.
            if (ev->xbutton.button == 4 || ev->xbutton.button == 5) {
                int novo = w->rolagem + (ev->xbutton.button == 4 ? -3 : 3);
                if (novo < 0) novo = 0;
                if (novo > maxrol) novo = maxrol;
                if (novo != w->rolagem) {
                    w->rolagem = novo;
                    gui_desenhar_lista(w);
                    XFlush(gui_dpy);
                }
            } else if (ev->xbutton.button == 1) {
                int linha_vis = ev->xbutton.y / fh;
                int item = w->rolagem + linha_vis;
                if (linha_vis >= 0 && linha_vis < vis && item >= 0 && item < w->n_itens) {
                    w->selecionado = item;
                    gui_desenhar_lista(w);
                    XFlush(gui_dpy);
                    if (w->callback) {
                        Valor arg = v_str(xstrdup(w->itens[item]));
                        gui_chamar_seguro(w, &arg, linha);   // v9.17 (M4)
                        valor_decref(arg);
                    }
                }
            }
        }
    } else if (ev->type == ButtonRelease) {
        // v9.10: o SOLTAR so interessa a area_clique (o gesto de
        // selecao termina nele). Os demais elementos nao
        // escutam ButtonRelease - nem vao escutar: o contrato
        // deles e o clique (pressionar) de sempre.
        GuiWidget *w = gui_widget_por_xwin(ev->xbutton.window);
        if (w && w->tipo == 2 && w->tem_cor_fundo) {
            // v9.14: soltar um botao_cor so restaura o visual.
            if (w->pressionado) { w->pressionado = 0; gui_desenhar_botao(w); XFlush(gui_dpy); }
            return;
        }
        if (w && w->tipo == 6) {
            if (w->pressionado) {
                w->pressionado = 0;
                GuiJanela *dono6r = gui_dono_por_xwin(ev->xbutton.window);
                if (dono6r) { gui_desenhar_rotulos(dono6r); XFlush(gui_dpy); }
            }
            gui_ultimo_botao = (int)ev->xbutton.button;
            gui_ultimo_x = ev->xbutton.x;
            gui_ultimo_y = ev->xbutton.y;
            gui_ultimo_tipo = 3;
            if (w->callback) {
                Valor arg = v_str(xstrdup(w->texto));
                gui_chamar_seguro(w, &arg, linha);   // v9.17 (M4)
                valor_decref(arg);
            }
        }
    } else if (ev->type == MotionNotify) {
        // v9.10: o ARRASTAR (movimento com o botao segurado) so
        // e selecionado pela janela da area_clique. Despacho
        // ESTRANGULADO: o callback so dispara quando o ponteiro
        // andou ~3 px desde o ultimo arrastar despachado - o
        // gesto continua fluido para o programa (ele recebe a
        // trajetoria e, no soltar, a posicao exata) sem virar
        // uma enxurrada de chamadas ao interpretador.
        GuiWidget *w = gui_widget_por_xwin(ev->xmotion.window);
        if (w && w->tipo == 6) {
            int dx = ev->xmotion.x - gui_arr_x; if (dx < 0) dx = -dx;
            int dy = ev->xmotion.y - gui_arr_y; if (dy < 0) dy = -dy;
            if (dx + dy >= 3) {
                gui_arr_x = ev->xmotion.x;
                gui_arr_y = ev->xmotion.y;
                gui_ultimo_x = ev->xmotion.x;
                gui_ultimo_y = ev->xmotion.y;
                gui_ultimo_tipo = 2;
                if (w->callback) {
                    Valor arg = v_str(xstrdup(w->texto));
                    gui_chamar_seguro(w, &arg, linha);   // v9.17 (M4)
                    valor_decref(arg);
                }
            }
        }
    } else if (ev->type == KeyPress) {
        gui_dica_esconder();   // v9.17 (M3): digitou, o balao some
        GuiWidget *w = gui_widget_por_xwin(ev->xkey.window);
        if (w && w->tipo == 3) gui_tecla(w, &ev->xkey, linha);
    } else if (ev->type == SelectionNotify) {
        // v9.13: a resposta de um pedido de colar (campo).
        gui_receber_colar(&ev->xselection);
    } else if (ev->type == ClientMessage) {
        if ((Atom)ev->xclient.data.l[0] == gui_wm_delete) {
            GuiJanela *j = gui_janela_de(ev->xclient.window);
            if (j) j->fechar_pedido = 1;
        }
    } else if (ev->type == DestroyNotify) {
        GuiJanela *j = gui_janela_de(ev->xdestroywindow.window);
        if (j) { j->xwin = 0; j->fechar_pedido = 1; }  // destruida por fora
    }
}
// v9.6: dispara um temporizador com rede de seguranca. Um erro
// dentro do callback (ex.: mudar_texto num elemento cuja janela ja
// fechou) NUNCA mata o processo: o erro e registrado no stderr e o
// temporizador e desativado. Antes, esse caminho era die() puro -
// foi o que derrubou o instalador do Propria OS na transicao da
// tela de Wi-Fi (build106, evidencia em analise-live-20261202).
// v9.17 (build134, M4, auditoria item 2): a MESMA rede do
// temporizador para os callbacks de EVENTO (clique, selecao,
// arrastar, soltar, Enter do campo) - ate a 9.16 esses
// chamar() iam NUS e qualquer erro da Propria num callback
// de clique matava o processo do app. Diferenca deliberada
// para o timer: aqui NADA e desativado (nao ha o que
// desativar) - o erro vira aviso no stderr e a vida segue.
// arg != NULL -> callback de 1 argumento (o texto guardado);
// arg == NULL -> callback sem argumentos.
static void gui_chamar_seguro(GuiWidget *w, Valor *arg, int linha) {
    if (!w || !w->callback) return;
    int salvo = n_tratadores;
    if (salvo >= 128) {   // v9.17 (M4): nunca escrever fora do array
        fprintf(stderr, "Aviso: callback nao disparado: pilha de tratadores cheia (limite de 128)\n");
        fflush(stderr);
        return;
    }
    n_tratadores++;
    if (setjmp(tratadores[salvo]) == 0) {
        chamar(w->callback, arg, arg ? 1 : 0, linha);
        n_tratadores = salvo;
    } else {
        n_tratadores = salvo;
        fprintf(stderr, "Aviso: erro no callback '%s': %s\n", w->callback, erro_msg);
        fflush(stderr);
    }
}
static void gui_disparar_timer(GuiTimer *t, int linha) {
    int salvo = n_tratadores;
    // v9.17 (build134, M4, auditoria item 1): TRAVA da pilha -
    // com 128 tratadores ativos, avisa e NAO dispara (nunca
    // escrever em tratadores[128], fora do array).
    if (salvo >= 128) {
        fprintf(stderr, "Aviso: temporizador '%s' nao disparado: pilha de tratadores cheia (limite de 128)\n",
                t->callback);
        fflush(stderr);
        return;
    }
    n_tratadores++;
    if (setjmp(tratadores[salvo]) == 0) {
        chamar(t->callback, NULL, 0, linha);
        n_tratadores = salvo;
    } else {
        n_tratadores = salvo;
        fprintf(stderr, "Aviso: temporizador '%s' desativado por erro: %s\n",
                t->callback, erro_msg);
        fflush(stderr);
        t->ativo = 0;
    }
}

// Laco de eventos compartilhado (v9.1): atende TODAS as janelas
// mostradas e os temporizadores. Espera com select() no descritor do
// X ate o proximo evento ou o proximo temporizador - sem girar a CPU.
// Termina quando a ultima janela mostrada fecha.
static void gui_laco(int linha) {
    while (gui_alguma_aberta()) {
        gui_processar_fechamentos();
        if (!gui_alguma_aberta()) break;
        if (!XPending(gui_dpy)) {
            long espera = -1;
            if (gui_n_timers > 0) {
                long agora = gui_agora_ms();
                for (int i = 0; i < gui_n_timers; i++) {
                    if (!gui_timers[i].ativo) continue;
                    long d = gui_timers[i].proximo - agora; if (d < 0) d = 0;
                    if (espera < 0 || d < espera) espera = d;
                }
            }
            // v9.17 (build134, M3): o prazo da DICA entra na
            // conta da espera - o laco acorda aos 600 ms do
            // Enter para mostrar o balao com o mouse parado.
            if (gui_dica_alvo && !gui_dica_visivel) {
                long agora_d = gui_agora_ms();
                long d = gui_dica_desde + 600 - agora_d; if (d < 0) d = 0;
                if (espera < 0 || d < espera) espera = d;
            }
            int fd = XConnectionNumber(gui_dpy);
            fd_set rf; FD_ZERO(&rf); FD_SET(fd, &rf);
            struct timeval tv; struct timeval *ptv = NULL;
            if (espera >= 0) {
                tv.tv_sec = espera / 1000;
                tv.tv_usec = (espera % 1000) * 1000;
                ptv = &tv;
            }
            select(fd + 1, &rf, NULL, NULL, ptv);
        }
        while (XPending(gui_dpy) && gui_alguma_aberta()) {
            XEvent ev;
            XNextEvent(gui_dpy, &ev);
            gui_despachar(&ev, linha);
            gui_processar_fechamentos();
        }
        if (!gui_alguma_aberta()) break;
        long agora = gui_agora_ms();
        for (int i = 0; i < gui_n_timers; i++) {
            GuiTimer *t = &gui_timers[i];
            if (t->ativo && agora >= t->proximo) {
                t->proximo = agora + t->intervalo;
                gui_disparar_timer(t, linha);
                gui_processar_fechamentos();
                if (!gui_alguma_aberta()) break;
            }
        }
        // v9.17 (build134, M3): passados os 600 ms com o alvo
        // valido (o Leave/ clique/ tecla ja o teriam limpo),
        // o balao aparece.
        if (gui_dica_alvo && !gui_dica_visivel && gui_agora_ms() - gui_dica_desde >= 600)
            gui_dica_mostrar();
        XFlush(gui_dpy);
    }
    // v9.18 (2.18): o laco so termina quando a ULTIMA janela
    // fecha - se houve erro X ignorado na sessao, ele aparece
    // aqui no stderr (a contagem tambem vive no erros_x()).
    if (gui_erros_x > 0) {
        fprintf(stderr, "Aviso: %d erro(s) X ignorado(s) nesta sessao grafica (veja erros_x())\n", gui_erros_x);
        fflush(stderr);
    }
}
static void gui_exibir(GuiJanela *j) {
    j->mostrada = 1;
    XMapWindow(gui_dpy, j->xwin);
    for (int i = 0; i < j->n_widgets; i++)
        if (j->widgets[i].xwin) XMapWindow(gui_dpy, j->widgets[i].xwin);
    XFlush(gui_dpy);
}
static void gui_mostrar(Valor v, int linha) {
    GuiJanela *j = gui_pegar(v, linha, "mostrar");
    if (j->fechar_pedido) { j->fechar_pedido = 0; gui_destruir(j); return; }
    // O mostrar exibe a janela pedida E todas as outras criadas que
    // ainda nao foram exibidas: o laco e compartilhado (v9.1).
    for (int i = 0; i < gui_n_janelas; i++)
        if (gui_janelas[i].ativa && !gui_janelas[i].mostrada && !gui_janelas[i].fechar_pedido)
            gui_exibir(&gui_janelas[i]);
    gui_laco(linha);
}

// ---------- ponte com o kernel (v9.7): helpers ----------
// Desenho (SPEC-userspace-propria.md): a ponte e MINIMA e auditavel.
// Invariantes:
//  - Nenhum ponteiro cru chega ao codigo Propria: descritores sao
//    indices de uma tabela interna; buffers sao textos binarios de
//    tamanho fixo, conferidos ANTES de qualquer chamada ao kernel.
//  - ioctl_ref e a unica concessao a structs com ponteiro (BLKPG,
//    I2C_RDWR): o codigo Propria indica DESLOCAMENTOS dentro de um
//    unico buffer; quem escreve o endereco e o C, nunca o programa.
//  - Toda falha do kernel vira erro tratavel (tentar/erro), com o
//    errno e o strerror em mensagem_erro - nunca die() fatal fora
//    do mecanismo normal de erros da linguagem, nunca SIGSEGV por
//    buffer malformado: tudo e validado antes.
#define PONTE_MAX_FDS 64
#define PONTE_MAX_BUF (1 << 20)       // 1 MiB por buffer de ioctl
#define PONTE_MAX_LEITURA (16 << 20)  // 16 MiB por ler_bytes
static int ponte_fds[PONTE_MAX_FDS];
static int ponte_pronta = 0;

static void ponte_init(void) {
    if (!ponte_pronta) { for (int i = 0; i < PONTE_MAX_FDS; i++) ponte_fds[i] = -1; ponte_pronta = 1; }
}
static int ponte_registrar(int fd) {
    ponte_init();
    for (int i = 0; i < PONTE_MAX_FDS; i++)
        if (ponte_fds[i] < 0) { ponte_fds[i] = fd; return i + 1; }
    return 0;
}
static int ponte_fd(Valor v, int linha, const char *quem) {
    ponte_init();
    if (v.t != V_INT || v.i < 1 || v.i > PONTE_MAX_FDS || ponte_fds[v.i - 1] < 0) {
        char b[128]; snprintf(b, sizeof b, "%s: descritor invalido", quem); die(linha, b);
    }
    return ponte_fds[v.i - 1];
}
static void ponte_erro(int linha, const char *quem, const char *alvo) {
    int e = errno;
    char b[512];
    if (alvo) snprintf(b, sizeof b, "%s(%s): errno %d (%s)", quem, alvo, e, strerror(e));
    else snprintf(b, sizeof b, "%s: errno %d (%s)", quem, e, strerror(e));
    die(linha, b);
}
// Inteiro de 64 bits a partir de INT, FLOAT integral ou BIG que caiba.
static long long ponte_int(Valor v, int linha, const char *quem) {
    if (v.t == V_INT) return v.i;
    if (v.t == V_FLOAT && v.f == floor(v.f) && fabs(v.f) < 9.3e18) return (long long)v.f;
    if (v.t == V_BIG) {
        Big *b = v.big;
        if (b->n == 0) return 0;
        if (b->n == 1) return (long long)((unsigned long long)b->d[0]) * b->sinal;
        if (b->n == 2) {
            unsigned long long u = b->d[0] | ((unsigned long long)b->d[1] << 32);
            if (b->sinal > 0 && u <= 9223372036854775807ULL) return (long long)u;
            if (b->sinal < 0 && u <= 9223372036854775808ULL) return (long long)(~u + 1);
        }
    }
    char b[128]; snprintf(b, sizeof b, "%s: esperado um numero inteiro", quem); die(linha, b);
    return 0;
}
// Inteiro SEM sinal de 64 bits (para o codigo 'Q' do empacotar:
// aceita INT >= 0, FLOAT integral e BIG positivo de ate 64 bits).
static unsigned long long ponte_u64(Valor v, int linha, const char *quem) {
    if (v.t == V_INT && v.i >= 0) return (unsigned long long)v.i;
    if (v.t == V_FLOAT && v.f >= 0 && v.f == floor(v.f) && v.f < 1.8e19) return (unsigned long long)v.f;
    if (v.t == V_BIG && v.big->sinal > 0) {
        Big *b = v.big;
        if (b->n == 0) return 0;
        if (b->n == 1) return b->d[0];
        if (b->n == 2) return b->d[0] | ((unsigned long long)b->d[1] << 32);
    }
    char b[128]; snprintf(b, sizeof b, "%s: esperado um numero inteiro sem sinal de ate 64 bits", quem); die(linha, b);
    return 0;
}
static Valor ponte_big_de_u64(unsigned long long u) {
    if (u <= 9223372036854775807ULL) return v_int((long long)u);
    Big *b = big_novo(2);
    b->sinal = 1;
    b->d[b->n++] = (unsigned int)(u & 0xffffffffULL);
    b->d[b->n++] = (unsigned int)(u >> 32);
    big_norm(b);
    return v_big(b);
}
// Formato estilo struct: prefixo opcional '<' (padrao) ou '>';
// itens [conta]codigo com codigo em b B h H i I q Q s x. Sem
// alinhamento (como o '<' do struct do Python). 's' e campo de
// bytes (conta = tamanho); 'x' e preenchimento (sem valor).
typedef struct { char codigo; int conta; } FmtItem;
static int ponte_fmt_tam_item(const FmtItem *it) {
    switch (it->codigo) {
        case 'b': case 'B': return it->conta;
        case 'h': case 'H': return 2 * it->conta;
        case 'i': case 'I': return 4 * it->conta;
        case 'q': case 'Q': return 8 * it->conta;
        case 's': case 'x': return it->conta;
    }
    return 0;
}
static int ponte_fmt_parse(const char *f, int linha, FmtItem *itens, int max_itens, int *big_endian, long *tam_total) {
    int n = 0; long total = 0; *big_endian = 0;
    const char *p = f;
    if (*p == '<') p++;
    else if (*p == '>') { *big_endian = 1; p++; }
    while (*p) {
        long conta = 0; int tem_conta = 0;
        while (*p >= '0' && *p <= '9') { conta = conta * 10 + (*p - '0'); tem_conta = 1; p++; if (conta > 65536) die(linha, "empacotar/desempacotar: conta grande demais no formato"); }
        if (!*p) die(linha, "empacotar/desempacotar: formato termina em numero, sem codigo");
        char c = *p++;
        if (!strchr("bBhHiIqQsx", c)) { char b[96]; snprintf(b, sizeof b, "empacotar/desempacotar: codigo de formato desconhecido: %c", c); die(linha, b); }
        if (n >= max_itens) die(linha, "empacotar/desempacotar: formato longo demais");
        itens[n].codigo = c;
        itens[n].conta = tem_conta ? (int)conta : 1;
        total += ponte_fmt_tam_item(&itens[n]);
        if (total > PONTE_MAX_BUF) die(linha, "empacotar/desempacotar: estrutura maior que o limite (1 MiB)");
        n++;
    }
    *tam_total = total;
    return n;
}
static void ponte_gravar_num(unsigned char *dst, unsigned long long u, int bytes, int be) {
    for (int i = 0; i < bytes; i++) {
        int pos = be ? (bytes - 1 - i) : i;
        dst[pos] = (unsigned char)(u & 0xff);
        u >>= 8;
    }
}
static unsigned long long ponte_ler_num(const unsigned char *src, int bytes, int be) {
    unsigned long long u = 0;
    for (int i = 0; i < bytes; i++) {
        int pos = be ? i : (bytes - 1 - i);
        u = (u << 8) | src[pos];
    }
    return u;
}

static Valor chamar(const char *nome, Valor *args, int nargs, int linha) {
    // v9.18 (5.5): o parametro Env *env saiu - ele so servia
    // para ser guardado no env_cb dos widgets/timers, campo
    // morto removido nesta versao. Funcao do usuario executa
    // no ambiente de DEFINICAO dela (f->defenv, abaixo).
    // --- nativas ---
    if (strcmp(nome, "leia") == 0) {
        if (nargs > 0) { char *pr = fmt(args[0]); fputs(pr, stdout); fflush(stdout); valor_decref(v_str(pr)); }
        char *linha_in = NULL; size_t cap = 0; ssize_t tam = getline(&linha_in, &cap, stdin);
        if (tam < 0) return v_str(xstrdup(""));
        while (tam > 0 && (linha_in[tam - 1] == '\n' || linha_in[tam - 1] == '\r')) linha_in[--tam] = 0;
        Valor r = v_str(xstrndup(linha_in, tam)); free(linha_in); return r;
    }
    if (strcmp(nome, "tamanho") == 0) {
        Valor a = args[0];
        if (a.t == V_LIST) return v_int(a.lista->n);
        if (a.t == V_DICT) return v_int(a.dicio->n);
        if (a.t == V_STR) return v_int(utf8_len(a.s));
        die(linha, "tamanho() de valor sem tamanho");
    }
    if (strcmp(nome, "adicionar") == 0) { lista_add(args[0], args[1]); valor_incref(args[0]); return args[0]; }
    if (strcmp(nome, "contem") == 0) {
        Valor cont = args[0], val = args[1];
        if (cont.t == V_LIST) { for (int i = 0; i < cont.lista->n; i++) if (valor_igual(cont.lista->itens[i], val)) return v_bool(1); return v_bool(0); }
        if (cont.t == V_STR && val.t == V_STR) return v_bool(strstr(cont.s, val.s) != NULL);
        if (cont.t == V_DICT && val.t == V_STR) return v_bool(dicio_find(cont, val.s) >= 0);
        die(linha, "contem() com tipos incompativeis");
    }
    if (strcmp(nome, "juntar") == 0) {
        // v9.17 (build134, M4, auditoria item 3): aridade e
        // TIPO conferidos - com o 1o argumento nao-lista, o
        // l.lista->n de antes era SIGSEGV incapturavel.
        if (nargs != 2) die(linha, "juntar() espera 2 argumentos: lista, separador");
        if (args[0].t != V_LIST) die(linha, "juntar(): o primeiro argumento precisa ser uma lista");
        Valor l = args[0]; char *sep = fmt(args[1]);
        SB sb; sb_init(&sb);
        for (int i = 0; i < l.lista->n; i++) { if (i) sb_add(&sb, sep); char *item = fmt(l.lista->itens[i]); sb_add(&sb, item); valor_decref(v_str(item)); }
        valor_decref(v_str(sep));
        return v_str(sb.buf);
    }
    if (strcmp(nome, "linhas") == 0) {
        Valor out = v_lista();
        char *s = fmt(args[0]);
        const char *p = s;
        while (1) {
            const char *nl = strchr(p, '\n');
            size_t len = nl ? (size_t)(nl - p) : strlen(p);
            if (len > 0) lista_add_owned(out, v_str(xstrndup(p, len)));
            if (!nl) break;
            p = nl + 1;
        }
        valor_decref(v_str(s));
        return out;
    }
    if (strcmp(nome, "salvar") == 0) {
        char *ped = fmt(args[0]);
        char *caminho = caminho_permitido(ped);
        // v9.18 (2.17): erro de salvar LEVANTA erro com a causa,
        // igual a carregar() logo abaixo - nada de devolver
        // falso em silencio e perder o dado de quem ignora o
        // retorno. O sucesso continua devolvendo verdadeiro.
        if (!caminho) die_fmt(linha, "salvar(): caminho fora da pasta permitida: %s", ped);
        valor_decref(v_str(ped));
        criar_pastas(caminho);
        FILE *f = fopen(caminho, "wb");
        if (!f) die_fmt(linha, "salvar(): nao consegui abrir o arquivo para escrita: %s", caminho);
        valor_decref(v_str(caminho));
        char *conteudo = fmt(args[1]);
        fwrite(conteudo, 1, strlen(conteudo), f);
        valor_decref(v_str(conteudo));
        fclose(f);
        return v_bool(1);
    }
    if (strcmp(nome, "carregar") == 0) {
        char *pedido = fmt(args[0]);
        char *caminho = caminho_permitido(pedido);
        if (!caminho) die_fmt(linha, "caminho fora da pasta permitida: %s", pedido);
        valor_decref(v_str(pedido));
        char *conteudo = ler_arquivo(caminho, NULL);
        valor_decref(v_str(caminho));
        if (!conteudo) return v_str(xstrdup(""));
        Valor r = v_str(xstrdup(conteudo)); free(conteudo); return r;
    }
    if (strcmp(nome, "dividir") == 0) {
        char *s = fmt(args[0]); char *sep = fmt(args[1]);
        Valor out = v_lista();
        size_t sl = strlen(sep);
        if (sl == 0) die(linha, "dividir() com separador vazio");
        const char *p = s;
        while (1) {
            const char *achou = strstr(p, sep);
            if (!achou) { lista_add_owned(out, v_str(xstrdup(p))); break; }
            lista_add_owned(out, v_str(xstrndup(p, achou - p)));
            p = achou + sl;
        }
        valor_decref(v_str(s)); valor_decref(v_str(sep));
        return out;
    }
    if (strcmp(nome, "substituir") == 0) {
        char *s = fmt(args[0]); char *de = fmt(args[1]); char *para = fmt(args[2]);
        if (!de[0]) { Valor r0 = v_str(xstrdup(s)); valor_decref(v_str(s)); valor_decref(v_str(de)); valor_decref(v_str(para)); return r0; }
        SB sb; sb_init(&sb);
        const char *p = s; size_t dl = strlen(de);
        while (1) {
            const char *achou = strstr(p, de);
            if (!achou) { sb_add(&sb, p); break; }
            sb_addn(&sb, p, achou - p); sb_add(&sb, para); p = achou + dl;
        }
        valor_decref(v_str(s)); valor_decref(v_str(de)); valor_decref(v_str(para));
        return v_str(sb.buf);
    }
    if (strcmp(nome, "maiusculas") == 0 || strcmp(nome, "minusculas") == 0) {
        char *s = fmt(args[0]); int up = nome[0] == 'm' && nome[1] == 'a';
        for (char *p = s; *p; p++) if (*p >= 'a' && *p <= 'z' && up) *p -= 32; else if (*p >= 'A' && *p <= 'Z' && !up) *p += 32;
        return v_str(s);
    }
    if (strcmp(nome, "aparar") == 0) { char *t0 = fmt(args[0]); char *r0 = aparar_str(t0); valor_decref(v_str(t0)); return v_str(r0); }
    if (strcmp(nome, "comeca_com") == 0) { char *s = fmt(args[0]); char *p = fmt(args[1]); int r0 = strncmp(s, p, strlen(p)) == 0; valor_decref(v_str(s)); valor_decref(v_str(p)); return v_bool(r0); }
    if (strcmp(nome, "termina_com") == 0) {
        char *s = fmt(args[0]); char *p = fmt(args[1]);
        size_t ls = strlen(s), lp = strlen(p);
        int r0 = lp <= ls && strcmp(s + ls - lp, p) == 0;
        valor_decref(v_str(s)); valor_decref(v_str(p));
        return v_bool(r0);
    }
    if (strcmp(nome, "ordenar") == 0) {
        Valor l = args[0]; Valor out = v_lista();
        for (int i = 0; i < l.lista->n; i++) lista_add(out, l.lista->itens[i]);
        for (int i = 0; i + 1 < out.lista->n; i++) for (int j = i + 1; j < out.lista->n; j++) {
            Valor a = out.lista->itens[i], b = out.lista->itens[j]; int troca = 0;
            if ((eh_num(a) || a.t == V_BIG) && (eh_num(b) || b.t == V_BIG)) troca = cmp_num(a, b) > 0;
            else if (a.t == V_STR && b.t == V_STR) troca = strcmp(a.s, b.s) > 0;
            else die(linha, "ordenar() com tipos misturados");
            if (troca) { Valor tmp = out.lista->itens[i]; out.lista->itens[i] = out.lista->itens[j]; out.lista->itens[j] = tmp; }
        }
        return out;
    }
    if (strcmp(nome, "inverter") == 0) {
        Valor l = args[0]; Valor out = v_lista();
        for (int i = l.lista->n - 1; i >= 0; i--) lista_add(out, l.lista->itens[i]);
        return out;
    }
    if (strcmp(nome, "soma") == 0) {
        Valor l = args[0];
        int tem_big = 0, tem_float = 0;
        for (int i = 0; i < l.lista->n; i++) { if (l.lista->itens[i].t == V_BIG) tem_big = 1; if (l.lista->itens[i].t == V_FLOAT) tem_float = 1; }
        if (tem_big && !tem_float) {
            Big *acc = big_de_i64(0);
            for (int i = 0; i < l.lista->n; i++) { Big *parcela = para_big(l.lista->itens[i]); Big *novo = big_add(acc, parcela); big_soltar(acc); big_soltar(parcela); acc = novo; }
            return v_big(acc);
        }
        long long si = 0; double sf = 0; int so_int = 1;
        for (int i = 0; i < l.lista->n; i++) { if (l.lista->itens[i].t != V_INT) so_int = 0; sf += como_float(l.lista->itens[i]); if (l.lista->itens[i].t == V_INT) si += l.lista->itens[i].i; }
        return so_int ? v_int(si) : v_float(sf);
    }
    if (strcmp(nome, "maior") == 0 || strcmp(nome, "menor") == 0) {
        Valor l = args[0];
        if (l.t != V_LIST || l.lista->n == 0) die_fmt(linha, "%s() de lista vazia", nome);
        Valor melhor = l.lista->itens[0];
        for (int i = 1; i < l.lista->n; i++) {
            Valor a = l.lista->itens[i];
            int melhorou = (eh_num(a) || a.t == V_BIG) && (eh_num(melhor) || melhor.t == V_BIG) ? (nome[1] == 'a' ? cmp_num(a, melhor) > 0 : cmp_num(a, melhor) < 0)
                         : (a.t == V_STR && melhor.t == V_STR) ? (nome[1] == 'a' ? strcmp(a.s, melhor.s) > 0 : strcmp(a.s, melhor.s) < 0) : 0;
            if (melhorou) melhor = a;
        }
        valor_incref(melhor); return melhor;
    }
    if (strcmp(nome, "texto") == 0) return v_str(fmt(args[0]));
    if (strcmp(nome, "numero") == 0) {
        char *tf = fmt(args[0]); char *bruto = aparar_str(tf); valor_decref(v_str(tf));
        char *fim;
        if (strchr(bruto, '.')) { double d = strtod(bruto, &fim); if (*fim) die_fmt(linha, "nao e numero: %s", bruto); valor_decref(v_str(bruto)); return v_float(d); }
        errno = 0;
        long long v = strtoll(bruto, &fim, 10);
        if (*fim || fim == bruto) die_fmt(linha, "nao e numero: %s", bruto);
        if (errno == ERANGE) { Valor rb = v_big(big_de_texto(bruto)); valor_decref(v_str(bruto)); return rb; }
        valor_decref(v_str(bruto));
        return v_int(v);
    }
    if (strcmp(nome, "para_json") == 0) { SB sb; sb_init(&sb); json_sb(&sb, args[0]); return v_str(sb.buf); }
    if (strcmp(nome, "de_json") == 0) {
        char *s = fmt(args[0]);
        const char *p = s; while (*p && isspace((unsigned char)*p)) p++;
        if (!*p) { valor_decref(v_str(s)); return v_lista(); }
        JsonP j = { s, 1 };
        Valor v = json_valor(&j);
        if (!j.ok) { valor_decref(v_str(s)); return v_lista(); }
        valor_decref(v_str(s));
        return v;
    }
    if (strcmp(nome, "chaves") == 0) { if (args[0].t != V_DICT) die(linha, "chaves() espera um dicionario"); Valor out = v_lista(); for (int i = 0; i < args[0].dicio->n; i++) lista_add_owned(out, v_str(xstrdup(args[0].dicio->chaves[i]))); return out; }
    if (strcmp(nome, "valores") == 0) { if (args[0].t != V_DICT) die(linha, "valores() espera um dicionario"); Valor out = v_lista(); for (int i = 0; i < args[0].dicio->n; i++) lista_add(out, args[0].dicio->vals[i]); return out; }
    if (strcmp(nome, "tem_chave") == 0) return v_bool(args[0].t == V_DICT && args[1].t == V_STR && dicio_find(args[0], args[1].s) >= 0);
    if (strcmp(nome, "apagar") == 0) {
        Valor alvo = args[0];
        if (alvo.t == V_DICT && args[1].t == V_STR) {
            int i = dicio_find(alvo, args[1].s);
            if (i >= 0) {
                char *chave_removida = alvo.dicio->chaves[i]; Valor valor_removido = alvo.dicio->vals[i];
                memmove(&alvo.dicio->chaves[i], &alvo.dicio->chaves[i + 1], sizeof(char*) * (alvo.dicio->n - i - 1)); memmove(&alvo.dicio->vals[i], &alvo.dicio->vals[i + 1], sizeof(Valor) * (alvo.dicio->n - i - 1)); alvo.dicio->n--;
                if (--(*str_rc(chave_removida)) <= 0) free(str_base(chave_removida));
                valor_decref(valor_removido);
            }
            valor_incref(alvo); return alvo;
        }
        if (alvo.t == V_LIST) { for (int i = 0; i < alvo.lista->n; i++) if (valor_igual(alvo.lista->itens[i], args[1])) { Valor rem = alvo.lista->itens[i]; memmove(&alvo.lista->itens[i], &alvo.lista->itens[i + 1], sizeof(Valor) * (alvo.lista->n - i - 1)); alvo.lista->n--; valor_decref(rem); break; } }
        valor_incref(alvo); return alvo;
    }
    if (strcmp(nome, "remover") == 0) {
        Valor alvo = args[0];
        if (alvo.t == V_LIST) { for (int i = 0; i < alvo.lista->n; i++) if (valor_igual(alvo.lista->itens[i], args[1])) { Valor rem = alvo.lista->itens[i]; memmove(&alvo.lista->itens[i], &alvo.lista->itens[i + 1], sizeof(Valor) * (alvo.lista->n - i - 1)); alvo.lista->n--; valor_decref(rem); break; } }
        valor_incref(alvo); return alvo;
    }
    if (strcmp(nome, "sistema") == 0) { char *c0 = fmt(args[0]); char *r0 = rodar_comando(c0, linha); valor_decref(v_str(c0)); return v_str(r0); }
    // v9.4: sha256(texto) - resumo SHA-256 em hexadecimal minusculo
    // (64 caracteres), via OpenSSL (ja linkado para o HTTP). O texto
    // e o UTF-8 da Propria, byte a byte. Espelho no motor Python.
    if (strcmp(nome, "sha256") == 0) {
        if (nargs != 1) die(linha, "sha256() espera 1 argumento: o texto");
        char *t0 = fmt(args[0]);
        unsigned char md[32];
        SHA256((const unsigned char *)t0, strlen(t0), md);
        valor_decref(v_str(t0));
        char *hex = str_alloc(64);
        static const char *digitos = "0123456789abcdef";
        for (int i = 0; i < 32; i++) { hex[i * 2] = digitos[md[i] >> 4]; hex[i * 2 + 1] = digitos[md[i] & 15]; }
        hex[64] = 0;
        return v_str(hex);
    }
    if (strcmp(nome, "executar_cmd") == 0) {
        // Sem shell: fork + execvp com argv direto (paridade com o Python, shell=False)
        Valor l = args[0];
        if (l.t != V_LIST || l.lista->n == 0) die(linha, "executar_cmd() recebeu lista vazia");
        if (getenv("PROPRIA_PERMITIR_SISTEMA") && strcmp(getenv("PROPRIA_PERMITIR_SISTEMA"), "0") == 0)
            die(linha, "sistema() desativado nesta execucao (PROPRIA_PERMITIR_SISTEMA=0)");
        int n = l.lista->n;
        char **argv = xmalloc(sizeof(char*) * (n + 1));
        for (int i = 0; i < n; i++) argv[i] = fmt(l.lista->itens[i]);
        argv[n] = NULL;
        int cano[2];
        if (pipe(cano) != 0) die(linha, "falha ao criar pipe");
        pid_t pid = fork();
        if (pid == 0) { dup2(cano[1], 1); close(cano[0]); close(cano[1]); execvp(argv[0], argv); _exit(127); }
        close(cano[1]);
        SB sb; sb_init(&sb);
        char buf[4096]; ssize_t r;
        while ((r = read(cano[0], buf, sizeof buf)) > 0) sb_addn(&sb, buf, r);
        close(cano[0]);
        int status; waitpid(pid, &status, 0);
        for (int i = 0; i < n; i++) valor_decref(v_str(argv[i]));
        free(argv);
        while (sb.n > 0 && sb.buf[sb.n - 1] == '\n') sb.buf[--sb.n] = 0;
        str_definir_tam(sb.buf, (int)sb.n);
        return v_str(sb.buf);
    }
    if (strcmp(nome, "agora") == 0) {
        time_t t = time(NULL); struct tm tmv; localtime_r(&t, &tmv);
        char buf[32]; strftime(buf, sizeof buf, "%Y-%m-%d %H:%M:%S", &tmv);
        return v_str(xstrdup(buf));
    }
    if (strcmp(nome, "argumentos") == 0) {
        Valor out = v_lista();
        for (int i = 0; i < n_prog_args; i++) lista_add_owned(out, v_str(xstrdup(prog_args[i])));
        return out;
    }
    if (strcmp(nome, "ambiente") == 0) { char *nm = fmt(args[0]); const char *v = getenv(nm); valor_decref(v_str(nm)); return v_str(xstrdup(v ? v : "")); }
    if (strcmp(nome, "buscar") == 0) {
        char *u0 = fmt(args[0]);
        HttpResp r = http_pedir("GET", u0, NULL, NULL, linha, 5);
        valor_decref(v_str(u0));
        if (r.status >= 400) { char b[64]; snprintf(b, sizeof b, "HTTP %ld", r.status); die(linha, b); }
        return v_str(r.corpo);
    }
    if (strcmp(nome, "requisicao") == 0) {
        char *metodo = fmt(args[0]);
        char *url = fmt(args[1]);
        Valor opcoes = nargs > 2 ? args[2] : v_dicio();
        SB extra; sb_init(&extra);
        char *corpo = NULL;
        if (opcoes.t == V_DICT) {
            int ic = dicio_find(opcoes, "cabecalhos");
            if (ic >= 0 && opcoes.dicio->vals[ic].t == V_DICT) {
                Valor cabs = opcoes.dicio->vals[ic];
                for (int i = 0; i < cabs.dicio->n; i++) {
                    char *hv = fmt(cabs.dicio->vals[i]); sb_add(&extra, cabs.dicio->chaves[i]); sb_add(&extra, ": "); sb_add(&extra, hv); valor_decref(v_str(hv)); sb_add(&extra, "\r\n");
                }
            }
            int ib = dicio_find(opcoes, "corpo");
            if (ib >= 0) corpo = fmt(opcoes.dicio->vals[ib]);

        }
        HttpResp r = http_pedir(metodo, url, extra.buf, corpo, linha, 5);
        valor_decref(v_str(metodo)); valor_decref(v_str(url));
        if (corpo) valor_decref(v_str((char*)corpo));
        valor_decref(v_str(extra.buf));
        Valor d = v_dicio();
        dicio_set(d, "status", v_int(r.status));
        { Valor corpo_v = v_str(r.corpo); dicio_set(d, "corpo", corpo_v); valor_decref(corpo_v); }
        { Valor cabs = http_cabecalhos_dict(r.cabecalhos); dicio_set(d, "cabecalhos", cabs); valor_decref(cabs); }
        return d;
    }
    // --- ponte com o kernel (v9.7, so no motor C): abrir/fechar_fd/
    // ler_bytes/escrever_bytes/ioctl/ioctl_ref/empacotar/
    // desempacotar/poll/soquete. O compilador 10.x recusa todos
    // por nome, como faz com GUI/rede. ---
    if (strcmp(nome, "abrir") == 0) {
        if (nargs < 2 || nargs > 3) die(linha, "abrir() espera caminho, modo e opcoes opcionais (texto com '+': nb, cloexec, sync)");
        if (args[0].t != V_STR) die(linha, "abrir(): o caminho precisa ser texto");
        if (args[1].t != V_STR) die(linha, "abrir(): o modo precisa ser texto");
        int flags;
        if (strcmp(args[1].s, "leitura") == 0) flags = O_RDONLY;
        else if (strcmp(args[1].s, "escrita") == 0) flags = O_WRONLY | O_CREAT | O_TRUNC;
        else if (strcmp(args[1].s, "acrescentar") == 0) flags = O_WRONLY | O_CREAT | O_APPEND;
        else if (strcmp(args[1].s, "leitura-escrita") == 0 || strcmp(args[1].s, "ambos") == 0) flags = O_RDWR;
        else die_fmt(linha, "abrir(): modo desconhecido: %s (use leitura, escrita, acrescentar ou leitura-escrita)", args[1].s);
        if (nargs == 3) {
            if (args[2].t != V_STR) die(linha, "abrir(): as opcoes precisam ser texto");
            char copia[128]; snprintf(copia, sizeof copia, "%s", args[2].s);
            for (char *tok = strtok(copia, "+"); tok; tok = strtok(NULL, "+")) {
                if (strcmp(tok, "nb") == 0) flags |= O_NONBLOCK;
                else if (strcmp(tok, "cloexec") == 0) flags |= O_CLOEXEC;
                else if (strcmp(tok, "sync") == 0) flags |= O_SYNC;
                else die_fmt(linha, "abrir(): opcao desconhecida: %s", tok);
            }
        }
        int fd = open(args[0].s, flags, 0644);
        if (fd < 0) ponte_erro(linha, "abrir", args[0].s);
        int h = ponte_registrar(fd);
        if (h == 0) { close(fd); die(linha, "abrir(): tabela de descritores cheia (64 abertos)"); }
        return v_int(h);
    }
    if (strcmp(nome, "fechar_fd") == 0) {
        if (nargs != 1) die(linha, "fechar_fd() espera 1 argumento: o descritor");
        int fd = ponte_fd(args[0], linha, "fechar_fd");
        ponte_fds[args[0].i - 1] = -1;
        if (close(fd) < 0) ponte_erro(linha, "fechar_fd", NULL);
        return v_bool(1);
    }
    if (strcmp(nome, "ler_bytes") == 0) {
        if (nargs != 2) die(linha, "ler_bytes() espera o descritor e a quantidade maxima de bytes");
        int fd = ponte_fd(args[0], linha, "ler_bytes");
        long long n = ponte_int(args[1], linha, "ler_bytes");
        if (n < 0 || n > PONTE_MAX_LEITURA) { char b[128]; snprintf(b, sizeof b, "ler_bytes(): quantidade fora do limite (0 a %d)", PONTE_MAX_LEITURA); die(linha, b); }
        char *buf = xmalloc(n > 0 ? (size_t)n : 1);
        ssize_t r;
        do { r = read(fd, buf, (size_t)n); } while (r < 0 && errno == EINTR);
        if (r < 0) { int e = errno; free(buf); errno = e; ponte_erro(linha, "ler_bytes", NULL); }
        char *s = str_alloc((size_t)r); memcpy(s, buf, (size_t)r); free(buf);
        return v_str(s);
    }
    if (strcmp(nome, "escrever_bytes") == 0) {
        if (nargs != 2) die(linha, "escrever_bytes() espera o descritor e os dados (texto binario)");
        int fd = ponte_fd(args[0], linha, "escrever_bytes");
        if (args[1].t != V_STR) die(linha, "escrever_bytes(): os dados precisam ser texto (binario ok, use empacotar)");
        const char *dados = args[1].s;
        int total = str_tam(dados), escrito = 0;
        while (escrito < total) {
            ssize_t w = write(fd, dados + escrito, (size_t)(total - escrito));
            if (w < 0) { if (errno == EINTR) continue; ponte_erro(linha, "escrever_bytes", NULL); }
            if (w == 0) break;
            escrito += (int)w;
        }
        return v_int(escrito);
    }
    if (strcmp(nome, "ioctl") == 0) {
        if (nargs != 3) die(linha, "ioctl() espera descritor, numero e buffer (texto binario) ou valor (inteiro)");
        int fd = ponte_fd(args[0], linha, "ioctl");
        unsigned long req = (unsigned long)ponte_int(args[1], linha, "ioctl");
        if (args[2].t == V_INT || args[2].t == V_BIG || args[2].t == V_FLOAT) {
            long long v = ponte_int(args[2], linha, "ioctl");
            int r = ioctl(fd, req, (void *)(uintptr_t)v);
            if (r < 0) ponte_erro(linha, "ioctl", NULL);
            return v_int(r);
        }
        if (args[2].t != V_STR) die(linha, "ioctl(): o buffer precisa ser texto binario (ou um inteiro)");
        int tam = str_tam(args[2].s);
        if (tam < 1 || tam > PONTE_MAX_BUF) { char b[128]; snprintf(b, sizeof b, "ioctl(): tamanho do buffer fora do limite (1 a %d)", PONTE_MAX_BUF); die(linha, b); }
        char *buf = xmalloc((size_t)tam); memcpy(buf, args[2].s, (size_t)tam);
        int r = ioctl(fd, req, buf);
        if (r < 0) { int e = errno; free(buf); errno = e; ponte_erro(linha, "ioctl", NULL); }
        char *s = str_alloc((size_t)tam); memcpy(s, buf, (size_t)tam); free(buf);
        return v_str(s);
    }
    if (strcmp(nome, "ioctl_ref") == 0) {
        if (nargs != 4) die(linha, "ioctl_ref() espera descritor, numero, buffer e a lista de correcoes [[desloc_ptr, desloc_alvo], ...]");
        int fd = ponte_fd(args[0], linha, "ioctl_ref");
        unsigned long req = (unsigned long)ponte_int(args[1], linha, "ioctl_ref");
        if (args[2].t != V_STR) die(linha, "ioctl_ref(): o buffer precisa ser texto binario");
        if (args[3].t != V_LIST) die(linha, "ioctl_ref(): as correcoes sao uma lista de pares [desloc_ptr, desloc_alvo]");
        int tam = str_tam(args[2].s);
        if (tam < 1 || tam > PONTE_MAX_BUF) { char b[128]; snprintf(b, sizeof b, "ioctl_ref(): tamanho do buffer fora do limite (1 a %d)", PONTE_MAX_BUF); die(linha, b); }
        char *buf = xmalloc((size_t)tam); memcpy(buf, args[2].s, (size_t)tam);
        for (int i = 0; i < args[3].lista->n; i++) {
            Valor par = args[3].lista->itens[i];
            if (par.t != V_LIST || par.lista->n != 2) { free(buf); die(linha, "ioctl_ref(): cada correcao e um par [desloc_ptr, desloc_alvo]"); }
            long long dp = ponte_int(par.lista->itens[0], linha, "ioctl_ref");
            long long da = ponte_int(par.lista->itens[1], linha, "ioctl_ref");
            if (dp < 0 || dp + 8 > tam || da < 0 || da > tam) {
                char b[256]; snprintf(b, sizeof b, "ioctl_ref(): correcao fora do buffer (ptr=%lld, alvo=%lld, buffer=%d bytes)", dp, da, tam);
                free(buf); die(linha, b);
            }
            uint64_t endereco = (uint64_t)(uintptr_t)(buf + da);
            memcpy(buf + dp, &endereco, 8);
        }
        int r = ioctl(fd, req, buf);
        if (r < 0) { int e = errno; free(buf); errno = e; ponte_erro(linha, "ioctl_ref", NULL); }
        char *s = str_alloc((size_t)tam); memcpy(s, buf, (size_t)tam); free(buf);
        return v_str(s);
    }
    if (strcmp(nome, "empacotar") == 0) {
        if (nargs < 1) die(linha, "empacotar() espera o formato e os valores");
        if (args[0].t != V_STR) die(linha, "empacotar(): o formato precisa ser texto");
        FmtItem itens[64]; int be = 0; long total = 0;
        int ni = ponte_fmt_parse(args[0].s, linha, itens, 64, &be, &total);
        char *s = str_alloc((size_t)total);
        unsigned char *dst = (unsigned char *)s;
        int argi = 1;
        for (int i = 0; i < ni; i++) {
            FmtItem *it = &itens[i];
            int tam_item = ponte_fmt_tam_item(it);
            if (it->codigo == 'x') { memset(dst, 0, (size_t)tam_item); dst += tam_item; continue; }
            if (it->codigo == 's') {
                if (argi >= nargs) { valor_decref(v_str(s)); die(linha, "empacotar(): faltam valores para o formato"); }
                Valor v = args[argi++];
                if (v.t != V_STR) { valor_decref(v_str(s)); die(linha, "empacotar(): campo 's' espera texto"); }
                int disp = str_tam(v.s);
                if (disp > it->conta) { char b[128]; snprintf(b, sizeof b, "empacotar(): texto de %d bytes nao cabe no campo '%ds'", disp, it->conta); valor_decref(v_str(s)); die(linha, b); }
                memcpy(dst, v.s, (size_t)disp);
                memset(dst + disp, 0, (size_t)(it->conta - disp));
                dst += tam_item;
                continue;
            }
            int bytes = tam_item / it->conta;
            for (int k = 0; k < it->conta; k++) {
                if (argi >= nargs) { valor_decref(v_str(s)); die(linha, "empacotar(): faltam valores para o formato"); }
                if (it->codigo == 'Q') {
                    unsigned long long uq = ponte_u64(args[argi++], linha, "empacotar");
                    ponte_gravar_num(dst, uq, bytes, be);
                    dst += bytes;
                    continue;
                }
                long long v = ponte_int(args[argi++], linha, "empacotar");
                unsigned long long u;
                switch (it->codigo) {
                    case 'b': if (v < -128 || v > 127) { valor_decref(v_str(s)); die(linha, "empacotar(): valor fora da faixa de 'b' (-128 a 127)"); } u = (unsigned long long)(signed char)v; break;
                    case 'B': if (v < 0 || v > 255) { valor_decref(v_str(s)); die(linha, "empacotar(): valor fora da faixa de 'B' (0 a 255)"); } u = (unsigned long long)v; break;
                    case 'h': if (v < -32768 || v > 32767) { valor_decref(v_str(s)); die(linha, "empacotar(): valor fora da faixa de 'h'"); } u = (unsigned long long)(short)v; break;
                    case 'H': if (v < 0 || v > 65535) { valor_decref(v_str(s)); die(linha, "empacotar(): valor fora da faixa de 'H' (0 a 65535)"); } u = (unsigned long long)v; break;
                    case 'i': if (v < -2147483648LL || v > 2147483647LL) { valor_decref(v_str(s)); die(linha, "empacotar(): valor fora da faixa de 'i'"); } u = (unsigned long long)(int)v; break;
                    case 'I': if (v < 0 || v > 4294967295LL) { valor_decref(v_str(s)); die(linha, "empacotar(): valor fora da faixa de 'I'"); } u = (unsigned long long)v; break;
                    case 'q': u = (unsigned long long)v; break;
                    default:  u = (unsigned long long)v; break; // 'Q'
                }
                ponte_gravar_num(dst, u, bytes, be);
                dst += bytes;
            }
        }
        if (argi != nargs) { valor_decref(v_str(s)); die(linha, "empacotar(): valores demais para o formato"); }
        return v_str(s);
    }
    if (strcmp(nome, "desempacotar") == 0) {
        if (nargs < 2 || nargs > 3) die(linha, "desempacotar() espera formato, bytes e um deslocamento inicial opcional");
        if (args[0].t != V_STR) die(linha, "desempacotar(): o formato precisa ser texto");
        if (args[1].t != V_STR) die(linha, "desempacotar(): os bytes precisam ser texto binario");
        FmtItem itens[64]; int be = 0; long total = 0;
        int ni = ponte_fmt_parse(args[0].s, linha, itens, 64, &be, &total);
        int disp = str_tam(args[1].s);
        long inicio = nargs == 3 ? (long)ponte_int(args[2], linha, "desempacotar") : 0;
        if (inicio < 0 || inicio > disp) die(linha, "desempacotar(): deslocamento inicial fora dos bytes");
        if (inicio + total > disp) die(linha, "desempacotar(): bytes insuficientes para o formato");
        const unsigned char *src = (const unsigned char *)args[1].s + inicio;
        Valor out = v_lista();
        for (int i = 0; i < ni; i++) {
            FmtItem *it = &itens[i];
            int tam_item = ponte_fmt_tam_item(it);
            if (it->codigo == 'x') { src += tam_item; continue; }
            if (it->codigo == 's') { lista_add_owned(out, v_str(xstrndup((const char *)src, (size_t)it->conta))); src += tam_item; continue; }
            int bytes = tam_item / it->conta;
            for (int k = 0; k < it->conta; k++) {
                unsigned long long u = ponte_ler_num(src, bytes, be);
                src += bytes;
                switch (it->codigo) {
                    case 'b': lista_add_owned(out, v_int((signed char)u)); break;
                    case 'B': lista_add_owned(out, v_int((long long)u)); break;
                    case 'h': lista_add_owned(out, v_int((short)u)); break;
                    case 'H': lista_add_owned(out, v_int((long long)u)); break;
                    case 'i': lista_add_owned(out, v_int((int)u)); break;
                    case 'I': lista_add_owned(out, v_int((long long)u)); break;
                    case 'q': lista_add_owned(out, v_int((long long)u)); break;
                    default:  lista_add_owned(out, ponte_big_de_u64(u)); break; // 'Q'
                }
            }
        }
        return out;
    }
    if (strcmp(nome, "poll") == 0) {
        if (nargs != 2) die(linha, "poll() espera a lista de descritores e o timeout em ms (-1 = sem pressa)");
        if (args[0].t != V_LIST) die(linha, "poll(): o primeiro argumento e uma lista de descritores");
        long long tmo = ponte_int(args[1], linha, "poll");
        if (tmo < -1 || tmo > 3600000) die(linha, "poll(): timeout fora do limite (-1 a 3600000 ms)");
        int n = args[0].lista->n;
        if (n > PONTE_MAX_FDS) die(linha, "poll(): descritores demais");
        struct pollfd pf[PONTE_MAX_FDS];
        long long handles[PONTE_MAX_FDS];
        for (int i = 0; i < n; i++) {
            pf[i].fd = ponte_fd(args[0].lista->itens[i], linha, "poll");
            pf[i].events = POLLIN | POLLPRI;
            pf[i].revents = 0;
            handles[i] = args[0].lista->itens[i].i;
        }
        int r;
        do { r = poll(pf, (nfds_t)n, (int)tmo); } while (r < 0 && errno == EINTR);
        if (r < 0) ponte_erro(linha, "poll", NULL);
        Valor out = v_lista();
        for (int i = 0; i < n; i++)
            if (pf[i].revents & (POLLIN | POLLPRI | POLLHUP | POLLERR))
                lista_add_owned(out, v_int(handles[i]));
        return out;
    }
    if (strcmp(nome, "soquete") == 0) {
        if (nargs < 3 || nargs > 4) die(linha, "soquete() espera dominio, tipo, protocolo e grupos opcionais (netlink)");
        int familia, tipo;
        if (args[0].t == V_STR) {
            if (strcmp(args[0].s, "netlink") == 0) familia = AF_NETLINK;
            else if (strcmp(args[0].s, "unix") == 0) familia = AF_UNIX;
            else if (strcmp(args[0].s, "ipv4") == 0) familia = AF_INET;
            else if (strcmp(args[0].s, "ipv6") == 0) familia = AF_INET6;
            else if (strcmp(args[0].s, "pacote") == 0) familia = AF_PACKET;
            else die_fmt(linha, "soquete(): dominio desconhecido: %s (use netlink, unix, ipv4, ipv6 ou pacote)", args[0].s);
        } else familia = (int)ponte_int(args[0], linha, "soquete");
        if (args[1].t == V_STR) {
            if (strcmp(args[1].s, "datagrama") == 0) tipo = SOCK_DGRAM;
            else if (strcmp(args[1].s, "fluxo") == 0) tipo = SOCK_STREAM;
            else if (strcmp(args[1].s, "bruto") == 0) tipo = SOCK_RAW;
            else die_fmt(linha, "soquete(): tipo desconhecido: %s (use datagrama, fluxo ou bruto)", args[1].s);
        } else tipo = (int)ponte_int(args[1], linha, "soquete");
        int proto = (int)ponte_int(args[2], linha, "soquete");
        int fd = socket(familia, tipo, proto);
        if (fd < 0) ponte_erro(linha, "soquete", NULL);
        if (nargs == 4) {
            long long grupos = ponte_int(args[3], linha, "soquete");
            if (familia != AF_NETLINK) { close(fd); die(linha, "soquete(): grupos so se aplicam ao dominio netlink"); }
            struct ponte_nl_addr sa; memset(&sa, 0, sizeof sa);
            sa.familia = AF_NETLINK; sa.grupos = (uint32_t)grupos; sa.pid = 0;
            if (bind(fd, (struct sockaddr *)&sa, sizeof sa) < 0) { int e = errno; close(fd); errno = e; ponte_erro(linha, "soquete", "bind netlink"); }
        }
        int h = ponte_registrar(fd);
        if (h == 0) { close(fd); die(linha, "soquete(): tabela de descritores cheia (64 abertos)"); }
        return v_int(h);
    }
    // --- GUI (v9.x, so no motor C): janela/rotulo/botao/mostrar/
    // fechar/posicao/imagem + campo/ao_enviar/valor/lista/adicionar_item/
    // mudar_texto/temporizador ---
    if (strcmp(nome, "janela") == 0) {
        if (nargs != 3) die(linha, "janela() espera 3 argumentos: titulo, largura, altura");
        gui_abrir(linha);
        char *titulo = fmt(args[0]);
        int larg = (int)como_float(args[1]), alt = (int)como_float(args[2]);
        if (larg <= 0 || alt <= 0) { valor_decref(v_str(titulo)); die(linha, "janela(): largura e altura precisam ser positivas"); }
        // v9.12 (build125): reaproveita a primeira vaga de
        // janela ja FECHADA antes de consumir uma vaga nova
        // (mesma correcao da v9.11 para os temporizadores).
        // O identificador da janela e a posicao na tabela + 1,
        // entao a vaga reaproveitada devolve o mesmo numero
        // da janela fechada - quem guardava o numero antigo
        // ja nao podia usa-lo (gui_pegar exige ativa), e o
        // padrao de remontagem descarta os numeros velhos.
        int jan_idx = -1;
        for (int i = 0; i < gui_n_janelas; i++)
            if (!gui_janelas[i].ativa) { jan_idx = i; break; }
        if (jan_idx < 0) {
            if (gui_n_janelas >= GUI_MAX_JANELAS) { valor_decref(v_str(titulo)); die(linha, "janela(): limite de janelas atingido"); }
            jan_idx = gui_n_janelas++;
        }
        GuiJanela *j = &gui_janelas[jan_idx];
        memset(j, 0, sizeof *j);
        int tela = DefaultScreen(gui_dpy);
        j->xwin = XCreateSimpleWindow(gui_dpy, RootWindow(gui_dpy, tela), 0, 0, larg, alt, 1, gui_cor_borda, gui_cor_fundo);
        j->fundo = gui_cor_fundo; j->larg = larg; j->alt = alt;   // v9.17 (M1): p/ o buffer dos rotulos
        char *titulo_l1 = gui_latin1(titulo);
        XStoreName(gui_dpy, j->xwin, titulo_l1);
        valor_decref(v_str(titulo_l1));
        // Classe WM fixa: gerenciadores de janela (o IceWM do
        // Propria OS) reconhecem as janelas da Propria por ela e
        // podem trata-las como paineis via winoptions (sem barra de
        // titulo nem borda).
        { XClassHint ch = { (char *)"propria-gui", (char *)"PropriaGUI" };
          XSetClassHint(gui_dpy, j->xwin, &ch); }
        XSelectInput(gui_dpy, j->xwin, ExposureMask | StructureNotifyMask);
        XSetWMProtocols(gui_dpy, j->xwin, &gui_wm_delete, 1);
        j->titulo = titulo;   // fica com a referencia do fmt()
        j->ativa = 1;
        // Janela criada de dentro de um retorno de chamada, com o laco
        // ja rodando: exibe na hora (v9.1).
        if (gui_alguma_aberta()) gui_exibir(j);
        return v_int(jan_idx + 1);
    }
    if (strcmp(nome, "rotulo") == 0 || strcmp(nome, "rotulo_cor") == 0) {
        int com_cor = (strcmp(nome, "rotulo_cor") == 0);
        if (!com_cor && nargs != 4) die(linha, "rotulo() espera 4 argumentos: janela, texto, x, y");
        if (com_cor && nargs != 5) die(linha, "rotulo_cor() espera 5 argumentos: janela, texto, x, y, cor_texto");
        gui_abrir(linha);
        GuiJanela *j = gui_pegar(args[0], linha, com_cor ? "rotulo_cor" : "rotulo");
        if (j->n_widgets >= GUI_MAX_WIDGETS) die(linha, "rotulo(): limite de elementos na janela");
        GuiWidget *w = &j->widgets[j->n_widgets];
        memset(w, 0, sizeof *w);
        w->tipo = 1;
        w->id = gui_prox_id++;
        w->selecionado = -1;
        w->x = (int)como_float(args[2]); w->y = (int)como_float(args[3]);
        w->texto = fmt(args[1]);
        if (com_cor) {
            char *cor = fmt(args[4]);
            int r, g, b;
            if (cor[0]) {
                w->tem_cor_texto = 1;
                w->cor_texto = gui_cor(cor, gui_cor_texto);
                snprintf(w->hex_texto, sizeof w->hex_texto, "%s", cor);
                if (gui_parse_hex(cor, &r, &g, &b)) { w->bg_r = r; w->bg_g = g; w->bg_b = b; }
            }
            valor_decref(v_str(cor));
        }
        w->larg = gui_larg_texto(w->texto);
        w->alt = gui_ascent() + gui_descent();
        j->n_widgets++;
        return v_int(w->id);
    }
    // --- GUI v9.14 (Luna): caixa(), gradiente() e
    // caixa_arredondada() - fundos desenhados na janela
    // (xwin = 0), atras dos rotulos, na ordem de criacao
    // (o mesmo contrato do cartao da v9.8). ---
    if (strcmp(nome, "caixa") == 0) {
        if (nargs != 6) die(linha, "caixa() espera 6 argumentos: janela, x, y, largura, altura, cor");
        gui_abrir(linha);
        GuiJanela *j = gui_pegar(args[0], linha, "caixa");
        if (j->n_widgets >= GUI_MAX_WIDGETS) die(linha, "caixa(): limite de elementos na janela");
        int larg = (int)como_float(args[3]), alt = (int)como_float(args[4]);
        if (larg <= 0 || alt <= 0) die(linha, "caixa(): largura e altura precisam ser positivas");
        GuiWidget *w = &j->widgets[j->n_widgets++];
        memset(w, 0, sizeof *w);
        w->tipo = 9;
        w->id = gui_prox_id++;
        w->selecionado = -1;
        w->x = (int)como_float(args[1]); w->y = (int)como_float(args[2]);
        w->larg = larg; w->alt = alt;
        char *cor = fmt(args[5]);
        w->cor_fundo = gui_cor(cor, gui_cor_fundo);
        w->tem_cor_fundo = 1;
        valor_decref(v_str(cor));
        if (j->mostrada) { gui_desenhar_rotulos(j); XFlush(gui_dpy); }
        return v_int(w->id);
    }
    if (strcmp(nome, "gradiente") == 0) {
        if (nargs != 7) die(linha, "gradiente() espera 7 argumentos: janela, x, y, largura, altura, cor_topo, cor_base");
        gui_abrir(linha);
        GuiJanela *j = gui_pegar(args[0], linha, "gradiente");
        if (j->n_widgets >= GUI_MAX_WIDGETS) die(linha, "gradiente(): limite de elementos na janela");
        int larg = (int)como_float(args[3]), alt = (int)como_float(args[4]);
        if (larg <= 0 || alt <= 0) die(linha, "gradiente(): largura e altura precisam ser positivas");
        char *ct = fmt(args[5]); char *cb = fmt(args[6]);
        int r1, g1, b1, r2, g2, b2;
        if (!gui_parse_hex(ct, &r1, &g1, &b1) || !gui_parse_hex(cb, &r2, &g2, &b2)) {
            valor_decref(v_str(ct)); valor_decref(v_str(cb));
            die(linha, "gradiente(): as cores precisam ser hex \"#rrggbb\"");
        }
        GuiWidget *w = &j->widgets[j->n_widgets++];
        memset(w, 0, sizeof *w);
        w->tipo = 10;
        w->id = gui_prox_id++;
        w->selecionado = -1;
        w->x = (int)como_float(args[1]); w->y = (int)como_float(args[2]);
        w->larg = larg; w->alt = alt;
        w->bg_r = r1; w->bg_g = g1; w->bg_b = b1;
        w->bg2_r = r2; w->bg2_g = g2; w->bg2_b = b2;
        w->cor_fundo = gui_cor(ct, gui_cor_fundo);
        w->cor_fundo2 = gui_cor(cb, gui_cor_fundo);
        w->tem_cor_fundo = 1;
        valor_decref(v_str(ct)); valor_decref(v_str(cb));
        if (j->mostrada) { gui_desenhar_rotulos(j); XFlush(gui_dpy); }
        return v_int(w->id);
    }
    if (strcmp(nome, "caixa_arredondada") == 0) {
        if (nargs != 8) die(linha, "caixa_arredondada() espera 8 argumentos: janela, x, y, largura, altura, raio, cor_fundo, cor_borda");
        gui_abrir(linha);
        GuiJanela *j = gui_pegar(args[0], linha, "caixa_arredondada");
        if (j->n_widgets >= GUI_MAX_WIDGETS) die(linha, "caixa_arredondada(): limite de elementos na janela");
        int larg = (int)como_float(args[3]), alt = (int)como_float(args[4]);
        if (larg <= 0 || alt <= 0) die(linha, "caixa_arredondada(): largura e altura precisam ser positivas");
        int raio = (int)como_float(args[5]); if (raio < 0) raio = 0;
        GuiWidget *w = &j->widgets[j->n_widgets++];
        memset(w, 0, sizeof *w);
        w->tipo = 11;
        w->id = gui_prox_id++;
        w->selecionado = -1;
        w->x = (int)como_float(args[1]); w->y = (int)como_float(args[2]);
        w->larg = larg; w->alt = alt;
        w->raio = raio;
        char *cf = fmt(args[6]); char *cb = fmt(args[7]);
        w->cor_fundo = gui_cor(cf, gui_cor_fundo);
        w->tem_cor_fundo = 1;
        if (cb[0]) { w->cor_borda = gui_cor(cb, gui_cor_borda); w->tem_cor_borda = 1; }
        valor_decref(v_str(cf)); valor_decref(v_str(cb));
        if (j->mostrada) { gui_desenhar_rotulos(j); XFlush(gui_dpy); }
        return v_int(w->id);
    }
    if (strcmp(nome, "botao") == 0 || strcmp(nome, "botao_cor") == 0) {
        int com_cor = (strcmp(nome, "botao_cor") == 0);
        // v9.14: botao_cor tem DUAS formas - a curta (7 args,
        // tamanho automatico como o botao) e a do pacote Luna
        // do dono (9 args, com largura/altura explicitas:
        // janela, texto, x, y, largura, altura, cor_fundo,
        // cor_texto, funcao). Os apps dele usam a de 9.
        int icb = com_cor ? (nargs == 9 ? 8 : 6) : 4;
        if (!com_cor && nargs != 5) die(linha, "botao() espera 5 argumentos: janela, texto, x, y, funcao");
        if (com_cor && nargs != 7 && nargs != 9) die(linha, "botao_cor() espera 7 ou 9 argumentos: janela, texto, x, y, [largura, altura,] cor_fundo, cor_texto, funcao");
        gui_abrir(linha);
        GuiJanela *j = gui_pegar(args[0], linha, com_cor ? "botao_cor" : "botao");
        if (args[icb].t != V_STR) die(linha, "botao(): o ultimo argumento precisa ser o nome da funcao (texto ou identificador)");
        if (!achar_funcao(args[icb].s)) die_fmt(linha, "botao(): funcao nao definida: %s", args[icb].s);
        if (j->n_widgets >= GUI_MAX_WIDGETS) die(linha, "botao(): limite de elementos na janela");
        char *texto = fmt(args[1]);
        unsigned long cor_f = gui_cor_botao, cor_t = gui_cor_texto;
        int br = 0, bg = 0, bb = 0, tem_f = 0;
        char hex[32] = "";
        if (com_cor) {
            char *cf = fmt(args[icb - 2]); char *ct = fmt(args[icb - 1]);
            cor_f = gui_cor(cf, gui_cor_botao);
            if (gui_parse_hex(cf, &br, &bg, &bb)) tem_f = 1;
            cor_t = gui_cor(ct, gui_cor_texto);
            snprintf(hex, sizeof hex, "%s", ct);
            valor_decref(v_str(cf)); valor_decref(v_str(ct));
        }
        GuiWidget *w = &j->widgets[j->n_widgets];
        memset(w, 0, sizeof *w);
        w->tipo = 2;
        w->x = (int)como_float(args[2]); w->y = (int)como_float(args[3]);
        if (com_cor && nargs == 9) {
            w->larg = (int)como_float(args[4]);
            w->alt = (int)como_float(args[5]);
        } else {
            w->larg = gui_larg_texto(texto) + 28; if (w->larg < 80) w->larg = 80;
            w->alt = 30;
        }
        w->id = gui_prox_id++;
        w->selecionado = -1;
        w->cor_fundo = cor_f; w->cor_texto = cor_t;
        w->tem_cor_fundo = tem_f;
        w->tem_cor_texto = (com_cor && hex[0]) ? 1 : 0;
        w->bg_r = br; w->bg_g = bg; w->bg_b = bb;
        snprintf(w->hex_texto, sizeof w->hex_texto, "%s", hex);
        w->xwin = XCreateSimpleWindow(gui_dpy, j->xwin, w->x, w->y, w->larg, w->alt, 1, gui_cor_borda, com_cor ? cor_f : gui_cor_botao);
        // v9.17 (build134, M2+M3): Enter/Leave INCONDICIONAIS
        // (antes o botao simples nao os recebia: sem hover e
        // sem dica). O cursor de mao marca o botao clicavel.
        XSelectInput(gui_dpy, w->xwin, ExposureMask | ButtonPressMask | ButtonReleaseMask | EnterWindowMask | LeaveWindowMask);
        (void)com_cor;
        if (gui_cursor_mao) XDefineCursor(gui_dpy, w->xwin, gui_cursor_mao);
        w->texto = texto;
        w->callback = xstrdup(args[icb].s);
        j->n_widgets++;
        if (j->mostrada) XMapWindow(gui_dpy, w->xwin);
        return v_int(w->id);
    }
    if (strcmp(nome, "mostrar") == 0) {
        if (nargs != 1) die(linha, "mostrar() espera 1 argumento: a janela");
        gui_abrir(linha);
        gui_mostrar(args[0], linha);
        return v_nulo();
    }
    if (strcmp(nome, "fechar") == 0) {
        if (nargs != 1) die(linha, "fechar() espera 1 argumento: a janela");
        gui_abrir(linha);
        gui_fechar(args[0], linha);
        return v_nulo();
    }
    // --- GUI passo 3 (v9.2): posicao() move a janela para (x, y) da
    // tela. Sem ela, toda janela nascia em (0, 0) e a barra do
    // desktop nao tinha como ficar no rodape. Vale antes do mostrar
    // (configura onde a janela vai aparecer) e com a janela aberta
    // (move na hora). So inteiros - nenhuma alocacao envolvida. ---
    if (strcmp(nome, "posicao") == 0) {
        if (nargs != 3) die(linha, "posicao() espera 3 argumentos: janela, x, y");
        gui_abrir(linha);
        GuiJanela *j = gui_pegar(args[0], linha, "posicao");
        int x = (int)como_float(args[1]), y = (int)como_float(args[2]);
        XMoveWindow(gui_dpy, j->xwin, x, y);
        // Sem isto, gerenciadores (o IceWM) ignoram a posicao pedida
        // e colocam a janela no canto: USPosition declara que a
        // posicao foi especificada pelo programa (v9.4, Propria UX).
        {
            Window raiz; int gx, gy; unsigned int gl, ga, gb, gp;
            XSizeHints *dicas = XAllocSizeHints();
            if (dicas && XGetGeometry(gui_dpy, j->xwin, &raiz, &gx, &gy, &gl, &ga, &gb, &gp)) {
                dicas->flags = USPosition | PSize;
                dicas->x = x; dicas->y = y;
                dicas->width = (int)gl; dicas->height = (int)ga;
                XSetWMNormalHints(gui_dpy, j->xwin, dicas);
                XFree(dicas);
            }
        }
        XFlush(gui_dpy);
        return v_nulo();
    }
    // --- GUI v9.4 (Propria UX): tela() devolve {largura, altura}
    // reais da tela (root window via Xlib) - a sessao calcula toda
    // a geometria a partir daqui, sem tamanho fixo. ---
    if (strcmp(nome, "tela") == 0) {
        if (nargs != 0) die(linha, "tela() nao espera argumentos");
        gui_abrir(linha);
        int tela = DefaultScreen(gui_dpy);
        Valor d = v_dicio();
        { Valor v = v_int(DisplayWidth(gui_dpy, tela)); dicio_set(d, "largura", v); valor_decref(v); }
        { Valor v = v_int(DisplayHeight(gui_dpy, tela)); dicio_set(d, "altura", v); valor_decref(v); }
        return d;
    }
    // --- GUI v9.4: tema(fundo, botao, texto) troca a paleta (hex
    // "#rrggbb") usada na criacao dos elementos SEGUINTES e nos
    // redesenhos; a borda acompanha a cor do texto. Chamar antes de
    // criar as janelas (a sessao le a config e chama no inicio). ---
    if (strcmp(nome, "tema") == 0) {
        if (nargs != 3) die(linha, "tema() espera 3 argumentos: fundo, botao, texto (hex)");
        gui_abrir(linha);
        char *f0 = fmt(args[0]); char *b0 = fmt(args[1]); char *t0 = fmt(args[2]);
        gui_cor_fundo = gui_cor(f0, gui_cor_fundo);
        // v9.8: o RGB do fundo alimentava a mistura do alfa dos
        // PNG; v9.15: so o fallback opaco o lia; v9.16: idem -
        // so o fallback sem SHAPE mistura contra ele (o plano
        // B desenha a cor crua e recorta pela mascara).
        if (f0[0] == '#' && strlen(f0) == 7) {
            unsigned int r = 0, g = 0, b = 0;
            if (sscanf(f0 + 1, "%02x%02x%02x", &r, &g, &b) == 3) {
                gui_fundo_r = (int)r; gui_fundo_g = (int)g; gui_fundo_b = (int)b;
            }
        }
        gui_cor_botao = gui_cor(b0, gui_cor_botao);
        gui_cor_texto = gui_cor(t0, gui_cor_texto);
        gui_cor_borda = gui_cor(t0, gui_cor_borda);
        snprintf(gui_tema_texto, sizeof gui_tema_texto, "%s", t0);
        if (gui_xft_fonte) gui_xft_recor();
        valor_decref(v_str(f0)); valor_decref(v_str(b0)); valor_decref(v_str(t0));
        return v_nulo();
    }
    // --- GUI v9.4: painel(janela) marca a janela como BARRA da
    // sessao: classe WM propria-barra/PropriaBarra e tipo
    // (a camada Dock vem do winoptions pela classe). E a
    // identidade distinta que faltava:
    // o IceWM trata SO a barra como dock (winoptions), e as janelas
    // de app (PropriaGUI) ficam fora da camada dock - a barra nao
    // sai mais do rodape quando um app abre. Chamar logo apos
    // janela(), antes do mostrar(). ---
    if (strcmp(nome, "painel") == 0) {
        if (nargs != 1) die(linha, "painel() espera 1 argumento: a janela");
        gui_abrir(linha);
        GuiJanela *j = gui_pegar(args[0], linha, "painel");
        { XClassHint ch = { (char *)"propria-barra", (char *)"PropriaBarra" };
          XSetClassHint(gui_dpy, j->xwin, &ch); }
        // NAO marcamos _NET_WM_WINDOW_TYPE_DOCK: medido no QEMU, o
        // IceWM reposiciona janelas com esse tipo para a borda
        // SUPERIOR, ignorando a posicao pedida. A camada Dock da
        // barra vem do winoptions do IceWM (classe PropriaBarra),
        // como na Etapa 1 - e a posicao vale pelo USPosition.
        XFlush(gui_dpy);
        return v_nulo();
    }
    // --- GUI v9.5: area_clique(janela, x, y, largura, altura,
    // funcao, argumento) cria uma regiao clicavel INVISIVEL sobre
    // a janela: uma janela filha InputOnly (nao desenha nada, nao
    // cobre os irmaos) que escuta o ponteiro; ao clique, chama
    // a funcao com o argumento (convertido para texto). Desde a
    // v9.10 ela tambem entrega o arrastar e o soltar ao mesmo
    // callback (clique_tipo() distingue). Serve para
    // dar alvo grande ao que esta desenhado por baixo dela - a
    // linha inteira de um item de menu (icone + rotulo), nao so o
    // icone de 32x32. Criar a area DEPOIS do desenho que ela cobre:
    // entre irmaos, quem nasce por ultimo fica por cima. ---
    if (strcmp(nome, "area_clique") == 0) {
        if (nargs != 7 && nargs != 8) die(linha, "area_clique() espera 7 ou 8 argumentos: janela, x, y, largura, altura, funcao, argumento[, cor_hover]");
        gui_abrir(linha);
        GuiJanela *j = gui_pegar(args[0], linha, "area_clique");
        if (args[5].t != V_STR) die(linha, "area_clique(): o sexto argumento precisa ser o nome da funcao (texto ou identificador)");
        if (!achar_funcao(args[5].s)) die_fmt(linha, "area_clique(): funcao nao definida: %s", args[5].s);
        if (j->n_widgets >= GUI_MAX_WIDGETS) die(linha, "area_clique(): limite de elementos na janela");
        int larg = (int)como_float(args[3]), alt = (int)como_float(args[4]);
        if (larg <= 0 || alt <= 0) die(linha, "area_clique(): largura e altura precisam ser positivas");
        GuiWidget *w = &j->widgets[j->n_widgets];
        memset(w, 0, sizeof *w);
        w->tipo = 6;
        w->id = gui_prox_id++;
        w->selecionado = -1;
        w->x = (int)como_float(args[1]); w->y = (int)como_float(args[2]);
        w->larg = larg; w->alt = alt;
        w->texto = fmt(args[6]);   // fica com a referencia: e o argumento do clique
        w->callback = xstrdup(args[5].s);
        if (nargs == 8) {
            // v9.14 (Luna): cor_hover opcional - a area ganha
            // realce arredondado no hover/pressionado (desenho
            // do pai em gui_desenhar_rotulos).
            char *ch = fmt(args[7]);
            if (ch[0]) { w->cor_fundo = gui_cor(ch, gui_cor_botao); w->tem_cor_fundo = 1; }
            valor_decref(v_str(ch));
        }
        {
            XSetWindowAttributes at;
            memset(&at, 0, sizeof at);
            // v9.10: alem do pressionar, a area escuta o
            // SOLTAR e o ARRASTAR com o botao 1 segurado - e o
            // que permite selecao de texto por arrasto nos
            // apps (a conversa da IA). A captura implicita do
            // X11 (o pressionar numa janela segura os eventos
            // seguintes ate o soltar) garante que o arrastar e
            // o soltar cheguem a ESTA area mesmo se o ponteiro
            // sair dela no meio do gesto.
            at.event_mask = ButtonPressMask | ButtonReleaseMask | Button1MotionMask | EnterWindowMask | LeaveWindowMask;
            // v9.17 (build134, M2): a area e clicavel - cursor
            // de mao (a mascara CWCursor entra na criacao).
            at.cursor = gui_cursor_mao;
            w->xwin = XCreateWindow(gui_dpy, j->xwin, w->x, w->y,
                                    (unsigned)larg, (unsigned)alt, 0, 0,
                                    InputOnly, CopyFromParent,
                                    CWEventMask | (gui_cursor_mao ? CWCursor : 0), &at);
        }
        j->n_widgets++;
        if (j->mostrada) XMapWindow(gui_dpy, w->xwin);
        return v_int(w->id);
    }
    // --- GUI v9.9 (build119): clique_botao() devolve o botao do
    // mouse do ultimo clique despachado nesta sessao de GUI
    // (1 = esquerdo, 2 = meio, 3 = direito). Dentro de um
    // callback de clique (botao/area_clique/imagem/lista), ele
    // diz QUAL botao gerou ESTE clique: o despacho grava o valor
    // antes de chamar o callback. Fora de um clique, devolve o
    // botao do clique mais recente (1 no inicio). ---
    // --- GUI v9.18 (2.18): erros_x() devolve quantos erros X o
    // handler proprio contou e ignorou desde a abertura da
    // tela (v9.14: erro X nao mata mais o processo, mas a
    // contagem vivia sem leitor). Sem tela aberta, devolve 0.
    if (strcmp(nome, "erros_x") == 0) {
        if (nargs != 0) die(linha, "erros_x() nao espera argumentos");
        return v_int(gui_erros_x);
    }
    if (strcmp(nome, "clique_botao") == 0) {
        if (nargs != 0) die(linha, "clique_botao() nao espera argumentos");
        return v_int(gui_ultimo_botao);
    }
    // --- GUI v9.10 (build125): clique_x()/clique_y()/
    // clique_tipo() expoem o ultimo evento de ponteiro numa
    // area_clique: as coordenadas (relativas a janela da area)
    // e o tipo (1 = pressionar, 2 = arrastar, 3 = soltar;
    // 0 = nenhum evento ainda). Dentro do callback da area,
    // eles descrevem ESTE evento - o despacho grava os valores
    // antes de chamar, como o clique_botao(). Sao a base da
    // selecao de texto por arrasto e do clique posicionado
    // (ex.: na trilha da barra de rolagem). ---
    if (strcmp(nome, "clique_x") == 0) {
        if (nargs != 0) die(linha, "clique_x() nao espera argumentos");
        return v_int(gui_ultimo_x);
    }
    if (strcmp(nome, "clique_y") == 0) {
        if (nargs != 0) die(linha, "clique_y() nao espera argumentos");
        return v_int(gui_ultimo_y);
    }
    if (strcmp(nome, "clique_tipo") == 0) {
        if (nargs != 0) die(linha, "clique_tipo() nao espera argumentos");
        return v_int(gui_ultimo_tipo);
    }
    // --- GUI v9.10 (build125): medir_texto(texto) devolve a
    // largura REAL do texto em pixels, na fonte corrente da
    // GUI - a MESMA medicao (gui_larg_texto, Xft) que o motor
    // usa para desenhar rotulos e botoes. Ate aqui os apps
    // estimavam a largura por caractere (8 px) para quebrar
    // linhas, e a estimativa errava nas duas direcoes (linha
    // estourando o balao ou balao folgado). Com a medicao de
    // verdade, a quebra de linha e exata - e mapear um x de
    // clique para o caractere da linha vira conta, nao chute:
    // e o que a selecao por trecho da conversa da IA usa. ---
    if (strcmp(nome, "medir_texto") == 0) {
        if (nargs != 1) die(linha, "medir_texto() espera 1 argumento: texto");
        gui_abrir(linha);
        char *t = fmt(args[0]);
        int larg = gui_larg_texto(t);
        valor_decref(v_str(t));
        return v_int(larg);
    }
    // --- GUI v9.5 (EWMH): janelas_abertas() devolve a lista das
    // janelas de aplicativo da sessao, lida do _NET_CLIENT_LIST
    // da raiz: [{id, titulo, minimizada}]. Ficam de fora a barra
    // (classe PropriaBarra), os paineis da propria sessao (pelos
    // titulos "Menu Iniciar" e "Janelas") e janelas de tipo
    // DESKTOP/DOCK (o fundo do PCManFM, a barra). Sem um WM com
    // EWMH (ou sem janelas), devolve a lista vazia. ---
    if (strcmp(nome, "janelas_abertas") == 0) {
        if (nargs != 0) die(linha, "janelas_abertas() nao espera argumentos");
        gui_abrir(linha);
        Valor out = v_lista();
        int tela = DefaultScreen(gui_dpy);
        Window raiz = RootWindow(gui_dpy, tela);
        Atom a_lista = XInternAtom(gui_dpy, "_NET_CLIENT_LIST", True);
        Atom a_nome = XInternAtom(gui_dpy, "_NET_WM_NAME", True);
        Atom a_utf8 = XInternAtom(gui_dpy, "UTF8_STRING", True);
        Atom a_estado = XInternAtom(gui_dpy, "_NET_WM_STATE", True);
        Atom a_oculta = XInternAtom(gui_dpy, "_NET_WM_STATE_HIDDEN", True);
        Atom a_tipo = XInternAtom(gui_dpy, "_NET_WM_WINDOW_TYPE", True);
        Atom a_tdesktop = XInternAtom(gui_dpy, "_NET_WM_WINDOW_TYPE_DESKTOP", True);
        Atom a_tdock = XInternAtom(gui_dpy, "_NET_WM_WINDOW_TYPE_DOCK", True);
        if (a_lista != None) {
            Atom ta; int fa; unsigned long n = 0, resto = 0;
            unsigned char *dados = NULL;
            if (XGetWindowProperty(gui_dpy, raiz, a_lista, 0, 4096, False,
                                   XA_WINDOW, &ta, &fa, &n, &resto,
                                   &dados) == Success && dados) {
                Window *wins = (Window *)dados;
                for (unsigned long i = 0; i < n; i++) {
                    Window win = wins[i];
                    // A barra da sessao fica fora (classe propria).
                    {
                        XClassHint ch;
                        if (XGetClassHint(gui_dpy, win, &ch)) {
                            int barra = ch.res_class &&
                                strcmp(ch.res_class, "PropriaBarra") == 0;
                            if (ch.res_name) XFree(ch.res_name);
                            if (ch.res_class) XFree(ch.res_class);
                            if (barra) continue;
                        }
                    }
                    // Tipos DESKTOP/DOCK nao sao janelas de app.
                    if (a_tipo != None) {
                        Atom tt; int tf; unsigned long tn = 0, tr = 0;
                        unsigned char *td = NULL;
                        if (XGetWindowProperty(gui_dpy, win, a_tipo, 0, 16,
                                               False, XA_ATOM, &tt, &tf,
                                               &tn, &tr, &td) == Success && td) {
                            Atom *tipos = (Atom *)td;
                            int pula = 0;
                            for (unsigned long k = 0; k < tn; k++)
                                if (tipos[k] == a_tdesktop ||
                                    tipos[k] == a_tdock) pula = 1;
                            XFree(td);
                            if (pula) continue;
                        }
                    }
                    // Titulo: _NET_WM_NAME (UTF-8), senao o WM_NAME.
                    char *titulo = NULL;
                    if (a_nome != None && a_utf8 != None) {
                        Atom tt; int tf; unsigned long tn = 0, tr = 0;
                        unsigned char *td = NULL;
                        if (XGetWindowProperty(gui_dpy, win, a_nome, 0, 1024,
                                               False, a_utf8, &tt, &tf,
                                               &tn, &tr, &td) == Success && td) {
                            titulo = xstrdup((const char *)td);
                            XFree(td);
                        }
                    }
                    if (!titulo) {
                        char *nm = NULL;
                        if (XFetchName(gui_dpy, win, &nm) && nm) {
                            titulo = xstrdup(nm);
                            XFree(nm);
                        }
                    }
                    if (!titulo) titulo = xstrdup("");
                    // Os paineis transitorios da sessao ficam fora.
                    if (strcmp(titulo, "Menu Iniciar") == 0 ||
                        strcmp(titulo, "Janelas") == 0) {
                        valor_decref(v_str(titulo));
                        continue;
                    }
                    // Minimizada = _NET_WM_STATE contem HIDDEN.
                    int minimizada = 0;
                    if (a_estado != None && a_oculta != None) {
                        Atom tt; int tf; unsigned long tn = 0, tr = 0;
                        unsigned char *td = NULL;
                        if (XGetWindowProperty(gui_dpy, win, a_estado, 0, 32,
                                               False, XA_ATOM, &tt, &tf,
                                               &tn, &tr, &td) == Success && td) {
                            Atom *sts = (Atom *)td;
                            for (unsigned long k = 0; k < tn; k++)
                                if (sts[k] == a_oculta) minimizada = 1;
                            XFree(td);
                        }
                    }
                    Valor d = v_dicio();
                    { Valor v = v_int((long long)win); dicio_set(d, "id", v); valor_decref(v); }
                    { Valor v = v_str(titulo); dicio_set(d, "titulo", v); valor_decref(v); }
                    { Valor v = v_bool(minimizada); dicio_set(d, "minimizada", v); valor_decref(v); }
                    lista_add_owned(out, d);
                }
                XFree(dados);
            }
        }
        return out;
    }
    // --- GUI v9.5 (EWMH): ativar_janela(id) pede ao gerenciador
    // que traga a janela para a frente e a desminimize, com a
    // mensagem _NET_ACTIVE_WINDOW na raiz (fonte = aplicativo).
    // Devolve verdadeiro se o envio foi aceito; id desconhecido
    // e ignorado pelo WM. ---
    if (strcmp(nome, "ativar_janela") == 0) {
        if (nargs != 1) die(linha, "ativar_janela() espera 1 argumento: o id da janela");
        gui_abrir(linha);
        Window win = (Window)como_float(args[0]);
        int tela = DefaultScreen(gui_dpy);
        Window raiz = RootWindow(gui_dpy, tela);
        Atom a_ativa = XInternAtom(gui_dpy, "_NET_ACTIVE_WINDOW", False);
        XEvent ev;
        memset(&ev, 0, sizeof ev);
        ev.type = ClientMessage;
        ev.xclient.window = win;
        ev.xclient.message_type = a_ativa;
        ev.xclient.format = 32;
        ev.xclient.data.l[0] = 1;   // origem: aplicativo
        ev.xclient.data.l[1] = CurrentTime;
        ev.xclient.data.l[2] = 0;   // janela ativa atual: nenhuma
        // v9.18 (2.18): o retorno do XSendEvent e conferido -
        // antes ativar_janela() devolvia verdadeiro sempre.
        if (!XSendEvent(gui_dpy, raiz, False,
                        SubstructureRedirectMask | SubstructureNotifyMask, &ev))
            return v_bool(0);
        XFlush(gui_dpy);
        return v_bool(1);
    }
    // --- GUI passo 4 (v9.3): imagem(janela, caminho, x, y, largura,
    // altura[, funcao]) carrega PNG/JPEG, escala (vizinho mais
    // proximo) para a caixa e desenha. Erros (arquivo que falta,
    // formato invalido, caminho fora da base) sao erros da Propria,
    // capturaveis por tentar/erro. O 7o argumento, opcional, e o
    // nome de uma funcao chamada com o caminho quando clicam na
    // imagem (e o clique das miniaturas do app Fotos). ---
    if (strcmp(nome, "imagem") == 0) {
        if (nargs != 6 && nargs != 7) die(linha, "imagem() espera 6 ou 7 argumentos: janela, caminho, x, y, largura, altura[, funcao]");
        gui_abrir(linha);
        GuiJanela *j = gui_pegar(args[0], linha, "imagem");
        if (nargs == 7) {
            if (args[6].t != V_STR) die(linha, "imagem(): o setimo argumento precisa ser o nome da funcao (texto ou identificador)");
            if (!achar_funcao(args[6].s)) die_fmt(linha, "imagem(): funcao nao definida: %s", args[6].s);
        }
        if (j->n_widgets >= GUI_MAX_WIDGETS) die(linha, "imagem(): limite de elementos na janela");
        char *pedido = fmt(args[1]);
        char *caminho = caminho_permitido(pedido);
        if (!caminho) { valor_decref(v_str(pedido)); die(linha, "imagem(): caminho fora da pasta permitida"); }
        int larg = (int)como_float(args[4]), alt = (int)como_float(args[5]);
        if (larg <= 0 || alt <= 0) { valor_decref(v_str(caminho)); valor_decref(v_str(pedido)); die(linha, "imagem(): largura e altura precisam ser positivas"); }
        unsigned char *rgb = NULL; int iw = 0, ih = 0;
        FILE *teste_f = fopen(caminho, "rb");
        if (!teste_f) { valor_decref(v_str(caminho)); die_fmt(linha, "imagem(): arquivo nao encontrado: %s", pedido); }
        fclose(teste_f);
        int ok = gui_carregar_rgb(caminho, &rgb, &iw, &ih);
        valor_decref(v_str(caminho));
        if (!ok) { free(rgb); die_fmt(linha, "imagem(): formato de imagem invalido ou nao suportado (use PNG ou JPEG): %s", pedido); }
        // v9.15 (alfa, §4.2.2): a escala e vizinho-mais-proximo
        // como sempre, sem mudar indices - so carrega o 4o byte
        // junto. O buffer decodificado (RGBA reto) NAO e
        // premultiplicado: quem trata o alfa e a apresentacao
        // (v9.16: mascara XShape ou mistura do fallback).
        GuiWidget *w = &j->widgets[j->n_widgets];
        memset(w, 0, sizeof *w);
        w->tipo = 5;
        w->id = gui_prox_id++;
        w->selecionado = -1;
        w->x = (int)como_float(args[2]); w->y = (int)como_float(args[3]);
        w->larg = larg; w->alt = alt;
        w->texto = pedido;   // fica com a referencia: e o caminho (argumento do clique)
        if (nargs == 7) w->callback = xstrdup(args[6].s);
        int tela = DefaultScreen(gui_dpy);
        // v9.16 (alfa, PLANO B - F4-revisao §4.2.3): a escala
        // (vizinho-mais-proximo, mesmos indices de sempre)
        // guarda o RGBA escalado num buffer proprio, porque o
        // caminho de apresentacao so pode ser escolhido com o
        // alfa inteiro na mao:
        //  - NENHUM a<255 (PNG opaco, JPEG): o caminho opaco
        //    de sempre, bit a bit - a mistura com a=255 e a
        //    identidade, como era no degrau B;
        //  - algum a<255 + extensao SHAPE: PLANO B - a
        //    janela-filha e RECORTADA por mascara de 1 bit
        //    (a>=128 dentro) e os pixels guardam a cor CRUA;
        //    fora da mascara a janela nao existe e aparece o
        //    fundo real (o gradiente), sem compositor;
        //  - algum a<255 e SEM SHAPE: o fallback de sempre
        //    (mistura contra gui_fundo_* + XPutImage opaco).
        // (O degrau A/XRender do 9.15 saiu inteiro: sem
        // compositor, a janela ARGB mostrava os cantos
        // transparentes PRETOS - foto f4-02 do aceite.)
        unsigned char *escalado = malloc((size_t)larg * alt * 4);
        if (!escalado) { free(rgb); valor_decref(v_str(pedido)); die(linha, "imagem(): sem memoria"); }
        int tem_alfa = 0;
        for (int y = 0; y < alt; y++) {
            int sy = (int)((long)y * ih / alt);
            for (int x = 0; x < larg; x++) {
                int sx = (int)((long)x * iw / larg);
                unsigned char *de = rgb + ((size_t)sy * iw + sx) * 4;
                unsigned char *para = escalado + ((size_t)y * larg + x) * 4;
                para[0] = de[0]; para[1] = de[1]; para[2] = de[2]; para[3] = de[3];
                if (de[3] < 255) tem_alfa = 1;
            }
        }
        int usar_forma = tem_alfa && gui_shape_disponivel();
        // XImage na profundidade padrao, como sempre: no
        // plano B os pixels vao com a cor CRUA (a mascara e
        // quem compoe com o fundo); nos demais casos, a
        // mistura contra gui_fundo_* de sempre (identidade
        // quando a=255, ou seja, imagem opaca bit a bit).
        {
            Visual *vis = DefaultVisual(gui_dpy, tela);
            int prof = DefaultDepth(gui_dpy, tela);
            char *dados = malloc((size_t)larg * alt * 4);
            if (!dados) { free(escalado); free(rgb); valor_decref(v_str(pedido)); die(linha, "imagem(): sem memoria"); }
            XImage *ximg = XCreateImage(gui_dpy, vis, prof, ZPixmap, 0, dados, (unsigned int)larg, (unsigned int)alt, 32, larg * 4);
            if (!ximg) { free(dados); free(escalado); free(rgb); valor_decref(v_str(pedido)); die(linha, "imagem(): nao consegui criar a imagem na tela"); }
            for (int y = 0; y < alt; y++) {
                for (int x = 0; x < larg; x++) {
                    unsigned char *px = escalado + ((size_t)y * larg + x) * 4;
                    int r, g, b;
                    if (usar_forma) {
                        r = px[0]; g = px[1]; b = px[2];
                    } else {
                        unsigned int a = px[3], inv = 255 - a;
                        r = (int)((px[0] * a + (unsigned int)gui_fundo_r * inv) / 255);
                        g = (int)((px[1] * a + (unsigned int)gui_fundo_g * inv) / 255);
                        b = (int)((px[2] * a + (unsigned int)gui_fundo_b * inv) / 255);
                    }
                    XPutPixel(ximg, x, y, gui_pixel_rgb(vis, r, g, b));
                }
            }
            w->ximg = ximg;
            w->xwin = XCreateSimpleWindow(gui_dpy, j->xwin, w->x, w->y, (unsigned int)larg, (unsigned int)alt, 0, gui_cor_borda, gui_cor_fundo);
            if (usar_forma) {
                // Mascara de 1 bit dos pixels visiveis
                // (a>=128), montada por corridas horizontais
                // num pixmap de profundidade 1. O servidor
                // COPIA a forma na chamada (a janela fica
                // dona dela): o pixmap pode ser liberado em
                // seguida. Se a mascara falhar, a janela
                // fica retangular com a cor crua - degradado,
                // nunca preto.
                Pixmap mascara = XCreatePixmap(gui_dpy, w->xwin, (unsigned int)larg, (unsigned int)alt, 1);
                if (mascara) {
                    GC gc_m = XCreateGC(gui_dpy, mascara, 0, NULL);
                    XSetForeground(gui_dpy, gc_m, 0);
                    XFillRectangle(gui_dpy, mascara, gc_m, 0, 0, (unsigned int)larg, (unsigned int)alt);
                    XSetForeground(gui_dpy, gc_m, 1);
                    for (int y = 0; y < alt; y++) {
                        int x = 0;
                        while (x < larg) {
                            if (escalado[((size_t)y * larg + x) * 4 + 3] >= 128) {
                                int ini = x;
                                while (x < larg && escalado[((size_t)y * larg + x) * 4 + 3] >= 128) x++;
                                XFillRectangle(gui_dpy, mascara, gc_m, ini, y, (unsigned int)(x - ini), 1);
                            } else x++;
                        }
                    }
                    XShapeCombineMask(gui_dpy, w->xwin, ShapeBounding, 0, 0, mascara, ShapeSet);
                    XFreeGC(gui_dpy, gc_m);
                    XFreePixmap(gui_dpy, mascara);
                    w->img_forma = 1;
                }
            }
        }
        free(escalado);
        free(rgb);
        // v9.17 (build134, M2+M3): Enter/Leave entram (dica);
        // o cursor e o de mao SO quando a imagem e clicavel
        // (tem funcao de clique).
        XSelectInput(gui_dpy, w->xwin, ExposureMask | ButtonPressMask | EnterWindowMask | LeaveWindowMask);
        if (w->callback && gui_cursor_mao) XDefineCursor(gui_dpy, w->xwin, gui_cursor_mao);
        j->n_widgets++;
        if (j->mostrada) XMapWindow(gui_dpy, w->xwin);
        return v_int(w->id);
    }
    // --- GUI passo 2 (v9.1): campo/ao_enviar/valor/lista/
    // adicionar_item/mudar_texto/temporizador ---
    if (strcmp(nome, "campo") == 0) {
        if (nargs != 4) die(linha, "campo() espera 4 argumentos: janela, x, y, largura");
        gui_abrir(linha);
        GuiJanela *j = gui_pegar(args[0], linha, "campo");
        if (j->n_widgets >= GUI_MAX_WIDGETS) die(linha, "campo(): limite de elementos na janela");
        GuiWidget *w = &j->widgets[j->n_widgets];
        memset(w, 0, sizeof *w);
        w->tipo = 3;
        w->id = gui_prox_id++;
        w->selecionado = -1;
        w->x = (int)como_float(args[1]); w->y = (int)como_float(args[2]);
        w->larg = (int)como_float(args[3]); if (w->larg < 40) w->larg = 40;
        w->alt = 28;
        w->xwin = XCreateSimpleWindow(gui_dpy, j->xwin, w->x, w->y, w->larg, w->alt, 1, gui_cor_borda, gui_cor_botao);
        // v9.17 (build134, M2+M3): Enter/Leave entram (dica) e
        // o cursor e o de TEXTO (convencao dos campos).
        XSelectInput(gui_dpy, w->xwin, ExposureMask | ButtonPressMask | KeyPressMask | EnterWindowMask | LeaveWindowMask);
        if (gui_cursor_texto) XDefineCursor(gui_dpy, w->xwin, gui_cursor_texto);
        w->texto = xstrdup("");
        j->n_widgets++;
        if (j->mostrada) XMapWindow(gui_dpy, w->xwin);
        return v_int(w->id);
    }
    if (strcmp(nome, "ao_enviar") == 0) {
        if (nargs != 2) die(linha, "ao_enviar() espera 2 argumentos: campo, funcao");
        GuiWidget *w = gui_pegar_widget(args[0], linha, "ao_enviar", NULL);
        if (w->tipo != 3) die(linha, "ao_enviar(): o elemento nao e um campo de texto");
        if (args[1].t != V_STR) die(linha, "ao_enviar(): o segundo argumento precisa ser o nome da funcao (texto ou identificador)");
        if (!achar_funcao(args[1].s)) die_fmt(linha, "ao_enviar(): funcao nao definida: %s", args[1].s);
        if (w->callback) valor_decref(v_str(w->callback));
        w->callback = xstrdup(args[1].s);
        return v_nulo();
    }
    if (strcmp(nome, "valor") == 0) {
        if (nargs != 1) die(linha, "valor() espera 1 argumento: o elemento");
        GuiWidget *w = gui_pegar_widget(args[0], linha, "valor", NULL);
        if (w->tipo == 3) return v_str(xstrdup(w->texto));
        if (w->tipo == 4) {
            if (w->selecionado >= 0 && w->selecionado < w->n_itens)
                return v_str(xstrdup(w->itens[w->selecionado]));
            return v_str(xstrdup(""));
        }
        die(linha, "valor(): o elemento nao tem valor (use num campo ou numa lista)");
    }
    if (strcmp(nome, "lista") == 0) {
        if (nargs != 7) die(linha, "lista() espera 7 argumentos: janela, itens, x, y, largura, altura, funcao");
        gui_abrir(linha);
        GuiJanela *j = gui_pegar(args[0], linha, "lista");
        if (args[1].t != V_LIST) die(linha, "lista(): o segundo argumento precisa ser uma lista de textos");
        if (args[6].t != V_STR) die(linha, "lista(): o ultimo argumento precisa ser o nome da funcao (texto ou identificador)");
        if (!achar_funcao(args[6].s)) die_fmt(linha, "lista(): funcao nao definida: %s", args[6].s);
        if (j->n_widgets >= GUI_MAX_WIDGETS) die(linha, "lista(): limite de elementos na janela");
        GuiWidget *w = &j->widgets[j->n_widgets];
        memset(w, 0, sizeof *w);
        w->tipo = 4;
        w->id = gui_prox_id++;
        w->selecionado = -1;
        w->x = (int)como_float(args[2]); w->y = (int)como_float(args[3]);
        w->larg = (int)como_float(args[4]); if (w->larg < 40) w->larg = 40;
        w->alt = (int)como_float(args[5]); if (w->alt < 20) w->alt = 20;
        for (int i = 0; i < args[1].lista->n; i++)
            gui_lista_add(w, fmt(args[1].lista->itens[i]), linha);
        w->xwin = XCreateSimpleWindow(gui_dpy, j->xwin, w->x, w->y, w->larg, w->alt, 1, gui_cor_borda, gui_cor_fundo);
        // v9.17 (build134, M2+M3): Enter/Leave entram (dica) e
        // o cursor e o de mao (item de lista e clicavel).
        XSelectInput(gui_dpy, w->xwin, ExposureMask | ButtonPressMask | EnterWindowMask | LeaveWindowMask);
        if (gui_cursor_mao) XDefineCursor(gui_dpy, w->xwin, gui_cursor_mao);
        w->callback = xstrdup(args[6].s);
        j->n_widgets++;
        if (j->mostrada) XMapWindow(gui_dpy, w->xwin);
        return v_int(w->id);
    }
    if (strcmp(nome, "adicionar_item") == 0) {
        if (nargs != 2) die(linha, "adicionar_item() espera 2 argumentos: lista, texto");
        GuiJanela *j = NULL;
        GuiWidget *w = gui_pegar_widget(args[0], linha, "adicionar_item", &j);
        if (w->tipo != 4) die(linha, "adicionar_item(): o elemento nao e uma lista");
        gui_lista_add(w, fmt(args[1]), linha);
        if (j->mostrada) { gui_desenhar_lista(w); XFlush(gui_dpy); }
        return v_nulo();
    }
    // --- v9.13 (build126, Frente 9): selecionar_lista(lista,
    // indice) marca a selecao da lista POR PROGRAMA e rola
    // para o item ficar visivel. Sem ela, toda remontagem da
    // janela (o padrao dos apps ao clicar) zerava o
    // selecionado (-1 na criacao) e o item escolhido sumia
    // visualmente - "esta selecionado mas nao visualmente",
    // nas palavras do dono. Indice -1 limpa a selecao;
    // fora da faixa, e aparado para a faixa.
    if (strcmp(nome, "selecionar_lista") == 0) {
        if (nargs != 2) die(linha, "selecionar_lista() espera 2 argumentos: lista, indice");
        GuiJanela *j = NULL;
        GuiWidget *w = gui_pegar_widget(args[0], linha, "selecionar_lista", &j);
        if (w->tipo != 4) die(linha, "selecionar_lista(): o elemento nao e uma lista");
        int idx = (int)como_float(args[1]);
        if (idx < -1) idx = -1;
        if (idx >= w->n_itens) idx = w->n_itens - 1;
        w->selecionado = idx;
        if (idx >= 0) {
            int fh = gui_linha_alt();
            int vis = w->alt / fh; if (vis < 1) vis = 1;
            if (idx < w->rolagem) w->rolagem = idx;
            if (idx >= w->rolagem + vis) w->rolagem = idx - vis + 1;
        }
        if (j->mostrada) { gui_desenhar_lista(w); XFlush(gui_dpy); }
        return v_nulo();
    }
    if (strcmp(nome, "mudar_texto") == 0) {
        if (nargs != 2) die(linha, "mudar_texto() espera 2 argumentos: elemento, texto");
        GuiJanela *j = NULL;
        GuiWidget *w = gui_pegar_widget(args[0], linha, "mudar_texto", &j);
        if (w->tipo == 1) {
            char *novo = fmt(args[1]);
            int larg_novo = gui_larg_texto(novo);
            // v9.17 (build134, M1): o XFillRectangle que apagava
            // o texto antigo DIRETO na janela saiu - era um dos
            // gestos do piscar (o relogio da barra, a cada
            // segundo). O redesenho bufferizado de
            // gui_desenhar_rotulos repinta a janela inteira a
            // partir do fundo, cobrindo a area do texto antigo.
            valor_decref(v_str(w->texto));
            w->texto = novo;
            w->larg = larg_novo;
            if (j->mostrada) { gui_desenhar_rotulos(j); XFlush(gui_dpy); }
        } else if (w->tipo == 3) {
            char *novo = fmt(args[1]);
            valor_decref(v_str(w->texto));
            w->texto = novo;
            if (j->mostrada) { gui_desenhar_campo(w); XFlush(gui_dpy); }
        } else {
            die(linha, "mudar_texto(): o elemento nao e rotulo nem campo");
        }
        return v_nulo();
    }
    if (strcmp(nome, "temporizador") == 0) {
        if (nargs != 2) die(linha, "temporizador() espera 2 argumentos: milissegundos, funcao");
        if (args[1].t != V_STR) die(linha, "temporizador(): o segundo argumento precisa ser o nome da funcao (texto ou identificador)");
        if (!achar_funcao(args[1].s)) die_fmt(linha, "temporizador(): funcao nao definida: %s", args[1].s);
        long ms = (long)como_float(args[0]);
        if (ms < 10) die(linha, "temporizador(): o intervalo minimo e de 10 ms");
        // v9.11 (build125): reaproveita a primeira vaga de um
        // temporizador ja CANCELADO (a janela dele fechou)
        // antes de consumir uma vaga nova. Sem isto, um app
        // que remonta a tela a cada estado (a conversa da IA)
        // tinha duas mortes certas: registrar a cada
        // remontagem esgotava as 8 vagas (o erro da linha
        // 1591 no aceite), e registrar uma vez so deixava o
        // app sem temporizadores depois da primeira
        // remontagem (o timer morre com a janela dele). Com o
        // reaproveitamento, registrar a cada montagem - o
        // padrao certo desde a v9.6 - funciona sem limite.
        GuiTimer *t = NULL;
        for (int i = 0; i < gui_n_timers; i++)
            if (!gui_timers[i].ativo) { t = &gui_timers[i]; break; }
        if (!t) {
            if (gui_n_timers >= GUI_MAX_TIMERS) die(linha, "temporizador(): limite de temporizadores atingido");
            t = &gui_timers[gui_n_timers++];
        }
        // v9.18 (2.15): a vaga reaproveitada pode ainda guardar
        // o callback do registro anterior (timer desativado por
        // erro, sem passar pelo gui_destruir) - libera ANTES de
        // sobrescrever, como o ao_enviar ja fazia com o widget.
        if (t->callback) valor_decref(v_str(t->callback));
        t->ativo = 1;
        t->intervalo = ms;
        t->proximo = gui_agora_ms() + ms;
        t->callback = xstrdup(args[1].s);
        // v9.6: o temporizador nasce vinculado a janela mais recente
        // ainda aberta (a tela que o registrou). Quando ela fechar,
        // gui_destruir() cancela o temporizador - nada de tique orfao
        // escrevendo em elemento de janela fechada (o crash do
        // instalador na tela de Wi-Fi, build106).
        t->janela_idx = -1;
        for (int k = gui_n_janelas - 1; k >= 0; k--)
            if (gui_janelas[k].ativa) { t->janela_idx = k; break; }
        return v_nulo();
    }
    // --- GUI v9.8 (porte Fluent do fork do dono): cartao(),
    // barra_progresso(), mudar_progresso() ---
    if (strcmp(nome, "cartao") == 0) {
        if (nargs != 7) die(linha, "cartao() espera 7 argumentos: janela, x, y, larg, alt, cor_fundo, cor_borda");
        gui_abrir(linha);
        GuiJanela *j = gui_pegar(args[0], linha, "cartao");
        if (j->n_widgets >= GUI_MAX_WIDGETS) die(linha, "cartao(): limite de elementos na janela");
        GuiWidget *w = &j->widgets[j->n_widgets++];
        memset(w, 0, sizeof *w);
        w->tipo = 7;
        w->id = gui_prox_id++;
        w->selecionado = -1;
        w->x = (int)como_float(args[1]); w->y = (int)como_float(args[2]);
        w->larg = (int)como_float(args[3]); w->alt = (int)como_float(args[4]);
        // v9.18 (2.14): fmt() devolve string nova com posse do
        // chamador e gui_cor() nao assume a posse - decrefar
        // depois de usar, o padrao do rotulo_cor neste arquivo.
        { char *cf = fmt(args[5]); w->cor_fundo = gui_cor(cf, gui_cor_botao); valor_decref(v_str(cf)); }
        { char *cb = fmt(args[6]); w->cor_borda = gui_cor(cb, gui_cor_borda); valor_decref(v_str(cb)); }
        if (j->mostrada) { gui_desenhar_rotulos(j); XFlush(gui_dpy); }
        return v_int(w->id);
    }
    if (strcmp(nome, "barra_progresso") == 0) {
        if (nargs != 6) die(linha, "barra_progresso() espera 6 argumentos: janela, x, y, larg, alt, pct");
        gui_abrir(linha);
        GuiJanela *j = gui_pegar(args[0], linha, "barra_progresso");
        if (j->n_widgets >= GUI_MAX_WIDGETS) die(linha, "barra_progresso(): limite de elementos na janela");
        GuiWidget *w = &j->widgets[j->n_widgets++];
        memset(w, 0, sizeof *w);
        w->tipo = 8;
        w->id = gui_prox_id++;
        w->selecionado = -1;
        w->x = (int)como_float(args[1]); w->y = (int)como_float(args[2]);
        w->larg = (int)como_float(args[3]); w->alt = (int)como_float(args[4]);
        w->valor_pct = (int)como_float(args[5]);
        w->cor_fundo = gui_cor("#e95420", gui_cor_borda);
        if (j->mostrada) { gui_desenhar_rotulos(j); XFlush(gui_dpy); }
        return v_int(w->id);
    }
    if (strcmp(nome, "mudar_progresso") == 0) {
        if (nargs != 2) die(linha, "mudar_progresso() espera 2 argumentos: barra, pct");
        GuiJanela *j = NULL;
        GuiWidget *w = gui_pegar_widget(args[0], linha, "mudar_progresso", &j);
        if (w->tipo != 8) die(linha, "mudar_progresso(): o elemento nao e uma barra_progresso");
        w->valor_pct = (int)como_float(args[1]);
        // v9.17 (build134, M1): redesenha pela via BUFFERIZADA
        // (gui_desenhar_rotulos monta a camada no pixmap, a
        // barra incluida) em vez de desenhar a barra direto
        // na janela.
        if (j->mostrada) { gui_desenhar_rotulos(j); XFlush(gui_dpy); }
        return v_nulo();
    }
    // --- GUI v9.17 (build134, M3): dica(elemento, texto)
    // guarda o texto do BALAO DE LEGENDA do elemento; com o
    // mouse parado sobre ele por 600 ms, o balao aparece
    // perto do ponteiro e some no Leave, no clique e na
    // tecla. Texto vazio LIMPA a dica. Vale para os tipos
    // com janela propria (2 botao, 3 campo, 4 lista, 5
    // imagem, 6 area_clique). No ROTULO (tipo 1, sem janela
    // propria) a dica e aceita e guardada, mas o balao NAO
    // dispara: quem segue o ponteiro e a janela do elemento,
    // e o rotulo nao tem uma - limitacao registrada.
    if (strcmp(nome, "dica") == 0) {
        if (nargs != 2) die(linha, "dica() espera 2 argumentos: elemento, texto");
        GuiWidget *w = gui_pegar_widget(args[0], linha, "dica", NULL);
        char *novo = fmt(args[1]);
        if (w->dica) { valor_decref(v_str(w->dica)); w->dica = NULL; }
        if (novo[0]) w->dica = novo;
        else valor_decref(v_str(novo));
        if (gui_dica_alvo == w && !w->dica) gui_dica_esconder();
        return v_nulo();
    }
    // --- funcao do usuario ---
    FuncDef *f = achar_funcao(nome);
    if (!f) die_fmt(linha, "funcao nao definida: %s", nome);
    if (nargs != f->nparams) { char b[256]; snprintf(b, sizeof b, "%s espera %d argumentos, recebeu %d", nome, f->nparams, nargs); die(linha, b); }
    if (++prof_chamadas > 900) die(linha, "limite de recursao excedido (funcao chamando a si mesma sem fim)");
    Env *local = env_novo(f->defenv);
    for (int i = 0; i < nargs; i++) env_set(local, f->params[i], args[i]);
    int st = executar(f->corpo, local);
    prof_chamadas--;
    Valor resultado = st == 1 ? retorno_valor : v_nulo();
    for (int i = 0; i < local->n; i++) valor_decref(local->vals[i]);
    if (!local->capturado) {
        for (int i = 0; i < local->n; i++) valor_decref(v_str(local->nomes[i]));
        free(local->nomes); free(local->vals); free(local);
    }
    return resultado;
}

// Posicao do argumento "nome da funcao" nas primitivas com retorno de
// chamada: botao(..., 4), lista(..., 6), ao_enviar(..., 1) e
// temporizador(..., 1). Nessas posicoes, o identificador puro de uma
// funcao definida vira o nome dela em texto (funcoes nao sao valores).
static int gui_arg_callback(const char *nome_fn, int nargs, int i) {
    if (strcmp(nome_fn, "botao") == 0) return nargs == 5 && i == 4;
    if (strcmp(nome_fn, "botao_cor") == 0) return (nargs == 7 && i == 6) || (nargs == 9 && i == 8);
    if (strcmp(nome_fn, "lista") == 0) return nargs == 7 && i == 6;
    if (strcmp(nome_fn, "ao_enviar") == 0) return nargs == 2 && i == 1;
    if (strcmp(nome_fn, "temporizador") == 0) return nargs == 2 && i == 1;
    if (strcmp(nome_fn, "imagem") == 0) return nargs == 7 && i == 6;
    if (strcmp(nome_fn, "area_clique") == 0) return (nargs == 7 || nargs == 8) && i == 5;
    return 0;
}

static Valor avaliar(No *no, Env *env) {
    switch (no->k) {
        case N_NUM_I: return v_int(no->i);
        case N_NUM_BIG: return v_big(big_de_texto(no->s));
        case N_NUM_F: return v_float(no->f);
        case N_TXT: { Valor v = v_str(no->s); valor_incref(v); return v; }
        case N_BOOL: return v_bool((int)no->i);
        case N_VAR: { Valor v = env_get(env, no->s, no->linha); valor_incref(v); return v; }
        case N_NEG: { Valor v = avaliar(no->filhos[0], env); Valor r; if (v.t == V_BIG) { Big *nb = big_copia(v.big); nb->sinal = -nb->sinal; if (nb->n == 0) nb->sinal = 1; r = v_big(nb); } else if (v.t == V_INT) r = v_int(-v.i); else r = v_float(-como_float(v)); valor_decref(v); return r; }
        case N_NAO: { Valor v = avaliar(no->filhos[0], env); int t = verdade(v); valor_decref(v); return v_bool(!t); }
        case N_BIN: { Valor a = avaliar(no->filhos[0], env); Valor b = avaliar(no->filhos[1], env); Valor r = aplicar_bin(no->s, a, b, no->linha); valor_decref(a); valor_decref(b); return r; }
        case N_E: { Valor a = avaliar(no->filhos[0], env); if (!verdade(a)) { valor_decref(a); return v_bool(0); } Valor b = avaliar(no->filhos[1], env); int t = verdade(b); valor_decref(a); valor_decref(b); return v_bool(t); }
        case N_OU: { Valor a = avaliar(no->filhos[0], env); if (verdade(a)) { valor_decref(a); return v_bool(1); } Valor b = avaliar(no->filhos[1], env); int t = verdade(b); valor_decref(a); valor_decref(b); return v_bool(t); }
        case N_LISTA: { Valor l = v_lista(); for (int i = 0; i < no->n; i++) lista_add_owned(l, avaliar(no->filhos[i], env)); return l; }
        case N_DICIO: { Valor d = v_dicio(); for (int i = 0; i < no->n; i++) { Valor t = avaliar(no->filhos[i], env); dicio_set(d, no->chaves[i], t); valor_decref(t); } return d; }
        case N_INDICE: { Valor base = avaliar(no->filhos[0], env); Valor idx = avaliar(no->filhos[1], env); Valor r = aplicar_indice(base, idx, no->linha); valor_decref(base); valor_decref(idx); return r; }
        case N_CHAMA: {
            Valor args[64]; int nargs = no->n;
            if (nargs > 64) die(no->linha, "argumentos demais");
            for (int i = 0; i < nargs; i++) {
                // Primitivas com retorno de chamada (botao, lista,
                // ao_enviar, temporizador): o identificador puro de uma
                // funcao definida vira o nome dela em texto, sem
                // avaliar como variavel (funcoes nao sao valores).
                if (gui_arg_callback(no->s, nargs, i)
                        && no->filhos[i]->k == N_VAR && achar_funcao(no->filhos[i]->s))
                    args[i] = v_str(xstrdup(no->filhos[i]->s));
                else args[i] = avaliar(no->filhos[i], env);
            }
            Valor r = chamar(no->s, args, nargs, no->linha);
            for (int i = 0; i < nargs; i++) valor_decref(args[i]);
            return r;
        }
    }
    die(no->linha, "expressao desconhecida");
    return v_nulo();
}

// ---------- execucao de comandos ----------
static void executar_import(const char *pedido, Env *env, int linha) {
    char base_dir[PATH_MAX];
    if (env_tem(env, "__dir__")) {
        Valor d = env_get(env, "__dir__", linha);
        strncpy(base_dir, d.s, sizeof base_dir - 1); base_dir[sizeof base_dir - 1] = 0;
    } else if (!getcwd(base_dir, sizeof base_dir)) strcpy(base_dir, ".");
    char completo[PATH_MAX];
    if (pedido[0] == '/') snprintf(completo, sizeof completo, "%s", pedido);
    else snprintf(completo, sizeof completo, "%s/%s", base_dir, pedido);
    char *abs = abspath_lex(completo);
    if (ja_importado(abs)) return;
    char *src = ler_arquivo(abs, NULL);
    if (!src) die_fmt(linha, "modulo nao encontrado: %s", abs);
    marcar_importado(abs);
    // salva o estado do lexer/parser e troca para o modulo
    Tok *toks_salvos = toks; int n_salvos = n_toks, cap_salvos = cap_toks, ppos_salvo = ppos;
    toks = NULL; n_toks = cap_toks = 0; ppos = 0;
    lexer(src);
    No *prog = parse_programa();
    toks = toks_salvos; n_toks = n_salvos; cap_toks = cap_salvos; ppos = ppos_salvo;
    Env *sub = env_novo(env);
    char dir[PATH_MAX]; strncpy(dir, abs, sizeof dir - 1); dir[sizeof dir - 1] = 0;
    char *barra = strrchr(dir, '/'); if (barra) *barra = 0;
    env_set(sub, "__dir__", v_str(xstrdup(dir[0] ? dir : "/")));
    executar(prog, sub);
    for (int i = 0; i < sub->n; i++)
        if (strcmp(sub->nomes[i], "__dir__") != 0) env_set(env, sub->nomes[i], sub->vals[i]);
    for (int i = 0; i < sub->n; i++) valor_decref(sub->vals[i]);
    if (sub->capturado) env->capturado = 1;
    else { for (int i = 0; i < sub->n; i++) valor_decref(v_str(sub->nomes[i])); free(sub->nomes); free(sub->vals); free(sub); }
}

static int executar(No *bloco, Env *env) {
    for (int i = 0; i < bloco->n; i++) {
        No *s = bloco->filhos[i];
        contar_passo(s->linha);
        switch (s->k) {
            case N_SEJA: { Valor v = avaliar(s->filhos[0], env); env_set(env, s->s, v); valor_decref(v); break; }
            case N_ATRIBUIR: { Valor v = avaliar(s->filhos[0], env); env_set_reassign(env, s->s, v); valor_decref(v); break; }
            case N_ATRIBUIR_INDICE: {
                No *alvo = s->filhos[0];
                Valor base = avaliar(alvo->filhos[0], env);
                Valor idx = avaliar(alvo->filhos[1], env);
                Valor novo = avaliar(s->filhos[1], env);
                if (base.t == V_DICT) {
                    if (idx.t != V_STR) die(s->linha, "chave de dicionario precisa ser texto");
                    dicio_set(base, idx.s, novo);
                } else if (base.t == V_LIST && idx.t == V_INT && idx.i >= 0 && idx.i < base.lista->n) {
                    valor_decref(base.lista->itens[idx.i]);
                    base.lista->itens[idx.i] = novo; valor_incref(novo);
                } else { char b[64]; snprintf(b, sizeof b, "posicao invalida: %lld", idx.t == V_INT ? idx.i : -1); die(s->linha, b); }
                valor_decref(base); valor_decref(idx); valor_decref(novo);
                break;
            }
            case N_MOSTRE: { Valor v = avaliar(s->filhos[0], env); char *t = fmt(v); printf("%s\n", t); valor_decref(v_str(t)); valor_decref(v); break; }
            case N_EXPR: { Valor v = avaliar(s->filhos[0], env); valor_decref(v); break; }
            case N_SE: {
                int st = 0;
                Valor cond = avaliar(s->filhos[0], env); int teste = verdade(cond); valor_decref(cond);
                if (teste) st = executar(s->filhos[1], env);
                else if (s->n > 2) st = executar(s->filhos[2], env);
                if (st) return st;
                break;
            }
            case N_ENQUANTO:
                while (1) {
                    Valor cond = avaliar(s->filhos[0], env); int teste = verdade(cond); valor_decref(cond);
                    if (!teste) break;
                    contar_passo(s->linha);
                    int st = executar(s->filhos[1], env);
                    if (st) return st;
                }
                break;
            case N_PARA: {
                Valor it = avaliar(s->filhos[0], env);
                int st = 0;
                if (it.t == V_LIST) {
                    // copia os itens: o corpo pode alterar a lista original
                    int total = it.lista->n;
                    Valor *copia = xmalloc(sizeof(Valor) * (total ? total : 1));
                    memcpy(copia, it.lista->itens, sizeof(Valor) * total);
                    for (int j = 0; j < total; j++) valor_incref(copia[j]);
                    for (int j = 0; j < total && !st; j++) { env_set(env, s->s, copia[j]); st = executar(s->filhos[1], env); }
                    for (int j = 0; j < total; j++) valor_decref(copia[j]);
                    free(copia);
                } else if (it.t == V_DICT) {
                    for (int j = 0; j < it.dicio->n && !st; j++) { Valor chave = v_str(xstrdup(it.dicio->chaves[j])); env_set(env, s->s, chave); valor_decref(chave); st = executar(s->filhos[1], env); }
                } else if (it.t == V_STR) {
                    for (long long j = 0; j < utf8_len(it.s) && !st; j++) { Valor ch = v_str(utf8_char_at(it.s, j)); env_set(env, s->s, ch); valor_decref(ch); st = executar(s->filhos[1], env); }
                } else die(s->linha, "para precisa de lista, dicionario ou texto");
                valor_decref(it);
                if (st) return st;
                break;
            }
            case N_FUNCAO: registrar_funcao(s->s, s->params, s->nparams, s->filhos[0], env); break;
            case N_RETORNE: retorno_valor = avaliar(s->filhos[0], env); return 1;
            case N_TENTAR: {
                int salvo = n_tratadores;
                // v9.17 (build134, M4, auditoria item 1): TRAVA
                // da pilha de tratadores - aos 128 ativos, em
                // vez de escrever FORA do array (o SIGSEGV da
                // auditoria), o estouro vira um erro comum:
                // o die() desvia para o tratador vigente, ou
                // seja, o tentar/erro de fora CAPTURA.
                if (salvo >= 128) die(s->linha, "tentar/erro aninhado demais (limite de 128)");
                n_tratadores++;
                if (setjmp(tratadores[salvo]) == 0) {
                    int st = executar(s->filhos[0], env);
                    n_tratadores = salvo;
                    if (st) return st;
                } else {
                    n_tratadores = salvo;
                    { Valor m = v_str(xstrdup(erro_msg)); env_set(env, "mensagem_erro", m); valor_decref(m); }
                    int st = executar(s->filhos[1], env);
                    if (st) return st;
                }
                break;
            }
            case N_IMPORTAR: {
                Valor caminho = avaliar(s->filhos[0], env);
                char *cp = fmt(caminho); executar_import(cp, env, s->linha); valor_decref(v_str(cp));
                valor_decref(caminho);
                break;
            }
            case N_BLOCO: { int st = executar(s, env); if (st) return st; break; }
            default: die(s->linha, "comando desconhecido");
        }
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc >= 2 && strcmp(argv[1], "--versao") == 0) { printf("Propria 9.18 (motor nativo em C)\n"); return 0; }
    if (argc < 2) { fprintf(stderr, "Uso: propria-c arquivo.propria [argumentos...]\n"); return 1; }
    const char *lim = getenv("PROPRIA_LIMITE_PASSOS");
    if (lim) limite_passos = strtoll(lim, NULL, 10);
    prog_args = argv + 2; n_prog_args = argc - 2;
    char *src = ler_arquivo(argv[1], NULL);
    if (!src) { fprintf(stderr, "Erro: arquivo nao encontrado: %s\n", argv[1]); return 1; }
    lexer(src);
    No *prog = parse_programa();
    Env *global = env_novo(NULL);
    char *abs = abspath_lex(argv[1]);
    char dir[PATH_MAX]; strncpy(dir, abs, sizeof dir - 1); dir[sizeof dir - 1] = 0;
    char *barra = strrchr(dir, '/'); if (barra) *barra = 0;
    env_set(global, "__dir__", v_str(xstrdup(dir[0] ? dir : "/")));
    int st = executar(prog, global);
    if (st == 1) { fprintf(stderr, "Erro: 'retorne' fora de funcao\n"); return 1; }
    return 0;
}
