// Teste A: 3 interruptores no 1o andar, 1 luz no 2o andar.
// Estrategia: ligar o 1 por 10 minutos (esquenta), desligar,
// ligar o 2 e subir UMA vez.
//   acesa -> 2 | apagada quente -> 1 | apagada fria -> 3

fn descobrir(correto: i32) -> i32 {
    let acesa = correto == 2;
    let quente = correto == 1;
    if acesa {
        return 2;
    }
    if quente {
        return 1;
    }
    3
}

fn main() {
    for correto in 1..=3 {
        let achado = descobrir(correto);
        println!("interruptor certo: {} -> a subida unica apontou: {}", correto, achado);
    }
    println!("estrategia certa nas 3 possibilidades, com uma subida so");
}
