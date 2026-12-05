# Manual Completo da Linguagem Propria

## Programar na sua própria linguagem — do primeiro programa aos apps do Propria OS

**Versão do manual: 1.0 — cobre a linguagem até o motor 9.3 e o Propria OS 9.0**

Este manual foi escrito a partir do código real dos motores da
Propria. Tudo que está aqui foi conferido na fonte: se um exemplo
está neste livro, ele roda. A ideia é simples: hoje quem programa
na Propria é a sua assistente; com este manual, quem programa é
**você**.

---

# Sumário

1. O que é a Propria
2. Primeiros passos
3. Sintaxe completa
4. Tipos e valores
5. Todas as funções embutidas
6. Erros: como ler e como tratar
7. Programas reais comentados
8. O shell do Propria OS
9. Folha de referência rápida
- Apêndice A — Variáveis de ambiente e limites
- Apêndice B — Os motores e as diferenças entre eles

---

# 1. O que é a Propria

A **Propria** é uma linguagem de programação criada por você, com
palavras-chave em português e arquivos de extensão `.propria`.
Ela nasceu para ser a camada de comando do seu sistema: os
programas do Propria OS — o shell, o desktop, os apps — são
escritos nela.

## 1.1 A linguagem e os motores

A linguagem é uma coisa só; quem executa o programa é o **motor**.
O mesmo arquivo `.propria` roda em qualquer motor, sem mudar uma
linha:

| Motor | O que é | Versão | Como usar |
|---|---|---|---|
| VM em Python | O motor original: compila o programa para bytecode e executa numa máquina virtual própria | 8.1 | `./propria programa.propria` (é o padrão) |
| Árvore em Python | O primeiro interpretador, que anda na árvore do programa; serve de referência | 8.1 | `PROPRIA_MOTOR=arvore ./propria programa.propria` |
| Nativo em C | Interpretador escrito em C, sem Python; é o motor do Propria OS e o único com interface gráfica | 9.3 | `PROPRIA_MOTOR=c ./propria programa.propria` |
| Em Propria | O interpretador da Propria escrito nela mesma (`motor.propria`) — a linguagem se auto-hospeda | 8.1 | `./propria motor.propria programa.propria` |

Fatos técnicos que valem saber:

- **64 bits**: os motores nativos são binários x86_64 de 64 bits,
  como o Propria OS.
- **Inteiros de precisão arbitrária**: uma conta com inteiros
  nunca "estoura" — `50!` e `2^200` saem exatos. Os decimais são
  de 64 bits (padrão double).
- **Sem rastros de outras linguagens**: erro de programa Propria
  aparece como erro Propria, com número da linha — nunca como
  uma pilha de texto do Python ou do C.
- **Testada**: a suíte oficial (`./testar`) roda 11 programas de
  prova e exige a mesma saída em todos os motores.

## 1.2 Para que ela serve (e para que não serve)

Serve para: programas de automação, ferramentas de sistema,
clientes de APIs da web, o shell e os apps do Propria OS,
interfaces gráficas de painel e desktop. Não serve (por desenho)
para escrever o kernel do sistema — o kernel continua sendo o
Linux; a Propria é tudo que roda **acima** dele, que é onde os
seus programas vivem.

---

# 2. Primeiros passos

## 2.1 Como rodar um programa

Na pasta `linguagem-propria`:

```sh
./propria exemplos/ola.propria
```

- `./propria arquivo.propria` executa o arquivo.
- `./propria arquivo.propria um dois` executa passando
  argumentos — o programa os lê com a função `argumentos()`.
- `./propria` **sem arquivo** abre o modo interativo (REPL):
  aparece o prompt `propria> `, você digita um comando por vez e
  ele executa na hora. As variáveis ficam guardadas de uma linha
  para outra. Para sair, digite `sair`.
- Para usar o motor nativo em C: `PROPRIA_MOTOR=c ./propria
  exemplos/ola.propria` (na primeira vez ele compila o motor
  sozinho; ou rode `motor-c/compilar.sh` uma vez).

## 2.2 O primeiro programa, linha a linha

Este é o `exemplos/ola.propria`, o programa de estreia da
linguagem:

```propria
# Meu primeiro programa na minha linguagem
seja nome = "Tadao"
mostre "Ola, " + nome + "!"
```

- A linha que começa com `#` é um **comentário**: o motor
  ignora. Serve para você deixar recados no código.
- `seja nome = "Tadao"` **cria a variável** `nome` guardando o
  texto `"Tadao"`. Texto sempre vai entre aspas duplas.
- `mostre "Ola, " + nome + "!"` **imprime** na tela. O `+` entre
  textos junta (concatena): o resultado é `Ola, Tadao!`.

O mesmo arquivo continua com contas e funções:

```propria
seja preco = 2500
seja quantidade = 3
mostre preco * quantidade
```

Variáveis guardam números também; `*` multiplica: imprime `7500`.

```propria
funcao dobro(n) {
  retorne n * 2
}
mostre dobro(21)
```

`funcao` cria um comando novo chamado `dobro`, que recebe um
valor `n` e **devolve** (`retorne`) o dobro dele. Imprime `42`.

```propria
funcao fatorial(n) {
  se n <= 1 {
    retorne 1
  }
  retorne n * fatorial(n - 1)
}
mostre fatorial(5)
```

Uma função pode **chamar ela mesma** (recursão): o fatorial de 5
é `5 * 4 * 3 * 2 * 1` = `120`.

```propria
seja contador = 3
enquanto contador > 0 {
  mostre contador
  seja contador = contador - 1
}
mostre "Fim!"
```

`enquanto` repete o bloco enquanto a condição for verdade:
imprime 3, 2, 1 e depois `Fim!`.

## 2.3 Seu segundo programa: perguntar e responder

```propria
seja nome = leia("Qual o seu nome? ")
mostre "Ola, " + nome + "!"
```

`leia("...")` mostra a pergunta e espera você digitar; o que
você digita volta como texto. Rode com
`./propria exemplos/pergunta.propria`.

---

# 3. Sintaxe completa

## 3.1 Variáveis: `seja` e atribuição

```propria
seja x = 10        # declara a variável x com valor 10
x = 20             # reatribui: x passa a valer 20
seja nome = "Fino" # variável de texto
```

- `seja nome = expressão` **declara** a variável no escopo atual
  (ver a regra de escopo na seção 3.9).
- `nome = expressão`, sem `seja`, **reatribui**: procura a
  variável subindo a cadeia de escopos e muda onde ela foi
  declarada. Se ela não existir em nenhum escopo, é criada no
  atual.
- Nomes de variáveis e funções usam letras (com acento), números
  e `_`, e não começam com número.

## 3.2 Mostrar e ler: `mostre` e `leia()`

```propria
mostre "texto"          # imprime o texto e pula a linha
mostre 2 + 3            # imprime 5
seja idade = leia("Sua idade? ")   # pergunta e lê a resposta
```

