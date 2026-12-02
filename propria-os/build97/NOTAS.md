# Propria OS — Correção estrutural: starters novos no boot (build97)

Data: 2026-11-30. Base: OS 9.1 + OTA cumulativo. Tudo via OTA,
nenhuma imagem nova. Trabalho em `~/workspace/propria-os/build97/`.

## O defeito (provado na Etapa 7, logs build96/logs/debug96*.log)

O serviço `local` do OpenRC expande a lista `/etc/local.d/*.start`
UMA vez, com os arquivos da IMAGEM 9.1 (a raiz é RAM e o
sombreamento de componentes, `02-componentes.start`, acontece
depois da expansão). Starter substituído roda com conteúdo novo
(o nome já estava na lista); starter com NOME NOVO nunca entra
na fila, em nenhum boot. Vítimas da Etapa 6: o laço do backup
automático (`95-backup.start`) e o espelho do ota.log para a
corrente de eventos (`96-eventos.start`) nunca rodaram no boot —
as provas da Etapa 6 foram por invocação manual (a lógica estava
e continua provada; faltava subirem sozinhos).

## A correção (componente servicos 9.2.1 → 9.2.2)

Padrão da Etapa 7, estendido: quem lança é o **`40-midia.start`**
— starter que JÁ está na lista da imagem, substituído por este
componente. Escolha documentada: posição 40 (≥10, bem depois do
aplicador `01` e do sombreamento `02`) e este starter já exige o
disco de dados montado, pré-condição dos dois serviços. Ao fim do
bloco da Etapa 7 (vigia do publicar, intacto), o 40-midia agora:

1. **Espelho de eventos** (one-shot): roda
   `python3 /opt/propria/sistema/evento.py espelhar` — pega,
   neste mesmo boot, as linhas "atualizacao aplicada" que o
   aplicador 01 acabou de gravar no ota.log. Idempotente pelo
   offset (`.sistema/eventos-ota.offset`): rodar de novo não
   duplica elos, por isso não precisa de guarda de processo.
2. **Laço do backup**: lança o `while true; backup.py ciclo;
   sleep 3600` em background, com **guarda anti-duplicidade por
   /proc** (`grep -qs 'backup.py ciclo' /proc/[0-9]*/cmdline`),
   a mesma do vigia do publicar.

Ordem intencional dentro do starter: espelho ANTES do laço, para
o elo `atualizacao-aplicada` deste boot preceder os elos do ciclo
de backup na corrente.

`95-backup.start` e `96-eventos.start` continuam no componente
como documentação/ponto oficial para imagens futuras, com nota
explícita no cabeçalho de que NESTA base quem lança é o
40-midia.start; o 95 ganhou também a guarda por /proc (não tinha)
para os dois caminhos coexistirem sem duplicar numa imagem
futura. Invocação manual intacta: `backup.py ciclo [--forcar]`,
`backup agora` no shell e `evento.py espelhar` seguem chamáveis
(backup.py e evento.py NÃO foram tocados).

## Versões publicadas (repo build97/repo, cumulativo)

| componente | versão | mudança |
|---|---|---|
| motor | 9.4 | inalterado (pacote build96) |
| desktop | 9.2.2 | inalterado |
| apps | 9.3.1 | inalterado |
| shell | 9.3.0 | inalterado |
| servicos | 9.2.1 → **9.2.2** | 40-midia lança espelho + laço do backup; notas/guarda no 95 e no 96 |

Manifesto **v5**, `"anterior"` =
`070bb9d8f7f5487c321ed6a178a66ec7d74b2b2268020eb37856464a7ceca337`
(sha256 do v4/build96), assinado com a chave do projeto e
verificado com a pública antes do aceite.
- servicos-9.2.2.tar.gz: 104884 bytes, sha256
  `118cb321d9422c128ee91189107cc6d9e1c955e015f847038328709fa15869df`
- manifesto v5: sha256
  `f4ba36bc9d25f9269609a5efd8d57978be9f838a21d96a3804981ac1fdfbed40`

## Aceite QEMU (9.1 pristine + disco PROPRIA_BACKUP NOVO de 512MB)

Driver `testar_ota97.py`, log `logs/driver97.log`, resumo
`logs/aceite97.log`: **43/44** — a única "falha" é artefato de
parsing do próprio driver (regex de contagem consumia a quebra
de linha entre os dois números); o segmento bruto `SEG-WHILE`
mostra as contagens reais **1 e 1** (ver Prova 4). Disco de
backup criado fresco para este aceite (o de build96 trazia 4
pastas do aceite da Etapa 6 e sujaria a contagem).

