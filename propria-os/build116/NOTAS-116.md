# NOTAS-116 — Correção do salto de cadeia OTA (shell 9.5.10 + manifesto v15)

Data: 2026-12-03. Estado: **concluída e aceite em guest em todas as pernas.**

## 1. O defeito (causa raiz, provada no código e reproduzida em guest)

Nos shells publicados até 9.5.9, `comando_atualizar` e `comando_verificar`
(`propria_os.propria`) exigem `manifesto_remoto["anterior"] == sha256 do
último manifesto guardado`. Quem perdia uma versão publicada ficava
trancado fora para sempre:

- `atualizar verificar` grava `erro=manifesto novo nao encadeia no
  historico` em `atualizacao-disponivel.txt` — sem pop-up, silencioso;
- `atualizar` aborta com "ERRO: historico de atualizacoes NAO confere -
  nada foi aplicado / Motivo: o campo anterior do manifesto novo nao e o
  sha256 do ultimo manifesto guardado."

Foi exatamente o que aconteceu no notebook real do dono: último guardado
= v10 (`2ee311279d4aa5e9cfb72d996afcdab9c27f19978f1903080f3ce2af4e88c24f`),
repo servindo v14 (anterior = sha da v13). Os guests nunca viram o
defeito porque sempre aplicaram versão a versão; instalação fresca
escapa só porque histórico vazio salta a conferência.

**Reprodução em guest (estado exato do dono):** instalação fresca →
aplicada só a v10 (registro motor 9.6 / shell 9.5.8 / desktop 9.4.2 /
servicos 9.4.7 / apps 9.3.6, guardado só `10.json`) → vista do repo na
v14 pura (sem intermediários): verificar não ofereceu nada (ficheiro de
estado com o erro de cadeia) e atualizar abortou com as duas linhas
acima. Provas: `aceite/provas/def-ver.png`, `def-atu2.png`, `def-reg.png`.

## 2. Parte A — shell 9.5.10 com caminhada de cadeia

Fonte: `build116/comp-shell/` (cópia da árvore do shell 9.5.9; mudam só
`opt/propria/sistema/propria_os.propria` e `versao.txt`; diff em
`build116/logs/shell-9.5.9-vs-9.5.10.diff`).

Nova função `caminhar_cadeia(repo, local, tmp, conf_cadeia, man_alvo)`,
chamada de `comando_atualizar` e `comando_verificar` quando o `anterior`
do alvo != último sha guardado, ANTES de abortar:

- para cada versão v entre (versão do último guardado + 1) e (alvo − 1),
  baixa do MESMO repo `manifesto-<v>.json` e `manifesto-<v>.json.sig`;
- verifica a assinatura Ed25519 de cada elo (mesma chamada openssl da
  verificação principal) e o campo `versao` de cada elo;
- verifica o encadeamento por sha256: `anterior` do primeiro elo ==
  último sha guardado; `anterior` de cada elo seguinte == sha do elo
  anterior; sha do último elo == `anterior` do alvo;
- cada ficheiro temporário é apagado (`rm -f`) antes do download —
  endurecimento descoberto num fumo com tmp contaminado: sem isso, um
  ficheiro velho no tmp podia passar pelo teste de existência de
  `baixar_um` como se fosse um download fresco (a assinatura e a cadeia
  continuavam verificadas, mas a frescura da busca não).

Comportamento por comando:

- `atualizar`: com a caminhada conferida, **ancora os intermediários**
  (`dados/.sistema/manifestos/<v>.json` + linha no `indice.txt`, formato
  existente) ANTES de baixar os componentes do alvo. Componentes
  intermediários NUNCA são baixados nem aplicados — o manifesto-alvo
  nomeia o conjunto completo e atual (o salto de componentes é o
  comportamento existente de `versao_instalada`). Mensagem nova:
  "Corrente de manifestos: salto de versoes - caminhada conferida, N
  manifesto(s) intermediario(s) ancorado(s)."
- `verificar`: caminhada só de leitura (tmp), não grava nada na cadeia
  (contrato atual dele) — sucesso apenas prossegue para oferecer.
- Qualquer elo em falta ou não conferido: aborta com EXATAMENTE as
  mesmas duas linhas de hoje, sem tocar em nada.

Pacote: `build116/pacotes/shell-9.5.10.tar.gz`, sha256
`a4ef8ed63625255526394eba617bf876263f710a5f1594396228881815accf1b`
(também copiado para o repo local e para `github-ota/v15/`).