`mostre` é um **comando** (não precisa de parênteses). Ele
converte o valor para texto com as mesmas regras da função
`texto()`. `leia()` é uma **função** e está no capítulo 5.

## 3.3 Decisão: `se` / `senao`

```propria
se preco > 2000 {
  mostre "caro"
} senao {
  mostre "barato"
}
```

- A condição é qualquer expressão que resulte em
  `verdadeiro` ou `falso`.
- O bloco `senao` é opcional.
- Para testar várias condições, encadeie com outro `se` dentro
  do `senao`.

## 3.4 Repetição: `enquanto`

```propria
seja i = 0
enquanto i < 3 {
  mostre i
  i = i + 1
}
```

Repete enquanto a condição for verdade. Cuidado: se a condição
nunca ficar falsa, o programa entra em loop — o motor tem um
limite de passos que interrompe loops infinitos com erro
(Apêndice A).

## 3.5 Repetição: `para ... em`

```propria
seja frutas = ["maca", "banana", "laranja"]
para fruta em frutas {
  mostre fruta
}
```

Executa o bloco uma vez para cada item da lista, com a variável
(`fruta`) valendo o item da vez.

## 3.6 Funções: `funcao` e `retorne`

```propria
funcao preco_com_desconto(preco, porcentagem) {
  retorne preco - preco * porcentagem / 100
}
mostre preco_com_desconto(2500, 10)   # imprime 2250
```

- `funcao nome(p1, p2) { ... }` define; os parâmetros são as
  entradas.
- `retorne expressão` encerra a função devolvendo o valor.
  `retorne` fora de uma função é erro.
- Se a função terminar sem `retorne`, ela devolve **nulo**.
- Funções podem se chamar umas às outras e a si mesmas
  (recursão, como o fatorial do capítulo 2).
- Chamar com o número errado de argumentos é erro, e a mensagem
  diz quantos eram esperados.

## 3.7 Erros sob controle: `tentar` / `erro`

```propria
tentar {
  seja x = 10 / 0
  mostre "isso nao aparece"
} erro {
  mostre "Deu erro, mas o programa continua: " + mensagem_erro
}
```

Se qualquer erro acontecer dentro do bloco `tentar`, o bloco é
interrompido e o bloco `erro` executa, com a variável
**`mensagem_erro`** (texto) descrevendo o que houve — incluindo
a linha, no formato `linha 3: ...`. Se nada der errado, o bloco
`erro` é pulado. Um `retorne` dentro de `tentar` **não** é
tratado como erro. O capítulo 6 detalha os erros.

## 3.8 Módulos: `importar`

```propria
importar "modulos/util.propria"
mostre saudacao("Tadao")
```

- `importar "caminho.propria"` executa o outro arquivo no
  escopo atual: as funções e variáveis dele ficam disponíveis.
- O caminho é **relativo ao arquivo que importa**.
- Importar o mesmo módulo duas vezes executa **uma só vez**.
- Módulo inexistente é erro — e pode ser capturado com
  `tentar/erro`.
- Exemplo real: `modulos/util.propria` define `saudacao()` e
  `preco_com_desconto()`; `exemplos/modulos.propria` o usa.

## 3.9 Escopo: onde cada variável vive

A regra atual (definida na v1.6 e refinada na v5.1) tem três
partes:

1. **Bloco não cria escopo.** Dentro de `se`, `enquanto`,
   `para` ou `tentar`, um `seja` vale no escopo atual e
   **continua valendo depois que o bloco fecha**.
2. **Função cria escopo.** Parâmetros e `seja` dentro de uma
   função são **locais**: não aparecem fora e não alteram a
   variável de fora com o mesmo nome.
3. **Declarar é diferente de reatribuir.** `seja x = ...`
   declara no escopo atual. `x = ...` (sem `seja`) sobe a
   cadeia e altera a variável **onde ela foi declarada** — é
   assim que uma função mexe num contador global.

O programa `exemplos/escopo.propria` demonstra a regra inteira:

```propria
seja x = 1
se verdadeiro {
  seja x = 2
  seja y = 5
}
mostre "x depois do bloco: " + x          # 2 (bloco nao cria escopo)
mostre "y criado dentro do bloco: " + y   # 5 (continua existindo)

funcao teste() {
  seja x = 99
  retorne x
}
mostre "dentro da funcao: " + teste()     # 99 (local)
mostre "x global depois da funcao: " + x  # 2 (nao vazou)

seja contador = 0
funcao incrementar() {
  contador = contador + 1                 # sem seja: reatribui o global
}
incrementar()
incrementar()
incrementar()
mostre "contador global: " + contador     # 3
```

## 3.10 Operadores

| Grupo | Operadores | O que fazem |
|---|---|---|
| Aritméticos | `+` `-` `*` `/` `%` | soma, subtração, multiplicação, divisão, resto |
| Comparação | `==` `!=` `<` `<=` `>` `>=` | igual, diferente, menor, menor ou igual, maior, maior ou igual |
| Lógicos | `e` `ou` `nao` | e, ou, negação — produzem `verdadeiro`/`falso` |
| Unários | `-x` `nao x` | negativo, negação |

Regras que importam:

- **Precedência** (do mais fraco para o mais forte): `ou` →
  `e` → comparações → `+` `-` → `*` `/` `%` → unários →
  índices e chamadas. Na dúvida, use parênteses: eles agrupam
  como na matemática.
- `e` e `ou` têm **curto-circuito**: o segundo lado só é
  avaliado se precisar (`falso e ...` nem olha o resto).
- `+` com texto de um dos lados **concatena**, convertendo o
  outro lado com `texto()`: `"Total: " + 8100` vira
  `"Total: 8100"`.
- `/` entre inteiros com resultado exato devolve inteiro;
  quando não é exata, devolve decimal: `7 / 2` é `3.5`.
- `%` é o resto da divisão: `10 % 3` é `1`.

## 3.11 Comentários

```propria
# isto é um comentário de linha inteira
seja x = 1   # e isto é um comentário no fim da linha
```

Tudo do `#` até o fim da linha é ignorado pelo motor.

---

# 4. Tipos e valores

## 4.1 Números

```propria
seja inteiro = 42
seja negativo = -7
seja decimal = 3.14
seja gigante = 2 * 2 * 2   # contas com inteiros sao exatas
```

- Inteiros têm **precisão arbitrária**: não existe "número
  grande demais".
- Decimais são escritos com ponto (`1.6`, `3.14`) e têm a
  precisão de um double de 64 bits.
- `texto()` de um decimal inteiro mostra sem o ponto:
  `texto(2.0)` é `"2"`.

## 4.2 Textos

```propria
seja produto = "Fino Premium Touch"
seja letra = produto[0]          # "F" — texto também se indexa
seja pedaco = produto[0] + produto[1]
mostre tamanho(produto)          # 19 caracteres
```

