# Minha linguagem — guia simples

## Como rodar (só 1 comando agora)

Na pasta `linguagem-propria`:

```sh
./propria exemplos/ola.propria
```

## As palavras da linguagem

| Escreva assim | Quer dizer |
|---|---|
| `seja x = 10` | guarde 10 na variável x |
| `mostre x` | mostre o valor de x na tela |
| `leia("Qual seu nome? ")` | pergunta e espera você digitar |
| `se ... { } senao { }` | se for verdade, faça isso; se não, faça aquilo |
| `enquanto ... { }` | repita enquanto for verdade |
| `funcao dobro(n) { retorne n * 2 }` | crie um comando novo chamado dobro |
| `seja frutas = ["maca", "banana"]` | uma lista com dois itens |
| `frutas[0]` | o primeiro item da lista |
| `tamanho(frutas)` | quantos itens tem a lista |
| `para fruta em frutas { mostre fruta }` | faça isso para cada item da lista |
| `seja p = {"nome": "Fino", "preco": 2500}` | um dicionário: nome e preço juntos |
| `p["nome"]` e `p["preco"]` | pegue o nome ou o preço do produto |
| `p["preco"] = 2000` | mude o preço do produto |
| `salvar("dados/catalogo.txt", texto)` | guarde o texto num arquivo; devolve `verdadeiro` ou `falso` se der erro |
| `carregar("dados/catalogo.txt")` | leia o texto do arquivo de volta; se não existir, devolve texto vazio |
| `tentar { ... } erro { ... }` | tente executar; se der erro, execute o bloco `erro` (a variável `mensagem_erro` guarda o que houve) |
| `dividir(texto, ";")` | quebre o texto em lista usando o separador |
| `substituir(texto, de, para)` | troque um trecho do texto por outro |
| `maiusculas(texto)` / `minusculas(texto)` | texto em caixa alta / baixa |
| `aparar(texto)` | tire os espaços das pontas do texto |
| `comeca_com(texto, x)` / `termina_com(texto, x)` | verdadeiro se o texto começa/termina com x |
| `ordenar(lista)` | a lista em ordem (não muda a original) |
| `inverter(lista)` | a lista de trás pra frente |
| `soma(lista)` / `maior(lista)` / `menor(lista)` | soma, maior e menor valor da lista |
| `texto(x)` / `numero(texto)` | transforme em texto / transforme texto em número |
| `sistema("df -h")` | rode um comando do sistema e devolva a saída |
| `agora()` | data e hora de agora, ex.: `2026-11-28 13:20:00` |
| `argumentos()` | lista do que foi digitado depois do nome do programa |
| `ambiente("HOME")` | valor de uma variável do sistema |
| `buscar("https://...")` | baixe o conteúdo de um endereço da web (HTTP) |
| `requisicao("POST", url, {"corpo": "...", "cabecalhos": {...}})` | pedido HTTP completo; devolve `{"status": ..., "corpo": ..., "cabecalhos": {...}}` (chaves em minúsculas) |
| `executar_cmd(["echo", "oi"])` | rode um comando SEM shell (seguro pra dado de fora) |
| `chaves(d)` / `valores(d)` | listas das chaves / dos valores de um dicionário |
| `tem_chave(d, "nome")` | verdadeiro se o dicionário tem essa chave |
| `apagar(d, "nome")` | tire uma chave do dicionário |
| `remover(lista, valor)` | tire a primeira ocorrência do valor da lista |
| `x = 5` (sem `seja`) | reatribua: muda a variável onde ela foi declarada, mesmo de dentro de uma função |
| `importar "modulos/util.propria"` | carregue outro arquivo `.propria` (caminho relativo ao arquivo que importa); importar duas vezes carrega uma só |
| `para_json(produtos)` | transforme listas/dicionários em texto JSON |
| `de_json(texto)` | leia o texto JSON de volta como listas/dicionários; texto vazio vira lista vazia |
| `linhas(texto)` | quebre o texto em uma lista de linhas |
| `juntar(lista, "\n")` | junte a lista de volta em um texto |
| `contem(lista, valor)` | verdadeiro se o valor já está na lista |
| `adicionar(lista, valor)` | coloque um item no fim da lista |
| `# texto` | comentário, o computador ignora |

## Regra de escopo (definida na v1.6)

- **Bloco não cria escopo novo.** Dentro de `se`, `enquanto` ou `para`,
  `seja x = ...` cria ou troca a variável do escopo atual — e ela
  continua valendo depois que o bloco fecha (estilo Python).
- **Função cria escopo novo.** `seja` dentro de uma `funcao` é local:
  não aparece fora dela e não altera a variável de fora com o mesmo nome.
- Teste que prova a regra: `./propria exemplos/escopo.propria`
  (esperado: x vira 2 no bloco, y criado no bloco vale 5 fora dele,
  e o x de dentro da função, 99, não vaza).

