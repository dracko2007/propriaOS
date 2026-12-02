# Minha Linguagem — v1

Nome e extensão provisórios: **Propria** / arquivos `.propria`. Pode trocar quando quiser.

## Como rodar

```sh
./propria exemplos/ola.propria
```

## Novidades da v1.1

- Atalho `./propria` — não precisa mais escrever `python3 propria.py`
- `leia("pergunta")` — pergunta algo e espera a resposta digitada (exemplo em `exemplos/pergunta.propria`)
- Guia simples em português: `guia-simples.md`

## O que já funciona na v1

- `seja x = 10` — criar variável
- `mostre expr` — mostrar na tela
- Números, textos entre aspas, `verdadeiro` / `falso`
- Contas: `+ - * / %` e comparações `== != < <= > >=`
- Lógica: `e`, `ou`, `nao`
- `se condicao { ... } senao { ... }`
- `enquanto condicao { ... }`
- `funcao nome(a, b) { retorne ... }` — inclusive recursão
- Comentários com `#`
- **v1.2 — listas:** `seja frutas = ["maca", "banana"]`, `frutas[0]`, `tamanho(frutas)`, `adicionar(frutas, "laranja")` e `para fruta em frutas { mostre fruta }`

## Como ela funciona por dentro

1. **Lexer** — quebra o texto em palavras/símbolos (tokens)
2. **Parser** — monta a árvore do programa a partir dos tokens
3. **Interpretador** — anda na árvore e executa

## Próximos passos possíveis

- Listas e dicionários
- Ler dados do teclado (`leia`)
- Erros com número da linha
- Um nome definitivo e um comando próprio: `propria ola.propria`