- Textos vão entre aspas duplas e aceitam os escapes `\n`
  (nova linha), `\t` (tabulação), `\"` (aspas dentro do texto)
  e `\\` (a própria barra).
- Texto indexado devolve o caractere daquela posição, começando
  em 0. Índice fora do tamanho é erro.
- Juntar textos é com `+`. Comparar é com `==`, `<` etc.

## 4.3 Verdadeiro e falso

```propria
seja aberto = verdadeiro
se preco > 1000 e aberto {
  mostre "vende"
}
```

`verdadeiro` e `falso` são os dois valores lógicos. Comparações
e os operadores `e`/`ou`/`nao` produzem esses valores.

## 4.4 Listas

```propria
seja frutas = ["maca", "banana"]
adicionar(frutas, "laranja")       # poe no fim
mostre frutas[0]                   # "maca" — indice comeca em 0
frutas[1] = "uva"                  # troca o item da posicao 1
mostre tamanho(frutas)             # 3
para f em frutas { mostre f }
```

- Lista é escrita entre colchetes, itens separados por vírgula.
  Pode misturar tipos: `[1, "dois", 3]`.
- O índice começa em **0**; índice fora da faixa é erro.
- Atribuir `lista[i] = valor` troca o item (o índice precisa
  existir).
- As funções de lista (`ordenar`, `soma`, `maior`...) estão no
  capítulo 5.

## 4.5 Dicionários

```propria
seja p = {"nome": "Fino Premium", "preco": 2500}
mostre p["nome"]              # "Fino Premium"
p["preco"] = 2000             # muda o preco
p["estoque"] = 12             # chave nova entra no dicionario
mostre chaves(p)              # ["nome", "preco", "estoque"]
```

- Dicionário guarda pares **chave: valor**; as chaves são
  textos.
- A ordem de inserção é garantida: `chaves()` devolve as chaves
  na ordem em que entraram.
- Ler uma chave que não existe é **erro** — teste antes com
  `tem_chave(d, "chave")` ou `contem(d, "chave")`.

## 4.6 Nulo

**Nulo** é o "nenhum valor". Ele não tem literal: você o obtém
quando uma função termina sem `retorne`. Serve para indicar
ausência; a maioria das operações com nulo dá erro, então trate
o retorno das suas funções.

## 4.7 Conversões

```propria
texto(2500)        # "2500" — qualquer valor vira texto
texto(verdadeiro)  # "verdadeiro"
numero("42")       # 42 (inteiro)
numero("3.5")      # 3.5 (decimal, porque tem ponto)
numero("abc")      # ERRO: nao e numero
```

---

# 5. Todas as funções embutidas

A Propria tem **50 funções embutidas** no motor nativo em C
(9.3) e **36** nos motores em Python e no motor em Propria
(8.1) — a diferença são as 14 funções de interface gráfica da
seção 5.9, que só existem no motor C. Fora isso, a biblioteca é
a mesma nos três motores.

## 5.1 Entrada e conversão

### `leia(pergunta)`
Mostra a pergunta e espera você digitar; devolve o que foi
digitado, como texto. A pergunta é opcional.

```propria
seja nome = leia("Qual o seu nome? ")
mostre "Ola, " + nome
```

### `texto(valor)`
Converte qualquer valor para texto, do jeito que o `mostre`
exibe: booleano vira `verdadeiro`/`falso`, decimal inteiro
perde o ponto (`2.0` vira `"2"`).

```propria
mostre "Total: " + texto(8100)   # Total: 8100
```

### `numero(texto)`
Converte um texto em número: sem ponto vira inteiro, com ponto
vira decimal. Se o texto não for número, dá erro (tratável com
`tentar/erro`).

```propria
seja preco = numero("2500") + 100   # 2600
```

## 5.2 Texto

### `linhas(texto)`
Quebra o texto em uma lista de linhas, **descartando as linhas
vazias**.

```propria
seja ls = linhas("um\ndois\ntres")   # ["um", "dois", "tres"]
```

### `juntar(lista, separador)`
Junta os itens da lista num texto só, com o separador entre
eles (cada item é convertido com `texto()`).

```propria
mostre juntar(["um", "dois"], ", ")   # um, dois
```

### `dividir(texto, separador)`
Quebra o texto em lista, cortando em cada ocorrência do
separador. É o inverso de `juntar`.

```propria
seja partes = dividir("2026-11-29", "-")   # ["2026", "11", "29"]
```

### `substituir(texto, de, para)`
Devolve um texto novo trocando **todas** as ocorrências de
`de` por `para`. O texto original não muda.

```propria
mostre substituir("a-b-c", "-", "/")   # a/b/c
```

### `maiusculas(texto)`
Devolve o texto em caixa alta.

```propria
mostre maiusculas("fino")   # FINO
```

### `minusculas(texto)`
Devolve o texto em caixa baixa.

```propria
mostre minusculas("FINO")   # fino
```

### `aparar(texto)`
Tira os espaços (e quebras de linha) das duas pontas do texto.

```propria
mostre "[" + aparar("  oi  ") + "]"   # [oi]
```

### `comeca_com(texto, trecho)`
`verdadeiro` se o texto começa com o trecho.

```propria
se comeca_com("relatorio.txt", "relatorio") { mostre "sim" }
```

### `termina_com(texto, trecho)`
`verdadeiro` se o texto termina com o trecho.

```propria
se termina_com("foto.png", ".png") { mostre "é imagem" }
```

## 5.3 Listas

### `tamanho(valor)`
Quantos itens tem a lista, caracteres tem o texto ou chaves
tem o dicionário.

```propria
mostre tamanho([10, 20, 30])   # 3
mostre tamanho("Fino")         # 4
```

### `adicionar(lista, valor)`
Coloca o valor no **fim** da lista (muda a própria lista) e
devolve a lista.

```propria
seja xs = [1, 2]
adicionar(xs, 3)   # xs vira [1, 2, 3]
```

### `contem(colecao, valor)`
`verdadeiro` se o valor está na lista. Também funciona com
texto (procura um trecho) e com dicionário (procura a chave).

```propria
se contem(["maca", "uva"], "uva") { mostre "tem uva" }
se contem("Fino Premium", "Premium") { mostre "tem trecho" }
```

### `ordenar(lista)`
Devolve uma **nova** lista ordenada; a original não muda.

```propria
mostre ordenar([3, 1, 2])   # [1, 2, 3]
```

### `inverter(lista)`
Devolve uma **nova** lista de trás para frente.

```propria
mostre inverter([1, 2, 3])   # [3, 2, 1]
```

### `soma(lista)`
Soma todos os números da lista.

```propria
mostre soma([2500, 1000, 1100])   # 4600
```

### `maior(lista)`
O maior valor da lista. Lista vazia é erro.

```propria
mostre maior([4, 9, 2])   # 9
```

### `menor(lista)`
O menor valor da lista. Lista vazia é erro.

```propria
mostre menor([4, 9, 2])   # 2
```