## Como ela funciona, em 3 passos

1. **Ler** — o programa lê o seu arquivo e separa as palavras.
2. **Entender** — ele monta a ordem: o que vem primeiro, o que está dentro do `se`, o que a função faz.
3. **Executar** — ele segue essa ordem e mostra o resultado.

É como uma receita: ler os ingredientes, entender os passos e cozinhar.

## Um programa completo

```
seja nome = leia("Qual o seu nome? ")
mostre "Ola, " + nome + "!"
```

## v1.5 — a loja de verdade guarda os produtos

`apps/loja_persistente.propria` carrega `dados/catalogo.txt`, mostra os
produtos, adiciona um novo só se ele ainda não existir (`contem`) e salva
de volta. Rode duas vezes: na segunda ele diz "Ja existe" e não duplica.

```sh
./propria apps/loja_persistente.propria
```

## v1.6 — catálogo estruturado, sem os furos da v1.5

`apps/loja_v16.propria` guarda o catálogo em `dados/catalogo.json`, com
cada produto como dicionário `{"nome": ..., "preco": ...}`:

- Nome com dois pontos (ex: "Kit Capilar: Shampoo + Condicionador") não
  quebra mais nada, porque não é mais texto solto separado por `:`.
- A duplicata é checada pelo **nome**: mesmo nome com outro preço é
  bloqueado ("Ja existe").
- O retorno do `salvar()` é verificado: se falhar, o programa avisa
  "ERRO ao salvar" em vez de quebrar ou fingir que salvou.

```sh
./propria apps/loja_v16.propria
```

## v1.7 — tratar erros e modo interativo

- `tentar { ... } erro { ... }`: se algo der errado no bloco `tentar`,
  o programa roda o bloco `erro` (com `mensagem_erro`) em vez de quebrar.
  Exemplo: `./propria exemplos/erros.propria`
- Erro sem tratamento agora aparece limpo — `Erro: division by zero` —
  sem aquela pilha de texto do Python (traceback).
- `./propria` sem arquivo abre o modo interativo: digite comandos um a
  um (`propria> `) e `sair` para encerrar. As variáveis ficam guardadas
  entre um comando e outro.

## v1.9 — biblioteca padrão de texto e listas

Novas funções: `dividir`, `substituir`, `maiusculas`, `minusculas`,
`aparar`, `comeca_com`, `termina_com`, `ordenar`, `inverter`, `soma`,
`maior`, `menor`, `texto` e `numero`. Exemplo completo:
`./propria exemplos/texto_listas.propria` (a soma dos preços do
catálogo, 8100, sai só com `soma(precos)`).

## v2.0 até v5.0 — de brinquedo a ferramenta de produção

- **v2.0**: erros mostram a linha (`Erro: linha 3: ...`), especificação
  escrita em `ESPECIFICACAO.md` e testes automáticos: `./testar`
  (11 casos, todos têm que passar).
- **v3.0**: por dentro, o programa é compilado para bytecode e roda
  numa máquina virtual própria, como o Python faz. Nada muda no código
  `.propria`.
- **v4.0**: funções de sistema — `sistema()`, `agora()`, `argumentos()`,
  `ambiente()` e `buscar()` (web).
- **v5.0**: programa real `apps/gerenciador.propria` (relatório do
  sistema, pronto pro NAS) e pacote único: `./criar_pacote.sh` gera
  `dist/propria`, um executável só com a linguagem inteira.

## v5.1 — endurecimento pra produção

- **Escopo corrigido:** `seja` declara (local); sem `seja`, a atribuição
  sobe e muda a variável original — função agora altera contador global.
- **Estado isolado por execução:** dois programas no mesmo processo não
  vazam módulos nem argumentos um pro outro.
- **Limite de passos:** loop infinito é interrompido com erro claro
  (configurável em `PROPRIA_LIMITE_PASSOS`).
- **Arquivos confinados:** `salvar`/`carregar` não saem da pasta base
  (`../` é recusado). `PROPRIA_PERMITIR_SISTEMA=0` desativa comandos.
- **Erros melhores:** mensagens em português e trilha de chamadas
  (“chamado de externa (linha 2)”).
- **`requisicao()`** faz HTTP completo (POST, cabeçalhos, status) e
  **`executar_cmd()`** roda comando sem shell.

## v6.0 — motor nativo em C (sem Python!)

A Propria agora roda **sem Python**: um motor escrito em C, na pasta
`motor-c/`. Os programas `.propria` são os mesmos.

```
motor-c/compilar.sh                      # compila (uma vez)
PROPRIA_MOTOR=c ./propria exemplos/ola.propria
```

- Velocidade: no teste do loop de 300 mil, 2,74s (Python) → 0,05s
  (C) — umas **55 vezes mais rápido**.
