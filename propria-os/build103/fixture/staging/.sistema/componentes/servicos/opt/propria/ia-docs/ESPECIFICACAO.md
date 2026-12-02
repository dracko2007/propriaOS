# Propria — Especificação da linguagem (v2.0)

Nome provisório: **Propria**. Arquivos fonte: extensão `.propria`.
Palavras-chave e textos da linguagem em português. Comentários começam
com `#` e vão até o fim da linha.

## 1. Valores e tipos

| Tipo | Exemplos | Observações |
|---|---|---|
| Número inteiro | `42`, `-7` | precisão arbitrária |
| Número decimal | `1.6`, `3.14` | divisão `/` sempre produz decimal quando não exata |
| Texto | `"Fino Premium"` | escapes: `\n`, `\t`, `\"`, `\\` |
| Booleano | `verdadeiro`, `falso` | resultado de comparações e de `e`/`ou`/`nao` |
| Lista | `[1, "dois", 3]` | ordem garantida, índice começa em 0 |
| Dicionário | `{"nome": "Fino", "preco": 2500}` | chaves são textos; ordem de inserção garantida |
| Nulo | (sem literal) | função sem `retorne` devolve nulo |

Conversões: `texto(x)` formata qualquer valor (booleano vira
`verdadeiro`/`falso`; decimal inteiro vira inteiro, ex.: `2.0` → `2`).
`numero(texto)` converte texto em número e dá erro se não for número.
O operador `+` com um texto de qualquer lado concatena usando `texto()`.

## 2. Expressões

Precedência (da menor para a maior): `ou` → `e` → comparações
(`== != < <= > >=`) → `+ -` → `* / %` → unários (`nao`, `-`) → índices
e chamadas. Parênteses agrupam. `e`/`ou` têm curto-circuito e produzem
booleano. Indexação: `lista[i]`, `dicio["chave"]`; índice fora da faixa
ou chave ausente é erro.

## 3. Comandos

- `seja nome = expr` — cria ou substitui variável (ver escopo).
- `nome = expr` — idem, sem a palavra `seja`.
- `alvo[indice] = expr` — atribui item de lista/dicionário.
- `mostre expr` — imprime o valor com `texto()` e quebra de linha.
- `se cond { ... } senao { ... }` — `senao` é opcional.
- `enquanto cond { ... }`, `para nome em lista { ... }`.
- `funcao nome(p1, p2) { ... }`, `retorne expr` — sai da função com o
  valor; `retorne` fora de função é erro.
- `tentar { ... } erro { ... }` — se um erro ocorrer no primeiro bloco,
  executa o segundo com a variável `mensagem_erro` (texto, inclui a
  linha: `linha 3: division by zero`). `retorne` dentro de `tentar`
  não é tratado como erro.
- `importar "caminho.propria"` — executa o módulo no escopo atual
  (funções e variáveis dele ficam disponíveis). O caminho é relativo
  ao arquivo que importa. Importar o mesmo módulo duas vezes executa
  uma só vez. Módulo inexistente é erro (tratável com `tentar/erro`).

## 4. Escopo (v1.6, refinado na v5.1)

- Blocos (`se`, `enquanto`, `para`, `tentar`) **não** criam escopo:
  `seja` dentro de um bloco vale no escopo atual e persiste após o bloco.
- Funções **criam** escopo: parâmetros e `seja` internos são locais.
- **Declarar ≠ reatribuir (v5.1):** `seja x = ...` declara no escopo
  atual. `x = ...` (sem `seja`) **reatribui**: procura `x` subindo a
  cadeia de escopos e altera onde ele foi declarado (se não existir em
  nenhum, cria no atual). Assim uma função altera um contador global
  com `contador = contador + 1`, mas um `seja` interno continua local.
- Teste normativo: `exemplos/escopo.propria`.

## 5. Erros

Erros de execução interrompem o programa (saída 1) com uma única linha
`Erro: linha N: <mensagem>`, sem traceback. Erros de sintaxe indicam a
linha do token inesperado. Dentro de `tentar`, o erro vira
`mensagem_erro` e o programa continua.

## 6. Biblioteca padrão (funções nativas)

Entrada/saída: `leia(prompt)`, `mostre` (comando).
Texto: `linhas`, `juntar`, `dividir`, `substituir`, `maiusculas`,
`minusculas`, `aparar`, `comeca_com`, `termina_com`, `contem`.
Listas: `tamanho`, `adicionar`, `contem`, `ordenar`, `inverter`,
`soma`, `maior`, `menor`.
Arquivos: `salvar(caminho, texto)` → `verdadeiro`/`falso`;
`carregar(caminho)` → texto (vazio se o arquivo não existe).
JSON: `para_json(valor)`, `de_json(texto)` (texto vazio ou inválido → `[]`).
Conversão: `texto(x)`, `numero(texto)`.
Sistema (v4.0): `sistema(comando)`, `agora()`, `argumentos()`,
`ambiente(nome)`, `buscar(url)`.
Dicionários (v5.1): `chaves(d)`, `valores(d)`, `tem_chave(d, chave)`,
`apagar(d, chave)`; listas: `remover(lista, valor)`.
HTTP (v5.1, cabeçalhos de resposta na v7.1): `requisicao(metodo, url,
opcoes)` → `{"status": n, "corpo": texto, "cabecalhos": {...}}`;
`opcoes` aceita `"corpo"` (texto) e `"cabecalhos"` (dicionário). Os
cabeçalhos da resposta vêm com as chaves em minúsculas
(`cabecalhos["set-cookie"]`) — é assim que um programa lê o cookie
de sessão de uma API. Erros HTTP (404, 500...) voltam como `status`,
sem exceção.
Comandos sem shell (v5.1): `executar_cmd(["echo", "oi"])` — a lista de
argumentos não passa pelo shell, então dados externos na lista não
viram comando.