### `remover(lista, valor)`
Tira a **primeira** ocorrência do valor da lista e devolve a
lista. Se o valor não estiver, não acontece nada.

```propria
seja xs = [1, 2, 2, 3]
remover(xs, 2)   # xs vira [1, 2, 3]
```

## 5.4 Dicionários

### `chaves(dicionario)`
Lista com as chaves, na ordem em que foram inseridas.

```propria
mostre chaves({"a": 1, "b": 2})   # ["a", "b"]
```

### `valores(dicionario)`
Lista com os valores, na mesma ordem das chaves.

```propria
mostre valores({"a": 1, "b": 2})   # [1, 2]
```

### `tem_chave(dicionario, chave)`
`verdadeiro` se a chave existe. Use antes de ler uma chave que
pode faltar — ler chave ausente é erro.

```propria
se tem_chave(p, "preco") { mostre p["preco"] }
```

### `apagar(dicionario, chave)`
Remove a chave do dicionário e devolve o dicionário. Chave
ausente não é erro.

```propria
apagar(p, "estoque")
```

## 5.5 Arquivos

As duas funções abaixo são **confinadas**: só acessam caminhos
dentro da pasta base do programa (a pasta de trabalho, ou a que
a variável de ambiente `PROPRIA_BASE_DIR` indicar). Tentar sair
com `../` é recusado. É uma proteção: um programa Propria não
mexe no sistema inteiro sem querer.

### `salvar(caminho, conteudo)`
Grava o conteúdo (convertido com `texto()`) no arquivo,
criando as pastas do caminho se precisar. Devolve
`verdadeiro` se gravou e `falso` se algo falhou (inclusive
caminho fora da pasta base) — **sempre confira o retorno**.

```propria
se salvar("dados/nota.txt", "ola\n") {
  mostre "salvou"
} senao {
  mostre "ERRO ao salvar"
}
```

### `carregar(caminho)`
Lê e devolve o texto inteiro do arquivo. Arquivo que não
existe devolve **texto vazio** (`""`), sem erro. Caminho fora
da pasta base é erro (tratável com `tentar/erro`).

```propria
seja conteudo = carregar("dados/nota.txt")
se conteudo == "" { mostre "arquivo vazio ou novo" }
```

## 5.6 JSON

JSON é o formato de texto que a web usa para trocar dados —
e o formato do catálogo da loja (`dados/catalogo.json`).

### `para_json(valor)`
Converte listas e dicionários (e valores dentro deles) em
texto JSON, preservando os acentos.

```propria
mostre para_json({"nome": "Fino", "preco": 2500})
# {"nome": "Fino", "preco": 2500}
```

### `de_json(texto)`
Lê um texto JSON e devolve o valor (lista, dicionário, número,
texto...). Texto vazio ou JSON inválido devolve **lista vazia**
(`[]`), sem erro — por isso o padrão "carregar + de_json"
funciona mesmo quando o arquivo ainda não existe.

```propria
seja catalogo = de_json(carregar("dados/catalogo.json"))
mostre tamanho(catalogo)
```

## 5.7 Sistema e tempo

### `sistema(comando)`
Roda um comando do sistema operacional **com shell** e devolve
a saída dele como texto (sem a quebra de linha do fim). É
poder total: o comando roda como um comando digitado no
terminal. Use só com comandos montados pelo seu próprio
programa — para dados que vêm de fora, use `executar_cmd`.
Pode ser desligado de fora com `PROPRIA_PERMITIR_SISTEMA=0`
(nesse caso, chamar dá erro tratável).

```propria
mostre sistema("hostname")
```

### `executar_cmd(lista)`
Roda um comando **sem shell**: o primeiro item da lista é o
programa e os demais são os argumentos, passados um a um.
Devolve a saída como texto. Como nada passa pelo shell, um
dado externo dentro da lista nunca vira comando — é a forma
segura de chamar programas do sistema. Lista vazia é erro.

```propria
mostre executar_cmd(["echo", "oi"])   # oi
seja partes = executar_cmd(["cat", "/proc/partitions"])
```

### `agora()`
Data e hora de agora, no formato `AAAA-MM-DD HH:MM:SS`.

```propria
mostre agora()   # ex.: 2026-11-29 13:20:00
```

### `argumentos()`
Lista de textos com o que foi digitado depois do nome do
programa na linha de comando.

```propria
# rodando: ./propria apps/gerenciador.propria completo
se tamanho(argumentos()) > 0 e argumentos()[0] == "completo" {
  mostre "modo completo"
}
```

### `ambiente(nome)`
Devolve o valor de uma variável de ambiente do sistema, ou
texto vazio se ela não existir. É assim que os programas leem
configurações como `QBIT_URL`.

```propria
seja url = ambiente("QBIT_URL")
se url == "" { url = "http://localhost:8080" }
```

## 5.8 Rede

### `buscar(url)`
Faz um GET na URL e devolve o corpo da resposta como texto.
Segue redirecionamentos e, no motor C, usa conexão segura
(HTTPS com verificação de certificado). Se a rede falhar ou o
servidor responder erro, a função dá erro — capture com
`tentar/erro`.

```propria
tentar {
  seja pagina = buscar("https://example.com")
  mostre tamanho(pagina)
} erro {
  mostre "sem rede: " + mensagem_erro
}
```

### `requisicao(metodo, url, opcoes)`
O pedido HTTP completo: qualquer método (`"GET"`, `"POST"`,
...), com corpo e cabeçalhos. Devolve um dicionário:

- `"status"` — o código HTTP (200, 404, 500...). **Status de
  erro não é exceção**: ele vem aqui, para o programa decidir.
- `"corpo"` — o corpo da resposta, como texto.
- `"cabecalhos"` — dicionário dos cabeçalhos da resposta, com
  as **chaves em minúsculas** (é assim que se lê o cookie de
  sessão: `cabecalhos["set-cookie"]`).

O terceiro argumento é opcional; quando presente, é um
dicionário com `"corpo"` (texto a enviar) e `"cabecalhos"`
(dicionário de cabeçalhos a enviar).

```propria
seja r = requisicao("POST", "http://localhost:8080/api/v2/auth/login", {
  "corpo": "username=admin&password=segredo",
  "cabecalhos": {"Content-Type": "application/x-www-form-urlencoded"}
})
mostre r["status"]   # 200 se o login foi aceito
```

---

## 5.9 Interface gráfica — GUI (só no motor C, v9.3)

Estas 14 funções desenham janelas de verdade e **só existem no
motor nativo em C** (9.3). Nos outros motores, chamá-las dá
"funcao nao definida". O desenho é o do Python com Tk: a
linguagem comanda (telas, menus, lógica) e o motor desenha,
via Xlib, sem toolkit externo.

Regras gerais:

- Coordenadas em **pixels**, a partir do canto superior
  esquerdo da janela.
- Tema fixo: fundo azul-escuro `#1e3a4c` (a cor do Propria OS),
  texto claro, botões em azul `#2f5d75`.
