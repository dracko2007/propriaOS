# NOTAS-140 - Rodada da auditoria v32 (build140-auditoria)

Rodada aberta pelo dono em 2026-12-13: "ok use o resultado do
relatorio para arrumar tudo", sobre a auditoria tecnica da v32
(Auditoria-PropriaOS-GitHub-v32-2026-12-13.md, 57 achados:
6 criticos + 21 moderados + 12 seguranca + 8 UX/UI + 10
arquitetura). Publica como v32.5 (regra do dono: correcoes
sobem como vN.5).

## Versoes

- motor 9.17 -> 9.18
- shell 9.5.12 -> 9.5.13
- apps 9.3.34 -> 9.3.35
- desktop 9.4.29 -> 9.4.30
- servicos 9.4.33 -> 9.4.34
- Correcao extra: o versao.txt dentro dos tarballs desktop e
  servicos da v32 estava defasado (9.4.27 e 9.4.31); nesta
  rodada todos os componentes levam o versao.txt correto.

## Frentes

- A instalador: instalar.py, identificar.sh (novo no OTA),
  instalador.propria. Itens 1.1, 1.2, 2.1 a 2.6, 3.11, 3.12,
  4.5 (parte), 4.8.
- B OTA: atualizador.propria, aplicar.py. Itens 1.5, 1.6,
  2.19, 2.20, 3.3, 3.5, 3.10.
- C servicos/boot/rede: starters, propria.nft, ia.py, rede.sh,
  udhcpc. Itens 1.3, 1.4, 2.7 a 2.13, 3.2, 3.4, 3.6 a 3.9,
  5.2, 5.3.
- D motor C e docs: propria.c 9.18, sincronizacao com
  linguagem-propria, Manual 9.18. Itens 2.14 a 2.18, 4.6,
  5.1, 5.5, 5.6.
- E desktop/apps UX: marca de sessao por uid, Executar,
  slots +N, slider de som, tentar/erro nos 8 apps, VPN 0600,
  SPECs. Itens 2.21, 3.1, 4.1 a 4.5, 4.7 e 5.4 (rebaixamento
  formal documentado).
- F empacotamento: gid 0, mtime fixo, staging seguro,
  build_iso.sh parametrizado. Itens 5.7 a 5.10.

## Tabela dos 57 achados

(A preencher pelo coordenador ao fechar cada frente, com a
prova em provas/<frente>/resultado.txt.)

| Item | Estado | Prova |
|---|---|---|
| 1.1 | CORRIGIDO | provas/A/resultado.txt |
| 1.2 | CORRIGIDO | provas/A/resultado.txt |
| 1.3 | CORRIGIDO | provas/C/resultado.txt |
| 1.4 | CORRIGIDO | provas/C/resultado.txt |
| 1.5 | CORRIGIDO | provas/B/resultado.txt |
| 1.6 | CORRIGIDO | provas/B/resultado.txt |
| 2.1 | CORRIGIDO | provas/A/resultado.txt |
| 2.2 | CORRIGIDO | provas/A/resultado.txt |
| 2.3 | CORRIGIDO | provas/A/resultado.txt |
| 2.4 | CORRIGIDO | provas/A/resultado.txt |
| 2.5 | CORRIGIDO | provas/A/resultado.txt |
| 2.6 | CORRIGIDO | provas/A/resultado.txt |
| 2.7 | CORRIGIDO | provas/C/resultado.txt |
| 2.8 | CORRIGIDO | provas/C/resultado.txt |
| 2.9 | CORRIGIDO | provas/C/resultado.txt |
| 2.10 | CORRIGIDO | provas/C/resultado.txt |
| 2.11 | CORRIGIDO; post-bound e post-renew (o default.script chama post-$1) | provas/C/resultado.txt |
| 2.12 | CORRIGIDO | provas/C/resultado.txt |
| 2.13 | CORRIGIDO | provas/C/resultado.txt |
| 2.14 | CORRIGIDO | provas/D/resultado.txt |
| 2.15 | CORRIGIDO | provas/D/resultado.txt |
| 2.16 | CORRIGIDO | provas/D/resultado.txt |
| 2.17 | CORRIGIDO | provas/D/resultado.txt |
| 2.18 | CORRIGIDO | provas/D/resultado.txt |
| 2.19 | CORRIGIDO | provas/B/resultado.txt |
| 2.20 | CORRIGIDO | provas/B/resultado.txt |
| 2.21 | CORRIGIDO | provas/E/resultado.txt |
| 3.1 | CORRIGIDO | provas/E/resultado.txt |
| 3.2 | CORRIGIDO | provas/C/resultado.txt |
| 3.3 | CORRIGIDO | provas/B/resultado.txt |
| 3.4 | CORRIGIDO | provas/C/resultado.txt |
| 3.5 | CORRIGIDO | provas/B/resultado.txt |
| 3.6 | CORRIGIDO | provas/C/resultado.txt |
| 3.7 | CORRIGIDO | provas/C/resultado.txt |
| 3.8 | CORRIGIDO; C nos servicos (tarefas/app-vigia) + alinhamento do desktop pelo coordenador (marca_crash por uid) | provas/C/resultado.txt |
| 3.9 | CORRIGIDO | provas/C/resultado.txt |
| 3.10 | CORRIGIDO | provas/B/resultado.txt |
| 3.11 | CORRIGIDO | provas/A/resultado.txt |
| 3.12 | CORRIGIDO | provas/A/resultado.txt |
| 4.1 | CORRIGIDO | provas/E/resultado.txt |
| 4.2 | CORRIGIDO | provas/E/resultado.txt |
| 4.3 | CORRIGIDO | provas/E/resultado.txt |
| 4.4 | CORRIGIDO | provas/E/resultado.txt |
| 4.5 | CORRIGIDO | provas/A/resultado.txt |
| 4.6 | CORRIGIDO | provas/D/resultado.txt |
| 4.7 | CORRIGIDO; RESOLVIDO por rebaixamento formal da SPEC-progresso (decisao datada, sem apagar o historico) | provas/E/resultado.txt |
| 4.8 | CORRIGIDO | provas/A/resultado.txt |
| 5.1 | CORRIGIDO; fonte sincronizado e binario oficial musl 9.18 recompilado no chroot Alpine do notebook (sha256 64b3f667...) | provas/D/resultado.txt |
| 5.2 | CORRIGIDO | provas/C/resultado.txt |
| 5.3 | CORRIGIDO; 04-rede.start viaja no pacote; na fila do servico local so entra na proxima ISO, fallback da shell mantido e documentado | provas/C/resultado.txt |
| 5.4 | CORRIGIDO; RESOLVIDO por rebaixamento formal da SPEC-janelas (decisao datada, sem apagar o historico) | provas/E/resultado.txt |
| 5.5 | CORRIGIDO | provas/D/resultado.txt |
| 5.6 | CORRIGIDO | provas/D/resultado.txt |
| 5.7 | CORRIGIDO | provas/F/resultado.txt |
| 5.8 | CORRIGIDO | provas/F/resultado.txt |
| 5.9 | CORRIGIDO | provas/F/resultado.txt |
| 5.10 | CORRIGIDO | provas/F/resultado.txt |

