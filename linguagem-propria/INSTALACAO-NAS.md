# Propria 8.0 no NAS — instalação

Pacote com os motores da Propria e a camada de sistema/gerenciamento
(a parte "OS" de hoje: gerenciador de torrents e relatórios do sistema
rodando sobre o Linux do NAS — o kernel continua sendo o Linux).

## Conteúdo

- `propria.py` + `./propria` — motor em Python (VM de bytecode; `PROPRIA_MOTOR=arvore` usa o motor árvore)
- `motor-c/propria.c` + `motor-c/compilar.sh` — motor nativo em C (o mais rápido)
- `motor-c/propria-c` — binário já compilado para **Linux x86_64**; se o seu NAS for ARM, recompile (abaixo)
- `motor.propria` — o motor escrito em Propria (auto-hospedado, v8.0)
- `sistema/` e `apps/` — camada de sistema: gerenciador de torrents (qBittorrent), relatório do sistema, loja
- `exemplos/`, `modulos/`, `testes/`, `./testar` — exemplos e a suíte de testes
- `ESPECIFICACAO.md`, `ROADMAP.md`, `guia-simples.md` — documentação

## Instalação

Descompacte numa pasta do NAS, por exemplo `/volume1/propria` (Synology)
ou `~/propria`:

```
unzip propria-8.0-nas.zip
cd linguagem-propria
```

### Opção A — motor em Python (funciona em qualquer NAS com Python 3)

```
./propria exemplos/ola.propria
./propria apps/gerenciador.propria
```

### Opção B — motor nativo em C (recomendado, ~55x mais rápido)

Precisa de gcc e das bibliotecas OpenSSL de desenvolvimento
(Debian/Ubuntu: `sudo apt install gcc libssl-dev`; no Synology, use o
Entware ou um contêiner Docker com essas ferramentas):

```
cd motor-c
./compilar.sh
cd ..
PROPRIA_MOTOR=c ./propria exemplos/ola.propria
```

Se o NAS for x86_64, o binário `motor-c/propria-c` incluído já funciona
direto, sem compilar.

### Opção C — motor auto-hospedado (a Propria rodando ela mesma)

```
./propria motor.propria exemplos/ola.propria
```

## Testar tudo

```
./testar                  # motor Python (VM)
./testar --motor=c        # motor C
./testar --motor=propria  # motor em Propria sobre o Python
```

Resultado esperado: `11/11 testes passaram.` em cada um.

## Torrents 24/7 (camada de sistema)

1. Instale o qBittorrent no NAS e ative a Web UI (porta 8080).
2. Rode o cliente em Propria (ele fala com a API do qBittorrent):

```
QBIT_SENHA=sua-senha ./propria apps/cliente_torrent.propria
QBIT_SENHA=sua-senha ./propria apps/cliente_torrent.propria aplicar
```

Sem `aplicar`, ele só mostra o que faria (pausar torrents que atingiram a
meta de ratio). Veja os comentários no topo de `apps/cliente_torrent.propria`.