- Os **ids de elemento são globais**: o número que uma função
  devolve identifica aquele elemento em qualquer janela, e é
  ele que `valor`, `mudar_texto`, `ao_enviar` e
  `adicionar_item` recebem.
- **Funções de retorno (callbacks) são passadas pelo nome** —
  a Propria não trata função como valor. Vale o identificador
  puro (`ao_clicar`) ou o texto (`"ao_clicar"`). Se o nome não
  existir, o erro aparece **na hora do registro**, não no
  clique. `botao`, `ao_enviar` e `temporizador` chamam a função
  **sem argumentos**; `lista` e `imagem` chamam **com um
  argumento**.
- Limites: 32 janelas, 128 elementos por janela, 8
  temporizadores.
- Sem tela gráfica (sem a variável `DISPLAY`), o programa
  falha com mensagem clara pedindo para verificar o `DISPLAY`.

### `janela(titulo, largura, altura)`
Cria uma janela (ainda invisível — ela aparece no `mostrar`) e
devolve o id da janela.

```propria
seja tela = janela("Meu NAS", 420, 300)
```

### `rotulo(janela, texto, x, y)`
Desenha um texto fixo na posição (x, y). Devolve o id do
elemento.

```propria
rotulo(tela, "Painel do NAS", 24, 24)
```

### `botao(janela, texto, x, y, funcao)`
Botão clicável; o tamanho vem do texto (mínimo 80×30). Ao
clicar, chama a função indicada, sem argumentos. Devolve o id
do elemento.

```propria
funcao ao_ligar() { mostre "ligou" }
botao(tela, "Ligar torrent", 24, 80, ao_ligar)
```

### `campo(janela, x, y, largura)`
Campo de texto de uma linha (altura fixa de 28 px). Clicar dá
o foco: digita no fim, Backspace apaga o último caractere.
Devolve o id do elemento.

```propria
seja campo_nome = campo(tela, 24, 42, 300)
```

### `ao_enviar(campo, funcao)`
Registra a função chamada quando apertam **Enter** dentro do
campo. Não devolve nada.

```propria
ao_enviar(campo_nome, ao_adicionar)
```

### `lista(janela, itens, x, y, largura, altura, funcao)`
Lista de textos clicável. Clicar num item o destaca e chama a
função **com o texto do item**. Não tem rolagem: cabem
`altura / 19` itens visíveis. Devolve o id do elemento.

```propria
funcao ao_escolher(item) { mostre "escolhido: " + item }
seja lst = lista(tela, ["Terminal", "Firefox"], 24, 108, 412, 118, ao_escolher)
```

### `adicionar_item(lista, texto)`
Acrescenta um item ao fim da lista e redesenha. Não devolve
nada.

```propria
adicionar_item(lst, "Arquivos")
```

### `valor(elemento)`
Para um **campo**, devolve o texto atual dele. Para uma
**lista**, devolve o item selecionado — ou `""` se nenhum foi
escolhido.

```propria
seja nome = valor(campo_nome)
```

### `mudar_texto(elemento, texto)`
Troca o texto de um **rótulo** ou o conteúdo de um **campo**,
redesenhando na hora. É a peça dos relógios e contadores que
se atualizam. Não devolve nada.

```propria
mudar_texto(rotulo_cont, "Segundos: " + texto(contador))
```

### `temporizador(milissegundos, funcao)`
Chama a função a cada intervalo (mínimo de 10 ms; até 8
temporizadores), enquanto um `mostrar` estiver rodando. Não
devolve nada.

```propria
funcao tique() { mudar_texto(relogio, agora()) }
temporizador(1000, tique)   # a cada 1 segundo
```

### `posicao(janela, x, y)`
Move a janela para a posição (x, y) da tela — antes ou depois
de exibida. É assim que a barra do desktop vai para o rodapé.
Não devolve nada.

```propria
posicao(barra, 0, 760)
```

### `imagem(janela, caminho, x, y, largura, altura)`
Carrega um **PNG ou JPEG** do disco, escala para a caixa
`largura × altura` e desenha. O caminho segue o mesmo
confinamento do `carregar()`; arquivo inexistente ou formato
inválido é erro tratável com `tentar/erro`. Devolve o id do
elemento. **Forma com 7 argumentos** —
`imagem(janela, caminho, x, y, largura, altura, funcao)` —
clicar na imagem chama a função **com o caminho** (é o clique
das miniaturas do app Fotos). Sem transparência nesta versão:
o canal alfa do PNG é descartado.

```propria
imagem(tela, "dados/midia/foto-exemplo.png", 10, 10, 160, 120)
```

### `mostrar(janela)`
Exibe a janela indicada **e todas as outras janelas criadas**
que ainda não apareceram, e roda o laço de eventos até a
**última** janela exibida fechar. Fechar uma janela não
encerra as outras. Não devolve nada.

```propria
mostrar(tela)
```

### `fechar(janela)`
Fecha a janela indicada. Muito usado dentro do próprio
callback de um botão "Fechar". Não devolve nada.

```propria
funcao ao_fechar() { fechar(tela) }
botao(tela, "Fechar", 24, 280, ao_fechar)
```

### Um programa gráfico completo

Este é o espírito do `apps/formulario_gui.propria` (campo,
botão, lista e contador por segundo):

```propria
funcao ao_adicionar() {
  seja t = valor(campo_nome)
  se tamanho(t) > 0 {
    adicionar_item(lista_itens, t)
    mudar_texto(campo_nome, "")
  }
}

funcao ao_escolher(item) {
  mostre "escolhido: " + item
}

funcao tique() {
  contador = contador + 1
  mudar_texto(rotulo_cont, "Segundos: " + texto(contador))
}

seja contador = 0
seja tela = janela("Formulario", 460, 400)
rotulo(tela, "Nome:", 24, 20)
seja campo_nome = campo(tela, 24, 42, 300)
ao_enviar(campo_nome, ao_adicionar)
botao(tela, "Adicionar", 336, 41, ao_adicionar)
seja lista_itens = lista(tela, [], 24, 108, 412, 118, ao_escolher)
seja rotulo_cont = rotulo(tela, "Segundos: 0", 24, 244)
temporizador(1000, tique)
mostrar(tela)
```

Repare em dois detalhes: `tique` usa `contador = contador + 1`
**sem `seja`** — é a regra de escopo da seção 3.9 mexendo na
variável global de dentro da função. E os callbacks são
passados pelo nome (`ao_adicionar`, `tique`), sem parênteses.

---

# 6. Erros: como ler e como tratar

## 6.1 O formato

Um erro que ninguém tratou interrompe o programa (código de
saída 1) com **uma linha só**, sem pilha de texto estranho:

```
Erro: linha 3: division by zero
```

- `linha 3` é a linha do **seu** arquivo `.propria` onde o
  erro aconteceu.
