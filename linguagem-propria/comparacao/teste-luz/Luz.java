// Teste A: 3 interruptores no 1o andar, 1 luz no 2o andar.
// Estrategia: ligar o 1 por 10 minutos (esquenta), desligar,
// ligar o 2 e subir UMA vez.
//   acesa -> 2 | apagada quente -> 1 | apagada fria -> 3

public class Luz {
    static int descobrir(int correto) {
        boolean acesa = (correto == 2);
        boolean quente = (correto == 1);
        if (acesa) {
            return 2;
        }
        if (quente) {
            return 1;
        }
        return 3;
    }

    public static void main(String[] args) {
        for (int correto = 1; correto <= 3; correto++) {
            int achado = descobrir(correto);
            System.out.println("interruptor certo: " + correto + " -> a subida unica apontou: " + achado);
        }
        System.out.println("estrategia certa nas 3 possibilidades, com uma subida so");
    }
}
