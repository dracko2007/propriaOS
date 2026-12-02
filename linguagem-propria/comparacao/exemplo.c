#include <stdio.h>

int dobro(int n) { return n * 2; }

int fatorial(int n) {
    if (n <= 1) return 1;
    return n * fatorial(n - 1);
}

int main(void) {
    const char *nome = "Tadao";
    printf("Ola, %s!\n", nome);
    printf("%d\n", 2500 * 3);
    printf("%d\n", dobro(21));
    printf("%d\n", fatorial(5));

    int contador = 3;
    while (contador > 0) {
        printf("%d\n", contador);
        contador--;
    }
    printf("Fim!\n");
    return 0;
}
