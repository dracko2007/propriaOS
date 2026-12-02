# Teste A: 3 interruptores no 1o andar, 1 luz no 2o andar.
# Estrategia: ligar o 1 por 10 minutos (esquenta), desligar,
# ligar o 2 e subir UMA vez.
#   acesa -> 2 | apagada quente -> 1 | apagada fria -> 3

def descobrir(correto):
    acesa = (correto == 2)
    quente = (correto == 1)
    if acesa:
        return 2
    if quente:
        return 1
    return 3

for correto in [1, 2, 3]:
    achado = descobrir(correto)
    print(f"interruptor certo: {correto} -> a subida unica apontou: {achado}")
print("estrategia certa nas 3 possibilidades, com uma subida so")