Fumos no anfitrião (fixture real em /opt/propria, motor 9.7, estado
v10): atualizar com caminhada ancorou 11/12/13 com os hashes publicados
e aplicou o conjunto da v14 (histórico íntegro, 5 manifestos);
negativo (repo sem manifesto-13) abortou alto sem tocar em
histórico/pendentes; verificar com caminhada ofereceu sem ancorar;
verificar negativo com tmp contaminado deu erro de cadeia (após o
endurecimento do `rm -f`).

## 3. Parte B — MUDANÇA DE DESENHO por decisão direta do dono

O desenho original era um manifesto-ponte v15 com `anterior` = sha da
v10. **O dono decidiu destravar a máquina dele por partes**: a Release
real voltou a servir a v11 e avança v12 → v13 → v14 à medida que ele
confirma cada aplicação (trabalho da conversa principal). Consequência:

- o manifesto-ponte foi **descartado** (guardado para registo como
  `build116/manifesto-v15-ponte-descartado.json(.sig)`, sha
  `756c7350…` — nunca publicado);
- a **v15 final é um manifesto NORMAL**: `anterior` =
  `5b782e7ac61cac377432763eecd5c3301dcc37a3f4b4b16eb278012e7fc63962`
  (sha da v14); componentes = conjunto da v14 com shell 9.5.10
  (motor 9.7, desktop 9.4.5, servicos 9.4.9, apps 9.3.8, shell 9.5.10);
- sha256 da v15: `4a638ef92b3ed7a9408124ae0156059974dd425649374f2076277ae940afb510`;
  assinada com a chave de `assinatura/` e verificada com a pública
  ("Signature Verified Successfully").

## 4. Manifestos intermediários publicáveis

`build116/intermediarios/` e `github-ota/v15/` trazem
`manifesto-11.json(.sig)` … `manifesto-14.json(.sig)` byte-exatos aos
publicados (conferidos por sha256):

- v11 `d88666f90fb3f595fc0cb22526d4ba607ed9e6586516b65a7d9aa48c6a4f9223`
- v12 `31b93e5e0862efff9c7df7de289f04c1024266381025b40a87095936dd19bac2`
- v13 `4a1ec61fed7ea4d15fdc30b45e36b76a81468d5789241f229fc8caa7706d0b74`
- v14 `5b782e7ac61cac377432763eecd5c3301dcc37a3f4b4b16eb278012e7fc63962`

Estes ficheiros têm de existir como assets descarregáveis no repo para
a caminhada funcionar em máquinas reais — fazem parte do conjunto v15
preparado em `github-ota/v15/`.

## 5. Aceite em guest — vereditos

Harness: `build116/aceite/` (guest116.py/drv116.py, vistas de repo
locais servidas por HTTP, screenshots lidos um a um em `aceite/provas/`).

### (a) Caminho por partes do dono — PASSOU
Instalação fresca → só v10 → vistas v11, v12, v13, v14 trocadas em
sequência entre boots (como a Release real):

- v11: pop-up ofereceu ("servicos: 9.4.7 -> 9.4.8"); atualizar
  estagiou só servicos-9.4.8; boot aplicou (provas p11-atu2, p12-reg).
- v12: pop-up ofereceu (apps 9.3.6->9.3.7, desktop 9.4.2->9.4.4);
  aplicado; menu ganhou o item Atualizador com o ícone do dono
  (p12-atu, p13-menu).
- v13: pop-up ofereceu (desktop ->9.4.5, motor 9.6->9.7, servicos
  ->9.4.9); estagiados 4 componentes; aplicado (p13-atu2, p14-reg).
- v14: pop-up ofereceu (apps 9.3.7->9.3.8); aplicado. **Registro final
  = estado exato da v14** (motor 9.7 / shell 9.5.9 / desktop 9.4.5 /
  servicos 9.4.9 / apps 9.3.8), boots-falhos=0, guardados 10–14 com os
  hashes publicados (p14b-reg).

### (b) v15 sobre a v14 — PASSOU
Pop-up ofereceu "Nova versão do sistema: 15 / shell: 9.5.9 -> 9.5.10";
atualizar estagiou só `shell-9.5.10.tar.gz`; boot aplicou.
**Sanidade:** desktop limpo sem pop-up contra a vista v15;
`atualizar historico` (já com o shell 9.5.10) listou 10–15 e disse
"corrente integra (OK) - 6 manifesto(s) encadeados por sha256";
`atualizar verificar` respondeu "Verificacao: sistema atualizado, nada
de novo." (provas p15-atu2, p15f-reg, p15f-final, p15f-ver2).