- Quando o erro acontece dentro de funções chamadas, a
  mensagem traz a trilha: algo como
  `... (chamado de externa (linha 2))` — leia de dentro para
  fora: o erro nasceu na função indicada, chamada da linha
  citada.
- Erro de **sintaxe** (programa mal escrito) aponta a linha do
  trecho inesperado, antes de qualquer execução.

## 6.2 Os erros mais comuns

| Mensagem (trecho) | Causa provável | Como resolver |
|---|---|---|
| `division by zero` | divisão (ou resto) por zero | teste o divisor antes, ou capture com `tentar` |
| `posicao invalida: N` | índice fora da lista/texto | confira com `tamanho()` antes de indexar |
| `chave nao encontrada: X` | leu chave que o dicionário não tem | teste com `tem_chave()` antes |
| `funcao nao definida: nome` | chamou função que não existe (ou GUI fora do motor C) | confira o nome; GUI só roda com `PROPRIA_MOTOR=c` |
| `nao e numero: abc` | `numero()` recebeu texto que não é número | valide o texto ou capture com `tentar` |
| `maior() de lista vazia` | `maior`/`menor` em lista sem itens | teste `tamanho(lista) > 0` antes |
| `caminho fora da pasta permitida` | `salvar`/`carregar`/`imagem` tentou sair da pasta base | use caminho relativo dentro da base |
| `sistema() desativado nesta execucao` | rodaram com `PROPRIA_PERMITIR_SISTEMA=0` | é uma trava de segurança de quem executa |
| `espera N argumentos, recebeu M` | chamou sua função com argumentos a mais ou a menos | confira a definição e a chamada |
| limite de passos | loop que não termina | revise a condição do `enquanto` |

## 6.3 Tratar em vez de quebrar

O par `tentar/erro` (seção 3.7) é a ferramenta: qualquer erro
dentro do `tentar` vira a variável `mensagem_erro` no bloco
`erro`, e o programa **continua**. O arquivo
`exemplos/erros.propria` mostra os três casos: erro capturado,
outro erro capturado e o caso em que nada dá errado (o bloco
`erro` é pulado).

```propria
tentar {
  seja lista = [1, 2]
  mostre "Posicao 5: " + lista[5]
} erro {
  mostre "Outro erro tratado: " + mensagem_erro
}
# imprime: Outro erro tratado: linha 3: posicao invalida: 5
```

---

# 7. Programas reais comentados

Os quatro programas abaixo rodam em produção. Ler código real
é o jeito mais rápido de aprender o terreno.

## 7.1 A loja persistente — `apps/loja_persistente.propria`

O catálogo vive num arquivo (`dados/catalogo.txt`) e **não
some quando o programa fecha**. O programa carrega, mostra,
adiciona um produto só se ele ainda não existir e salva de
volta:

```propria
seja texto = carregar("dados/catalogo.txt")
seja linhas_catalogo = linhas(texto)

mostre "Produtos guardados: " + tamanho(linhas_catalogo)
para linha em linhas_catalogo {
  mostre "- " + linha
}

seja novo = "Sérum Facial: 1800"
se contem(linhas_catalogo, novo) {
  mostre "Ja existe: " + novo
} senao {
  adicionar(linhas_catalogo, novo)
  seja ok = salvar("dados/catalogo.txt", juntar(linhas_catalogo, "\n") + "\n")
  mostre "Adicionado e salvo: " + novo
}

mostre "Total de produtos agora: " + tamanho(linhas_catalogo)
```

O que cada trecho faz:

- `carregar` + `linhas`: o arquivo vira uma lista de produtos
  (arquivo novo = texto vazio = lista vazia, sem erro).
- `para linha em ...`: imprime o catálogo, um produto por
  linha.
- `contem`: a trava anti-duplicata — rodar o programa duas
  vezes não cadastra o mesmo produto duas vezes.
- `juntar(lista, "\n")`: remonta o texto do arquivo, e
  `salvar` grava. (A versão `apps/loja_v16.propria` evolui a
  mesma ideia guardando o catálogo em JSON, com
  `para_json`/`de_json`, e confere o retorno do `salvar`.)

## 7.2 O gerenciador — `apps/gerenciador.propria`

O primeiro programa "de produção" da linguagem (v5.0): monta
um relatório do sistema e salva em `dados/relatorio.txt`. É o
programa que o comando `sistema` do Propria OS executa.

```propria
seja linhas_rel = []
adicionar(linhas_rel, "=== Relatorio do sistema ===")
adicionar(linhas_rel, "Gerado em: " + agora())
adicionar(linhas_rel, "Maquina: " + sistema("hostname"))
adicionar(linhas_rel, "Tempo ligado: " + aparar(sistema("uptime")))

se tamanho(argumentos()) > 0 e argumentos()[0] == "completo" {
  adicionar(linhas_rel, "Processos ativos: " + aparar(sistema("ps | wc -l")))
  adicionar(linhas_rel, "Usuario: " + ambiente("USER"))
}

seja texto_rel = juntar(linhas_rel, "\n")
mostre texto_rel
tentar {
  se salvar("dados/relatorio.txt", texto_rel + "\n") {
    mostre "Relatorio salvo em dados/relatorio.txt"
  } senao {
    mostre "ERRO ao salvar o relatorio"
  }
} erro {
  mostre "Falha inesperada: " + mensagem_erro
}
```

Padrões para copiar:

- **Relatório como lista de linhas**: acumula com `adicionar`
  e junta no fim com `juntar(..., "\n")` — o jeito idiomático
  de montar texto grande na Propria.
- **`aparar(sistema(...))`**: a saída de comando do sistema vem
  com espaços e quebra de linha; `aparar` limpa.
- **Modo opcional por argumento**: `argumentos()` decide se o
  relatório é o completo.
- **Salvar com conferência**: o retorno do `salvar` é testado
  **dentro** de um `tentar` — se gravar falhar, o programa
  avisa em vez de fingir sucesso.

## 7.3 O cliente de torrent — `apps/cliente_torrent.propria`

Um cliente completo da Web API do qBittorrent, 100% em
Propria, sem nenhuma ponte em outra linguagem. Ele aplica a
política de seeding 24/7: lista os torrents, compara o ratio
de cada um com a meta e pausa quem já atingiu. Sem o argumento
`aplicar`, só mostra o que faria.

As peças, na ordem em que aparecem no arquivo:

**Configuração por ambiente** — nada de senha no código:

```propria
seja base = ambiente("QBIT_URL")
se base == "" { base = "http://localhost:8080" }
seja meta = numero(ambiente("META_RATIO"))   # (com o devido cuidado se vazio)
```

**Login com cookie de sessão** — o coração do `requisicao()`:

```propria
seja login = requisicao("POST", base + "/api/v2/auth/login", {
  "corpo": "username=" + codificar(usuario) + "&password=" + codificar(senha),
  "cabecalhos": {"Content-Type": "application/x-www-form-urlencoded"}
})
se login["status"] != 200 {
  mostre "Login falhou (HTTP " + login["status"] + ")"
  retorne 0
}
seja cookie = extrair_sid(login["cabecalhos"])
```