## Pacote v32.5 (staging github-ota/v32.5/)

- manifesto.json sha256 e580d0c2baf6a75e38f578d39ebcade66ce56fd27cbf826722989984a42cce23 (assinatura Ed25519 verificada com a chave publica)
- anterior = e2ad06fa... (manifesto da v32); walk-link manifesto-32.json/.sig byte-exatos
- motor-9.18.tar.gz fef05ab8... (binario musl 9.18 compilado no chroot Alpine 3.21.3 do notebook do dono, 0 warnings, smoke no chroot PASS; fonte sincronizado em linguagem-propria/motor-c/propria.c, md5 741c50a8...)
- shell-9.5.13.tar.gz 57b3294f...; apps-9.3.35.tar.gz 08ff5063...; desktop-9.4.30.tar.gz 0d6635db...; servicos-9.4.34.tar.gz 1675b370...
- Verificacao independente pos-empacotamento: todos os membros de todos os tarballs com uid=gid=0 e uname=gname=root; versao.txt correto nos 5 componentes; os 9 membros novos do servicos presentes.

## Limites honestos desta rodada

- Aceite em guest (rig) NAO executado: as provas sao de bancada (mocks, fixtures, harness executando o codigo real) mais a compilacao musl real no notebook. Pelo fluxo do dono, a v32.5 publica, ele atualiza no hardware real e os crashes viram log para o aceite em andamento.
- 5.3: o 04-rede.start so entra na fila do servico local na proxima ISO (a imagem 9.1 expande a lista uma vez); em sistemas atualizados por OTA a shell mantem o fallback documentado.
- 3.4/3.9: usuarios de servico criados pelos starters; o File Browser le a arvore pelos modos usuais dos arquivos (dono ajustado so no no da pasta e no DB).
- O desktop e os apps graficos nao foram executados (exigem X); a prova deles e estrutural + leitura automatizada, e 3 apps de console rodaram de verdade com o motor de console (frente E).

## Estado da publicacao

- OTA PUBLICADA em 2026-12-13 na Release fixa `ota` (id
  466430482), na ordem provada: sonda, walk-link
  manifesto-32.json/.sig, motor/shell/apps/desktop, servicos
  por ultimo entre os tarballs, manifesto.json/.sig por
  ultimo. Verificacao publica sem credencial: o manifesto.json
  servido tem sha256 e580d0c2..., byte a byte igual ao local.
- Fontes no GitHub: 14 commits da rodada sobre a main
  (ddf8f963 docs + lotes 1 a 10 + instalar.py, propria_os.propria
  e ia.py individuais), 99 dos 102 arquivos. Ficam FORA por
  limite de tamanho do conector (argumento unico de 128 KB),
  staged em github-push/staging/ prontos para o mecanismo de
  snapshot do agente principal: comp-desktop/.../desktop_sessao.propria
  (128.835 B), comp-motor/propria.c (244.622 B) e
  linguagem-propria/motor-c/propria.c (o mesmo arquivo).
- Aceite em guest (rig): o notebook esta no Debian e o rig
  responde, mas o aceite completo da cadeia no guest e a
  rodada separada do RUNBOOK-140; pelo fluxo do dono, a
  v32.5 publicada e atualizada por ele no hardware real e os
  crashes viram log.
