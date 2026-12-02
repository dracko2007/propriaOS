# Benchmarks — Propria compilada (Etapa 10, linguagem 10.0)

O mesmo programa, quatro executores. Os programas ficam nesta pasta
(`loop.propria`, `textos.propria`, `numerica.propria` e as contrapartes
`*.rs` em Rust com o mesmo algoritmo); `rodar_bench.py` compila tudo,
confere as saídas idênticas nos 4 executores e mede.

## Resultados (mediana de 5 execuções, segundos)

| Programa | Motor Python (VM) | Motor C interpretado 9.4 | **Propria compilada 10.0** | Rust (rustc -O) |
|---|---|---|---|---|
| loop (300 mil voltas) | 2,707 | 0,078 | **0,062** | 0,001 |
| textos/listas (20 mil itens) | 0,402 | 1,486 | **0,020** | 0,005 |
| numérica (fib(28) + fatorial de 50) | 14,625 | 0,489 | **0,276** | 0,003 |

## Condições da medição

- Máquina: esta célula (AMD EPYC 9D25, 1,5 vCPU compartilhada,
  ~8 GB de RAM), Linux x86_64.
- Tempo de parede do **processo inteiro** (inclui o arranque do
  interpretador/binário), mediana de 5 execuções, via
  `compilado/bench/rodar_bench.py` (rodado em 2026-11-30).
- Compilada: `gcc -O2` (gcc 13.3.0, glibc). Rust: **rustc 1.75.0**
  (pacote `rustc`/`cargo` da distribuição Ubuntu), `rustc -O`.
- As saídas dos 4 executores foram conferidas **idênticas** programa a
  programa antes de medir (o script aborta se divergir) — inclusive o
  fatorial de 50 exato (bigint) e o fib(28) = 317811.

## Leitura honesta dos números

- A compilada é o executor Propria mais rápido nos três programas:
  ~44× o motor Python no loop, ~20× em textos e ~53× na numérica;
  também passa o motor C **interpretado** nos três (em textos, com
  folga: o `ordenar` + concatenação do motor C interpretado são o
  gargalo dele ali — 1,486 s, mais lento até que o Python).
- O Rust segue mais rápido — esperado: é uma linguagem compilada com
  décadas de otimizador (LLVM). No `loop`, o LLVM reduz a soma do
  laço a forma fechada e o 0,001 s é praticamente só o arranque do
  processo; em `textos` e `numérica` a vantagem é de otimizador e de
  tipos estáticos (a Propria compilada carrega valores etiquetados
  dinâmicos, como o motor C). A disputa da Propria é outra:
  simplicidade da linguagem com desempenho de compilada — e nisso os
  números acima mostram que ela saiu da classe dos interpretadores.
- No fatorial de 50, a contraparte Rust usa um bigint mínimo escrito
  à mão (base 1e9, como o runtime da compilada), porque 50! não cabe
  nos inteiros nativos do Rust (nem em u128).