Repare: o status HTTP é **testado como valor**, não como
exceção — 401 não quebra o programa, ele decide. E o cookie
sai de `cabecalhos["set-cookie"]` (chaves em minúsculas, como
manda a seção 5.8), cortado no primeiro `;` pela função
`extrair_sid`, escrita com `dividir` + `aparar`.

**A lista e a decisão** — a resposta JSON vira dados da
linguagem com `de_json`, e o laço compara `t["ratio"]` com a
meta:

```propria
seja resposta = requisicao("GET", base + "/api/v2/torrents/info",
                           {"cabecalhos": cabecalhos})
seja torrents = de_json(resposta["corpo"])
seja i = 0
enquanto i < tamanho(torrents) {
  seja t = torrents[i]
  se aplicar e t["ratio"] >= meta e nao estado_pausado(t["state"]) {
    # POST em /api/v2/torrents/stop com o hash do torrent
  }
  i = i + 1
}
```

**Codificação de formulário** — a função `codificar()` troca
caracteres especiais por códigos `%XX` com uma cadeia de
`substituir` — repare que o `%` é substituído **primeiro**,
para não codificar duas vezes os códigos seguintes.

## 7.4 O desktop — `apps/desktop_sessao.propria` (no Propria OS)

A barra do desktop do Propria OS é um programa Propria comum,
rodando na sessão gráfica. Ele desenha **só a barra inferior**
(quem pinta o fundo e os ícones é o PCManFM; quem gerencia as
janelas, por baixo, é o IceWM com a barra dele escondida). As
peças:

**O relógio com data** — `agora()` devolve
`AAAA-MM-DD HH:MM:SS`; a função abaixo remonta para
`DD/MM/AAAA HH:MM:SS` só com `dividir` e concatenação:

```propria
funcao agora_formatado() {
  seja partes = dividir(agora(), " ")
  seja d = dividir(partes[0], "-")
  retorne d[2] + "/" + d[1] + "/" + d[0] + "  " + partes[1]
}
```

**O tique de 1 segundo** — um `temporizador` atualiza o
relógio e, a cada 15 tiques, relê o indicador de dispositivos:

```propria
funcao tique() {
  mudar_texto(relogio, agora_formatado())
  tiques = tiques + 1
  se tiques % 15 == 0 { atualizar_dispositivos() }
}
temporizador(1000, tique)
```

**O indicador de dispositivos** — conta as linhas do
`tailscale status` para mostrar quantos aparelhos estão na
rede VPN (ou `VPN off` quando desconectado), usando
`executar_cmd` + `comeca_com` para reconhecer os estados.

**O menu Iniciar** — uma janela criada na hora do clique, com
uma `lista` de apps (Terminal, Firefox, Arquivos, Fotos e
Vídeos, VPN, Compartilhar, Torrent, Painel do NAS, Monitor,
Gestor de arquivos). Escolher um item lança o app e fecha o
menu. Como `executar_cmd` espera o programa terminar, o
lançamento usa o truque do destacamento:
`executar_cmd(["/bin/sh", "-c", comando + " >/dev/null 2>&1 &"])`
— o `sh` sai na hora e solta o app. Os itens Fotos e Vídeos,
VPN, Compartilhar e Arquivos são **apps escritos em Propria**
(`apps/fotos.propria`, `apps/vpn.propria`,
`apps/compartilhar.propria`, `apps/arquivos.propria`) que usam
a primitiva `imagem()` do motor 9.3.

---

# 8. O shell do Propria OS

O Propria OS abre, no console, um shell escrito na própria
linguagem: o programa `sistema/propria_os.propria`, rodando no
motor nativo em C. O prompt é `propria> `. Tudo que ele aceita
está no comando `ajuda` — e é este capítulo.

## 8.1 Os comandos

| Comando | O que faz |
|---|---|
| `ajuda` | Mostra a ajuda completa: comandos, onde ficam as coisas, portas e como atualizar |
| `versao` | Versão do sistema e do motor (Propria OS 9.0, motor Propria sobre kernel Linux) |
| `agora` | Data e hora de agora |
| `ola` | Roda o programa de demonstração (`exemplos/ola.propria`) |
| `webui` | Mostra o endereço do painel web do NAS (porta 8082) e os endereços de rede |
| `torrents` | Mostra a política de seeding 24/7 (roda `apps/torrent.propria`) |
| `sistema` | Relatório do sistema (roda o gerenciador e mostra o relatório salvo) |
| `servicos` | Lista os serviços do sistema (OpenRC) e o estado deles |
| `apps` | Portas dos apps do NAS (torrent, FTP, SMB, mídia) e o que está ouvindo |
| `discos` | Discos e partições do sistema e a saúde de cada um (SMART) |
| `backup` | Salva um backup da configuração (`.config`) no disco de dados, com a data no nome |
| `vpn` | Estado da VPN (Tailscale): conectado ou não, e os aparelhos |
| `conectar` | Inicia o vínculo com a sua conta Tailscale; o link de login fica gravado em `.config/tailscale-login.txt` |
| `rede` | Endereços de rede desta máquina (para você saber o IP do NAS) |
| `limpar` | Limpa a tela |
| `eco texto` | Repete o texto digitado depois de `eco ` |
| `atualizar` | Verifica e baixa as atualizações do sistema (ver 8.3) |
| `sair` | Reinicia o shell do Propria OS |
| `desligar` | Desliga a máquina |

Comando que o shell não conhece recebe a resposta
`Comando desconhecido: ... (digite 'ajuda')`. E se um comando
der erro por dentro, o shell mostra `Erro: ...` e **continua
rodando** — o laço principal é protegido por `tentar/erro`.

## 8.2 Onde ficam as coisas e as portas

No disco de dados (`/opt/propria/dados`):

- `midia/` — fotos e vídeos: é o que aparece no DLNA da TV e
  no endereço de mídia por HTTPS.
- `downloads/` — onde o torrent baixa os arquivos.
- `arquivos/` — a pasta que o painel web mostra e edita.
- `.config/` — configurações e senhas salvas. **Não apague.**

Serviços na rede de casa (descubra o IP com o comando `rede`):

| Serviço | Porta | Acesso |
|---|---|---|
| Torrent (qBittorrent) | 8080 | `http://IP:8080` |
| Painel web do NAS | 8082 | `http://IP:8082` |
| Mídia por HTTPS | 8443 | `https://IP:8443` |
| DLNA (TV) | 8200 | aparece sozinho na TV |
| FTPS (FTP com TLS) | 21 | usuário `nas` |
| SSH | 22 | usuário `nas` |
| SMB (Windows) | 445 | `\\PROPRIAOS\dados` |

**Senha**: não existe senha de fábrica. No primeiro boot, o
assistente pede para **você** criar uma senha — e essa senha
única vale para tudo: usuário `nas` (FTP, SSH, SMB), painel
web (usuário `admin`) e torrent (usuário `admin`).