Cenário: boot 1 = senha pelo fluxo conhecido + `atualizar` com o
repo build97 (baixou os 5 componentes; servicos 9.0 → 9.2.2) +
truque de cenário documentado: `backup-estado.txt` semeado com
`ultima=2020-01-01 00:00:00` (vencido) e marcador em
`midia/marcador97.txt`. Nenhum comando de backup/eventos foi
dado nos boots 2 e 3 antes das inspeções.

### Prova 1 — laço vivo no boot
Boot 2, sem tocar em nada por 120 s: `LACO-BACKUP=1` no dump de
`/proc/*/cmdline`; boot 3 (não vencido): o laço rodou e registrou
em `backup-loop.log`: `backup: ainda nao vencido
(proxima=2026-12-06 19:59:22)` — presença provada pelo processo
E pelo registro do próprio laço.

### Prova 2 — backup automático de verdade (estado vencido)
Boot 2, zero comandos: o ciclo rodou sozinho às 19:59:22 —
- estado: `ultima=2026-11-29 19:59:22`,
  `destino=PROPRIA_BACKUP (/dev/sdb)`,
  `proxima=2026-12-06 19:59:22`, `resultado=ok`;
- `backup.log`/`backup-loop.log`:
  `backup: ok -> /mnt/backup/backup-2026-11-29-1959 (533074 bytes, 1 pastas no destino)`;
- inspeção posterior do disco: pasta `backup-2026-11-29-1959/`
  com `.config` (incl. atualizar.conf), `midia/marcador97.txt`
  (conteúdo `MARCADOR-BUILD97`) e `backup-info.txt`
  (`origem=/opt/propria/dados`, total 533074 bytes);
- shell `backup` (status) mostra `resultado=ok`.

### Prova 3 — espelho no boot + corrente íntegra
No boot 2, `eventos.log` nasceu com exatamente 2 elos, nesta
ordem (espelho antes do ciclo, como desenhado):
```
1|2026-11-29 19:59:14|atualizacao-aplicada: 2026-11-29 19:59:04 atualizacao aplicada (apps 9.3.1, desktop 9.2.2, motor 9.4, servicos 9.2.2, shell 9.3.0);|000…0|d57e0631…
2|2026-11-29 19:59:26|backup-ok: backup-2026-11-29-1959|d57e0631…|24b72924…
```
`evento.py verificar` = `INTEGRA 2`; shell `eventos` = corrente
integra. (O ota.log foi gravado pelo aplicador às 19:59:04 e o
espelho o consumiu às 19:59:14, no mesmo boot.)

### Prova 4 — sem duplicidade; Etapa 7 de pé
- Boot 3, dump de `/proc`: `LACO-BACKUP=1`, `LACO-PUBLICAR=1`;
  contagem de shells de laço (`while true`): **backup=1,
  publicar=1** (segmento bruto `SEG-WHILE`: `1` e `1` — a nota
  "FALHOU" do resumo é o artefato de regex descrito acima).
- Espelho é one-shot idempotente: no boot 3,
  `grep -c 'atualizacao-aplicada:' eventos.log` continuou **1**
  e a corrente seguiu `INTEGRA 2`; nenhuma pasta nova de backup
  (contagem continuou 1).
- Vigia do publicar funcional: arquivo `prova97.txt` solto em
  `dados/publicar/` foi publicado sozinho (lista.json + cópia em
  midia com sha256 idêntico ao do host,
  `0176d3e3…bd95699`), corrente íntegra ao fim.

### Prova 5 — regressões
`versao`, `ajuda`, `discos` respondem; painel: login pelo guest
(127.0.0.1:8082) devolveu JWT; no boot 2 o `atualizar` sob o
shell novo **ancorou** a corrente local no v5 e
`atualizar historico` mostrou `manifesto 5: … servicos 9.2.2 …`
+ `corrente integra (OK)`.

## Limitações honestas

- O relógio do guest neste ambiente QEMU marca 2026-11-29
  19:59 (defasagem do ambiente de teste); datas de pasta/estado
  seguem o relógio do guest, como em produção seguirão o da
  máquina do usuário.
- A correção vale para ESTA base (imagem 9.1): os lançamentos
  vivem num starter da imagem substituído. Numa imagem futura,
  95/96 voltam a ser o ponto oficial (já documentado neles) e o
  bloco do 40-midia pode ser removido — as guardas por /proc e o
  offset do espelho tornam a coexistência inofensiva.
- O laço mantém a granularidade da Etapa 6 (verificação de 1h):
  um vencimento pode atrasar até ~1h além do prazo configurado.