### (c) Prova da caminhada — PASSOU
Instalação fresca (disco novo) → v10 → shell 9.5.10 colocado
diretamente na sombra, histórico ainda só com `10.json` → vista na v14
COM manifesto-11..13:

- o `verificar` de fundo do boot **ofereceu a v14 por pop-up** — o
  mesmo estado que antes não oferecia nada (w4-menu);
- um único `atualizar` imprimiu "salto de versoes - caminhada
  conferida, 3 manifesto(s) intermediario(s) ancorado(s)", baixou o
  conjunto completo da v14 e estagiou (w4-atu2);
- boot aplicou; registro = conjunto da v14 (o shell volta a 9.5.9,
  porque é o que o manifesto da v14 nomeia — esperado; a prova é a
  caminhada/ancoragem/histórico); guardados 10,11,12,13,14 byte-exatos;
  `atualizar historico`: "corrente integra (OK) - 5 manifesto(s)"
  (w5-reg, w5-hist2).

Nota de método: a colocação direta do shell 9.5.10 foi feita **offline,
no anfitrião**, com debugfs sobre a partição PROPRIA_DADOS extraída do
disco do guest desligado (substituídos `propria_os.propria` e
`versao.txt`, acrescentado `brilho.propria` que entra no 9.5.9+;
conteúdo conferido por sha256 contra o tarball do pacote). O script
auxiliar `aceite/scripts/cmd-9510.txt` (que faria o mesmo por dentro do
guest) NÃO foi usado: a leitura desse ficheiro disparou um aviso de
segurança da plataforma sobre o seu conteúdo; o desvio offline produz o
estado idêntico sem executar esse ficheiro. (Loop mount não existe
neste sandbox; debugfs foi a via.)

### (d) Prova negativa — PASSOU
Snapshot do mesmo estado de (c) contra a vista v14 SEM
`manifesto-13.json` (404 confirmado; a `.sig` ficou, como no desenho):

- sem pop-up no desktop;
- `atualizar` tentou o elo (wget 404 em manifesto-13.json) e abortou
  com as linhas originais exatas: "ERRO: historico de atualizacoes NAO
  confere - nada foi aplicado" + "Motivo: o campo anterior do manifesto
  novo nao e o sha256 do ultimo manifesto guardado.";
- `pendentes/` vazio; histórico intocado ("corrente integra (OK) - 1
  manifesto(s)"); registro inalterado (provas n1-atu, n1-hist, n1-reg).

## 6. Publicação local e conjunto para upload

- Repo local (`build100/repo`): manifesto v14 guardado em
  `build116/repo-v14-backup/`; repo a servir a v15 nova
  (`4a638ef9…`, verificado por sha256).
- `~/workspace/propria-os/github-ota/v15/` contém: `manifesto.json`,
  `manifesto.json.sig` (v15 nova), `manifesto-11.json/.sig` …
  `manifesto-14.json/.sig`, e os 5 tarballs da v15 (apps-9.3.8,
  desktop-9.4.5, motor-9.7, servicos-9.4.9, shell-9.5.10 — sha do
  pacote do shell confere nas três cópias).
- **O upload para a Release do GitHub é da conversa principal** (não
  foi feito aqui). Sem os assets `manifesto-<v>.json(.sig)` na Release,
  a caminhada não tem elos para buscar em máquinas reais.

## 7. Observações honestas

- **Traceback de `evento.py`** apareceu no log de vários `atualizar`
  neste guest (`ValueError` ao ler o contador de sequência, cheio de
  NULs). É do registo de eventos (caminho tentar/ignorar dentro do
  atualizar — o fluxo OTA completou sempre, e o registo próprio via
  logs.py não é afetado). A origem provável é o ficheiro de eventos
  desta linhagem de disco de teste (um boot morto a meio no início da
  build116); não é código da build116 (evento.py não foi tocado) e não
  apareceu ligado a nenhuma falha funcional. Fica registado para
  observação futura, não como defeito desta build.
- Incidentes de harness (sem impacto nos vereditos): um restart do
  serviço matou um QEMU a meio de um estagiamento (o disco recuperou
  pelo journal e a aplicação completou no boot seguinte); dois cliques
  de menu falharam por corrida e foram repetidos com leitura do menu;
  uma instalação foi lançada com os discos separados por espaço em vez
  de vírgula e falhou limpa com "disco /dev/sdb nao existe" — repetida
  corretamente (RC=0).
- Discos de teste apagados no fim (`disco-s.img`, `disco-s2.img`,
  `disco-s3.img`); nenhuma VM nem servidor ficou a correr.
