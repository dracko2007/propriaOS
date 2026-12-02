/* Teste A: 3 interruptores no 1o andar, 1 luz no 2o andar.
   Estrategia: ligar o 1 por 10 minutos (esquenta), desligar,
   ligar o 2 e subir UMA vez.
   acesa -> 2 | apagada quente -> 1 | apagada fria -> 3 */
#include <stdio.h>
#include <stdbool.h>

int descobrir(int correto) {
    bool acesa = (correto == 2);
    bool quente = (correto == 1);
    if (acesa) return 2;
    if (quente) return 1;
    return 3;
}

int main(void) {
    for (int correto = 1; correto <= 3; correto++) {
        int achado = descobrir(correto);
        printf("interruptor certo: %d -> a subida unica apontou: %d\n", correto, achado);
    }
    printf("estrategia certa nas 3 possibilidades, com uma subida so\n");
    return 0;
}