Resumo criptográfico (v9.4): `sha256(texto)` devolve o resumo
SHA-256 do texto (os bytes UTF-8 dele) em hexadecimal minúsculo
de 64 caracteres. Ex.: `sha256("abc")` =
`ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad`.
Vale nos motores C e Python (e no auto-hospedado, que delega).
Um uso didático está em `apps/cadeia.propria`: um livro-razão da
loja em que cada lançamento guarda o sha256 do anterior, formando
uma corrente que a verificação re-percorre para acusar adulteração.

## 7. Segurança e limites (v5.1)

- **Estado isolado:** cada execução tem seu `ContextoExecucao`
  (módulos importados, linhas, argumentos, contador de passos) —
  rodar dois programas no mesmo processo não vaza estado.
- **Limite de passos:** a execução para com erro ao passar de
  `PROPRIA_LIMITE_PASSOS` passos (padrão 50 milhões) — protege contra
  loop infinito.
- **Arquivos confinados:** `salvar`/`carregar` só acessam caminhos
  dentro da pasta base (`PROPRIA_BASE_DIR` ou a pasta de trabalho).
  Tentativa de sair (`../`) é recusada: `salvar` devolve `falso` e
  `carregar` dá erro tratável.
- **`sistema()` é poder total:** roda com shell e deve receber apenas
  comandos montados pelo próprio programa — nunca dado externo sem
  tratamento. Para dado externo, use `executar_cmd` (sem shell).
  `PROPRIA_PERMITIR_SISTEMA=0` desativa `sistema`/`executar_cmd`.
- **Erros com trilha:** erro não tratado mostra a linha e a cadeia de
  chamadas (`chamado de externa (linha 2)`), e as mensagens comuns do
  motor são traduzidas para português.

## 8. Execução

`./propria arquivo.propria [args...]` executa; `./propria` sem arquivo
abre o modo interativo (REPL). A partir da v3.0, os programas são
compilados para bytecode e executados pela VM da Propria; o motor de
árvore continua disponível como referência (`PROPRIA_MOTOR=arvore`).

**Motor nativo (v6.0, atual v7.1):** `PROPRIA_MOTOR=c ./propria
arquivo.propria` ou `motor-c/propria-c arquivo.propria` —
interpretador em C, sem Python. Implementa esta especificação
inteira: rede com TLS (v7.0), contagem de referências e inteiros
grandes (v7.1). Diferença conhecida: na divisão de inteiros acima
de 64 bits, o motor C é exato e o motor Python aproxima via float.
A suíte (`./testar --motor=c`) garante a equivalência.

## 9. Propria compilada (v10.0 — Etapa 10)

Além dos interpretadores, a Propria agora **compila para código de
máquina**: `./compilar programa.propria` gera um binário nativo
(`-o saida` escolhe o nome; `--so-c arquivo.c` mostra o C gerado).
Por dentro: `compilador.py` reaproveita o lexer/parser/AST de
`propria.py` (a gramática é uma só) e gera C, compilado com
`gcc -O2` contra a biblioteca de runtime `compilado/runtime.c`, que
espelha o modelo de valores do motor C: valores etiquetados com
contagem de referências, inteiros de 64 bits com promoção
automática para bigint (precisão arbitrária) e o mesmo `fmt` dos
motores — a saída é idêntica à dos interpretadores.

- **Cobertura da v1 = a suíte oficial inteira**: os 12 casos passam
  com saída byte a byte igual no host (glibc) e no Alpine/musl.
  Prova: `./testar-compilado.py`. Entram todos os comandos e
  expressões da linguagem e os builtins do núcleo: `leia`,
  `tamanho`, `adicionar`, `contem`, `juntar`, `linhas`, `salvar`,
  `carregar`, `dividir`, `substituir`, `maiusculas`, `minusculas`,
  `aparar`, `comeca_com`, `termina_com`, `ordenar`, `inverter`,
  `soma`, `maior`, `menor`, `texto`, `numero`, `para_json`,
  `de_json`, `sha256` (via OpenSSL, como o motor C), `agora`,
  `argumentos`, `ambiente`, `chaves`, `valores`, `tem_chave`,
  `apagar`, `remover`.
- **Só no interpretador (fora da v1, sem fingir):** `sistema`,
  `executar_cmd`, `buscar`, `requisicao` e todos os builtins de GUI
  (`janela`, `rotulo`, `botao`, `mostrar`, `fechar`, `campo`,
  `lista`, `adicionar_item`, `valor`, `mudar_texto`, `temporizador`,
  `ao_enviar`, `posicao`, `imagem`, `tela`, `tema`, `painel`).
  Usar qualquer um deles num programa compilado é **erro de
  compilação**, nomeando o builtin — nunca C quebrado em silêncio.
- **Diferenças assumidas da v1:** `importar` é resolvido na
  compilação (o módulo entra no binário; o caminho tem de ser
  literal de texto — importar dinâmico é só no interpretador) e
  importar arquivo que não existe continua sendo erro em tempo de
  execução, capturável por `tentar/erro`, com a mesma mensagem.
  Não há limite de passos nem REPL na compilada; erro não tratado
  imprime `Erro: linha N: ...` sem a trilha de chamadas.
- **Desempenho:** tabela completa em `compilado/BENCHMARKS.md`
  (mesmo programa em 4 executores: motor Python, motor C
  interpretado, compilada e Rust). Resumo: a compilada é o executor
  Propria mais rápido nos três programas de benchmark; o Rust
  segue na frente, como esperado de um otimizador maduro.