- A suíte `./testar --motor=c` confirma: 11/11, saída idêntica.
- Desde a v7.0 a rede (`buscar`/`requisicao`) também existe no motor
  C, com conexão segura (TLS) e verificação de certificado.
- **v7.1:** o motor C agora **cuida da própria memória** (contagem de
  referências): num loop de 200 mil voltas criando listas e textos, o
  consumo caiu de 352 MB pra 11 MB e fica estável — aguenta rodar
  24/7 no NAS sem vazar. E **inteiros grandes**: contas exatas com
  números de qualquer tamanho (`50!`, `2^200`), igual ao Python.
- **Cliente torrent em Propria (`apps/cliente_torrent.propria`):** a
  ponte Python foi aposentada — o app fala direto com a Web API do
  qBittorrent usando `requisicao()` (login com cookie de sessão,
  lista os torrents, pausa quem atingiu a meta de ratio). Configure
  `QBIT_URL`, `QBIT_USER`, `QBIT_PASS` e rode com `aplicar` pra
  pausar de verdade; sem argumento, só mostra o que faria.

O caminho completo até a maturidade está em `ROADMAP.md`, na mesma pasta.

## v1.8 — módulos com `importar`

Programes grandes agora se dividem em arquivos: `importar
"modulos/util.propria"` carrega as funções e variáveis do outro arquivo
(o caminho é relativo ao arquivo que importa). Importar o mesmo módulo
duas vezes carrega uma só. Exemplo: `./propria exemplos/modulos.propria`
— usa `modulos/util.propria` com `saudacao()` e `preco_com_desconto()`.

## Próximo passo, quando quiser

- Dar um nome definitivo para a linguagem
- Decidir o motor: continuar em Python (mais fácil de mudar) ou reescrever em outra linguagem (sem depender do Python)


## Novidade da v8.0: a Propria escrita em Propria

O `motor.propria` é o interpretador da sua linguagem escrito nela mesma
(auto-hospedagem — o mesmo marco que Rust, Go e TypeScript alcançaram).
Para rodar um programa através dele:

```
./propria motor.propria exemplos/ola.propria
```

O programa convidado roda igualzinho — mesmos resultados e mesmos erros —
só que quem está executando é código Propria, não Python nem C. O motor de
baixo (Python ou C) serve apenas de "chave de ignição". E funciona até em
três níveis: o motor em Propria rodando o motor em Propria rodando o seu
programa.

## Novidade da v9.0: interface gráfica em Propria (só no motor C)

Agora dá para desenhar janelas escrevendo só código `.propria` — a
linguagem comanda, o motor C desenha (via Xlib), igual ao Python com Tk:

```
funcao ao_clicar() { mostre "clicou!" }
seja tela = janela("Meu NAS", 420, 300)
rotulo(tela, "Painel do NAS", 24, 24)
botao(tela, "Ligar", 24, 80, ao_clicar)
mostrar(tela)
```

Tem `janela`, `rotulo`, `botao`, `mostrar` e `fechar`. O exemplo completo
é o `apps/painel_gui.propria` e o manual das primitivas é o `GUI.md`.
Por enquanto a GUI existe só no motor C (v9.0); os motores em Python
continuam na v8.1.

## Novidade da v9.4: sha256 e a cadeia da loja

`sha256("abc")` devolve o "resumo" (a impressão digital) do texto:
64 letrinhas hexadecimais que mudam por completo se uma vírgula do
texto mudar. Serve para conferir integridade. O programa de exemplo
`apps/cadeia.propria` usa isso para montar o livro-razão da loja
como uma corrente: cada venda guarda o sha256 da venda anterior,
então adulterar um lançamento antigo quebra a corrente — e a
verificação do próprio exemplo aponta o elo quebrado.

## Novidade da v10.0: Propria compilada — o programa vira binário

Até a v9, rodar um programa `.propria` precisava de um motor
interpretando. Agora dá para **compilar** o programa: ele vira um
arquivo executável de verdade, igual a um programa em C ou Rust,
que roda sozinho, sem interpretador:

```
./compilar exemplos/ola.propria     # cria o binário ./ola
./ola                               # roda direto, rapidíssimo
```

Por dentro, o `compilador.py` lê o programa com o mesmo parser da
linguagem, gera código C e compila com o gcc. A saída é idêntica à
dos interpretadores — a prova é o `./testar-compilado.py`, que
compila os 12 programas da suíte oficial e confere a saída letra por
letra (12/12 no computador e 12/12 no Alpine do Propria OS).

Nem tudo compila nesta primeira versão: programas que usam janela
gráfica (`janela`, `botao`...), rede (`buscar`, `requisicao`) ou
comandos do sistema (`sistema`) continuam rodando no interpretador.
Se tentar compilar um programa assim, o compilador avisa com um
erro claro, dizendo qual foi o builtin — ele nunca entrega um
binário quebrado. Os números de velocidade (compilada × motores ×
Rust) estão em `compilado/BENCHMARKS.md`.
