/* runtime.h - biblioteca de runtime da Propria compilada (Etapa 10, v10.0).
 *
 * Espelha o modelo de valores do motor C (motor-c/propria.c):
 * valores etiquetados com contagem de referencias (textos, listas,
 * dicionarios e inteiros grandes sao liberados quando a contagem zera),
 * inteiros de 64 bits com promocao automatica para bigint (precisao
 * arbitraria, base 1e9) e a mesma conversao de valores para texto
 * (fmt) dos motores interpretados - e ela que decide o diff da saida.
 */
#ifndef PROPRIA_RT_H
#define PROPRIA_RT_H

#include <stddef.h>
#include <stdint.h>
#include <setjmp.h>

typedef struct Valor Valor;
typedef struct Env Env;

/* ---- construcao de valores (devolve referencia nova, do chamador) ---- */
Valor *v_nulo(void);
Valor *v_bool(int b);
Valor *v_int(int64_t i);
Valor *v_big_de_texto(const char *decimal);   /* texto decimal -> bigint */
Valor *v_real(double d);
Valor *v_texto(const char *s);                /* copia s */
Valor *v_texto_n(const char *s, size_t n);
Valor *v_lista(void);
Valor *v_dicio(void);

void v_incref(Valor *v);
void v_decref(Valor *v);

/* ---- texto / fmt (identico aos motores) ---- */
char *v_fmt(Valor *v);                        /* malloc; libere com free() */
int v_verdade(Valor *v);
int v_igual(Valor *a, Valor *b);
int v_cmp(Valor *a, Valor *b);                /* -1/0/1; erro se incomparavel */

/* ---- operacoes ---- */
Valor *v_binop(const char *op, Valor *a, Valor *b);  /* empresta a e b */
Valor *v_neg(Valor *a);
Valor *v_nao(Valor *a);
Valor *v_indice(Valor *base, Valor *idx);            /* devolve ref nova */
void v_atribuir_indice(Valor *base, Valor *idx, Valor *valor);
void v_lista_adicionar(Valor *lista, Valor *item);   /* uso interno/JSON */

/* ---- ambientes (escopos) ---- */
Env *env_novo(Env *pai);
void env_incref(Env *e);
void env_decref(Env *e);
Valor *env_obter(Env *e, const char *nome);          /* ref nova */
void env_definir(Env *e, const char *nome, Valor *v);    /* seja: escopo atual */
void env_reatribuir(Env *e, const char *nome, Valor *v); /* sobe a cadeia */

/* ---- erros e tentar/erro ---- */
extern int linha_atual;
typedef struct TryFrame {
    jmp_buf jb;
    struct TryFrame *ant;
    int pilha_ok;
} TryFrame;
extern TryFrame *try_topo;
extern char *erro_msg;                        /* "linha N: mensagem" */
void erro(const char *msg);                   /* nunca retorna */
void erro_fmt(const char *formato, ...);      /* nunca retorna */
void erro_fatal_sem_linha(const char *msg);   /* imprime "Erro: ..." e sai */

/* ---- funcoes do usuario (registro gerado pelo compilador) ---- */
void registrar_funcao(const char *nome, int idx, Env *defenv, int nparams);
Valor *chamar_usuario(const char *nome, Valor **args, int nargs);
/* implementada no C gerado pelo compilador: */
Valor *despachar_funcao(int idx, Env *defenv, Valor **args, int nargs);

/* ---- builtins da v1 (ver compilador.py: lista oficial) ---- */
Valor *builtin_chamar(const char *nome, Valor **args, int nargs);
int builtin_suportado(const char *nome);

/* ---- iteracao (para) ---- */
typedef struct Iter Iter;
Iter *iter_novo(Valor *colecao);
Valor *iter_proximo(Iter *it);                /* NULL no fim; ref nova */
void iter_liberar(Iter *it);

/* ---- inicio ---- */
void rt_init(int argc, char **argv);

#endif
