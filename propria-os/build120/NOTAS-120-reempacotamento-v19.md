# Reempacotamento limpo da build120 → v19 (publicação pendente)

Data: 2026-12-04 ~08:00 JST. Preparação LOCAL apenas — **nada foi ao GitHub** (a Release continua servindo a v18) e o repo local `build100/repo` **não foi tocado** (continua servindo a v24 da cascata). Nenhuma versão nova foi criada além desta v19.

## O que é a v19

Uma única versão limpa, encadeada na v18, com o conjunto final aceito da build120 (recuperação, NOTAS-120.md) — apps **9.3.16**, desktop **9.4.9**, servicos **9.4.16**, motor **9.9**, shell **9.5.10**. As versões dos componentes **não** subiram: é remontagem das árvores finais, não uma nova rodada.

- **anterior** = `84f3fb5014269a5358e14310d719f86289b50a8af146f90314da0e14ffbe8772` (sha256 da v18)
- **sha256(manifesto.json)** = `0c1e96833638c250870acf1b3d9f25821c99c39b7584e41e3967deb2ac369e3c`

## As duas correções

1. **Fix do CUPS — CONFIRMADO DENTRO DO PACOTE.** A árvore `comp-servicos` já trazia a correção da recuperação (`impressoras.sh` linha 190: `nc -l -p 9101 > teste.ps < /dev/null 2>>"$LOG" &` + comentário explicando o bug). O tarball reempacotado foi comparado com o tarball original 9.4.16: **lista de membros idêntica e o ÚNICO arquivo com conteúdo diferente é o `impressoras.sh`**, com exatamente essa mudança. O bug (página de teste indo para o log, teste.ps com 0 bytes) não existe mais no pacote.
2. **Fix pgrep da build119 — JÁ ESTAVA NA ÁRVORE.** `diff` entre `build119/fix-v19-candidato/drivers.sh-9.4.12` e `build120/comp-servicos/opt/propria/sistema/drivers.sh`: **arquivos idênticos**. O conserto (troca de `pgrep -x` por `pidof acpid` / `pidof bluetoothd` nas linhas 61, 69, 123, 125) já vinha no conjunto aceito da build120 — ou seja, a v19 o publica junto, e o candidato avulso "servicos 9.4.12" da build119 **morre aqui** (não precisa mais existir como versão separada). Nenhuma aplicação manual foi necessária; registrado apenas.

## Componentes e hashes (staging: `github-ota/v19-clean/`)

| componente | arquivo | sha256 |
|---|---|---|
| apps 9.3.16 | apps-9.3.16.tar.gz (80.833 B) | `3e6d3a256b090abd816a420814e65497054005ddad4a850bef9bf0801c791614` |
| desktop 9.4.9 | desktop-9.4.9.tar.gz (38.698 B) | `aa3abae60a569b2f197440aa50f897448ea322f39e81321f5e09ceb6fbaf5793` |
| motor 9.9 | motor-9.9.tar.gz (134.403 B, reusado da v18, byte-idêntico) | `64e12f6065072adbf40da6e51287708a9ed5ea7e050431aade5b7a5cd849d3d6` |
| servicos 9.4.16 | servicos-9.4.16.tar.gz (358.510.931 B) | `a824f0a118f7574791ad7001eb4928ee5721a6ea37d0a3cedced8ce952c2a782` |
| shell 9.5.10 | shell-9.5.10.tar.gz (1.094.689 B, reusado da v18, byte-idêntico) | `a4ef8ed63625255526394eba617bf876263f710a5f1594396228881815accf1b` |

Reempacotamento: `tar --numeric-owner --owner=0 --group=0 -czf <arquivo> -C comp-<X> .` — a mesma receita das rodadas anteriores. Prova: os tarballs de **apps e desktop saíram byte-idênticos** aos originais (mesmo sha256 e mesmo tamanho), o que confirma receita exata e árvores inalteradas. O servicos difere do original só pelo fix do CUPS (ver acima). `tar --compare` do servicos contra a árvore: exit 0, sem diferenças (o "Gid differs" do apps no compare é artefato conhecido do `--group=0` contra a árvore de trabalho; o hash byte-idêntico prevalece).

## Assinatura

- Assinado com a chave privada do workspace (`assinatura/chave-privada.pem`, usada no lugar, nunca copiada).
- `manifesto.json.sig` (64 B) **verificado**: `openssl pkeyutl -verify -rawin -pubin -inkey assinatura/chave-publica.pem` → "Signature Verified Successfully".
- Método conferido contra a v18 (a assinatura da v18 também verifica com o mesmo comando).
- Chave pública do workspace == derivada da privada (`openssl pkey -pubout` + diff).

## Walk link e simulação da caminhada

- `manifesto-18.json` / `.sig` no staging são cópia byte-exata do par da v18 (`sha256(manifesto-18.json)` = `84f3fb50…` = anterior da v19).
- Links de caminhada já vivos no GitHub (conferidos por download público): manifesto-15 = `4a638ef9…`, manifesto-16 = `c276312a…`, manifesto-17 = `dab338d4…`.
- Simulação da lógica da shell 9.5.10: um notebook na **v15** vê a v19 (anterior 84f3fb50… ≠ seu histórico), baixa manifesto-18 (84f3fb50…), -17 (dab338d4…), -16 (c276312a…), -15 (4a638ef9…) — todos presentes após a publicação da v19 — e ancora os intermediários até aplicar a v19. **A caminhada fecha.**

## Aceite do conjunto reempacotado

**Não houve novo aceite em guest a partir desta sessão**: o SSH ao rig KVM foi barrado pelo proxy (403, "read_only_preparation" — sessão de preparação em segundo plano não tem aprovação interativa para o Tailscale). Cobertura que sustenta a publicação:
- O conjunto é o mesmo aceito em guest na recuperação (NOTAS-120.md), com a única diferença material sendo o fix do CUPS, ele próprio **re-provado em guest** pela recuperação (Teste-7, 234 bytes, `cmp` idêntico ao testprint).
- Apps/desktop byte-idênticos aos aceitos; servicos difere só no arquivo já re-provado; motor/shell são os mesmos arquivos já publicados na v18.
- Se a conversa principal quiser o selo completo, rode um aceite rápido do staging no rig antes de publicar (guest instalado na v18 → `atualizar` → v19 → boot + `impressoras.sh teste` + `drivers.sh estado`).

## Para publicar (conversa principal, quando o dono aprovar)

Ordem, com o helper `gh_ota.py` (release `ota`, id 466430482):
1. Upload de `manifesto-18.json` + `.sig` (walk link).
2. Upload dos 5 tarballs.
3. Flip do manifesto: `delete-asset` dos atuais (manifesto.json/.sig da v18) e upload de `manifesto.json` + `.sig` da v19 **por último**.
4. Verificação pública: `curl -sL .../download/ota/manifesto.json | sha256sum` deve dar `0c1e9683…`.

Atenção à numeração: a cascata local v19–v24 da build120 **continua só local** e seu número v19 colide com esta v19 limpa — a cascata é histórico interno e não vai ao GitHub. O repo local `build100/repo` continua servindo a v24 até a conversa principal decidir o contrário.