## 8.3 Como o `atualizar` funciona

O Propria OS 9.0 é a última versão instalada por imagem. Daí
em diante o sistema se atualiza **em pedaços**: ele é dividido
em componentes versionados — **motor, shell, desktop,
serviços e apps** — e o comando `atualizar`:

1. Lê o repositório configurado em
   `dados/.config/atualizar.conf` e baixa o manifesto
   assinado.
2. **Confere a assinatura** (Ed25519) e a integridade (sha256)
   de cada pacote. Assinatura inválida = atualização abortada,
   nada é gravado.
3. Baixa **só os componentes que mudaram** e grava o plano.
4. A instalação acontece sozinha **no próximo boot**. Se a
   versão nova quebrar o boot, o sistema **volta sozinho**
   para a anterior (rollback automático).
5. A seção de drivers do manifesto é tratada na hora: se um id
   PCI/USB do manifesto for igual ao de um aparelho da
   máquina, os pacotes dele são instalados via `apk`.

O histórico das atualizações fica em `dados/.sistema/ota.log`.

---

# 9. Folha de referência rápida

## 9.1 Sintaxe em uma página

| Escreva assim | Quer dizer |
|---|---|
| `seja x = 10` | declara a variável x |
| `x = 20` | reatribui (sobe a cadeia de escopos) |
| `mostre x` | imprime o valor |
| `leia("Pergunta? ")` | lê o que o usuário digitar |
| `se cond { } senao { }` | decisão |
| `enquanto cond { }` | repete enquanto for verdade |
| `para item em lista { }` | repete para cada item |
| `funcao f(a, b) { retorne ... }` | define função |
| `tentar { } erro { }` | trata erro; o texto vai em `mensagem_erro` |
| `importar "modulo.propria"` | carrega outro arquivo (uma vez só) |
| `# texto` | comentário |
| `lista[0]` / `dicio["chave"]` | índice (começa em 0) |
| `lista[0] = 9` / `dicio["k"] = 9` | atribui no índice |
| `+ - * / %` | contas (`+` com texto concatena) |
| `== != < <= > >=` | comparações |
| `e ou nao` | lógica (com curto-circuito) |

## 9.2 Funções em uma página

| Grupo | Funções |
|---|---|
| Entrada / conversão | `leia(p)`, `texto(x)`, `numero(t)` |
| Texto | `linhas(t)`, `juntar(l, s)`, `dividir(t, s)`, `substituir(t, a, b)`, `maiusculas(t)`, `minusculas(t)`, `aparar(t)`, `comeca_com(t, x)`, `termina_com(t, x)` |
| Listas | `tamanho(v)`, `adicionar(l, x)`, `contem(c, x)`, `ordenar(l)`, `inverter(l)`, `soma(l)`, `maior(l)`, `menor(l)`, `remover(l, x)` |
| Dicionários | `chaves(d)`, `valores(d)`, `tem_chave(d, k)`, `apagar(d, k)` |
| Arquivos | `salvar(caminho, conteudo)`, `carregar(caminho)` |
| JSON | `para_json(v)`, `de_json(t)` |
| Sistema | `sistema(cmd)`, `executar_cmd(lista)`, `agora()`, `argumentos()`, `ambiente(nome)` |
| Rede | `buscar(url)`, `requisicao(metodo, url, opcoes)` |
| GUI (motor C) | `janela(t, l, a)`, `rotulo(j, t, x, y)`, `botao(j, t, x, y, f)`, `campo(j, x, y, l)`, `ao_enviar(c, f)`, `lista(j, itens, x, y, l, a, f)`, `adicionar_item(l, t)`, `valor(e)`, `mudar_texto(e, t)`, `temporizador(ms, f)`, `posicao(j, x, y)`, `imagem(j, caminho, x, y, l, a[, f])`, `mostrar(j)`, `fechar(j)` |

Total: **50 funções** no motor C 9.3; **36** nos motores
Python e no motor em Propria (as 14 de GUI são só do C).

---

# Apêndice A — Variáveis de ambiente e limites

| Variável | Efeito |
|---|---|
| `PROPRIA_MOTOR` | escolhe o motor pelo atalho `./propria`: `c` (nativo), `arvore` (árvore em Python); sem ela, a VM em Python |
| `PROPRIA_BASE_DIR` | pasta base do confinamento de `salvar`/`carregar`/`imagem`; sem ela, a pasta de trabalho |
| `PROPRIA_LIMITE_PASSOS` | máximo de passos de execução antes de interromper (padrão: 50 milhões) — a trava contra loop infinito |
| `PROPRIA_PERMITIR_SISTEMA` | com `0`, desativa `sistema()` e `executar_cmd()` (chamadas dão erro tratável) |
| `PROPRIA_DESKTOP_TESTE` | no desktop do OS, troca os lançamentos por marcadores em arquivo (modo de teste) |

Limites da GUI (motor C): 32 janelas, 128 elementos por
janela, 8 temporizadores (intervalo mínimo de 10 ms), imagens
de origem até 20000×20000 px.

---

# Apêndice B — Os motores e as diferenças entre eles

A Propria tem três motores que executam a mesma linguagem, e a
suíte oficial (`./testar`, 11 programas) exige **a mesma
saída** em todos:

| Motor | Versão | GUI | Observações |
|---|---|---|---|
| VM em Python (padrão) | 8.1 | não | compila para bytecode e executa na VM própria |
| Árvore em Python | 8.1 | não | o interpretador original, de referência |
| Nativo em C | 9.3 | sim | sem Python; rede com TLS; contagem de referências; é o motor do Propria OS |
| Em Propria (`motor.propria`) | 8.1 | não | a linguagem interpretando ela mesma; roda sobre qualquer um dos motores acima |

Diferenças conhecidas e assumidas:

- **GUI só no motor C.** Programa com `janela()` nos outros
  motores falha com "funcao nao definida" — é o aviso certo.
- **Divisão de inteiros gigantes**: acima de 64 bits, o motor
  C é exato; o motor Python aproxima via decimal. Nos números
  do dia a dia, os resultados são idênticos.
- **Velocidade**: o motor C é dezenas de vezes mais rápido que
  os motores em Python (no loop de 300 mil: ~0,05 s contra
  ~2,7 s). O motor em Propria é o mais lento — ele existe como
  marco da linguagem (auto-hospedagem), não como motor de
  produção.
- **Identificadores com acento em código convidado**: o motor
  em Propria ainda não aceita acentos nos nomes dentro do
  programa que ele interpreta; os motores Python e C aceitam.

---

*Fim do manual. A linguagem é sua: o próximo programa quem
escreve é você. Para aprofundar, os arquivos
`ESPECIFICACAO.md` (a especificação formal), `GUI.md` (o
detalhe das primitivas gráficas) e `guia-simples.md` (o guia
de bolso) moram na mesma pasta deste manual.*
