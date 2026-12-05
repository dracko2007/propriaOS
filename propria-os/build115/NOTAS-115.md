# NOTAS-115 — Correção do Atualizador (apps 9.3.8, manifesto v14) + aceite combinado v13+v14

Data: 2026-12-03 (JST). Escopo: corrigir o defeito provado no
aceite da v12 (NOTAS-114-ACEITE §3), publicar a v14 no repo
local e rodar o aceite em guest combinado: a perna da v13 que
ficou pendente na finalização da build112 + as provas dos
botões da v14. GitHub/Drive não tocados (o upload da v14 à
Release é da conversa principal); builds anteriores intactas;
o original do dono (`ui-dono/`) intocado.

## Veredito resumido

| Item | Resultado |
|---|---|
| Correção do app (apps 9.3.8) | **FEITA** — worker + status fora de /tmp; diff registrado |
| Manifesto v14 publicado no repo local | **FEITO** — sha256 `5b782e7a…`, assinatura verificada |
| Conjunto GitHub preparado | **FEITO** — `github-ota/v14/` (manifesto, .sig, apps-9.3.8) |
| Smoke funcional no host (Xvfb, motor 9.7) | **PASSOU** — Verificar OK_VER e Preparar OK_PREP com pendentes reais |
| Aceite guest: cadeia v11 → v12 → **v13** | **PASSOU** — registro 9.7/9.5.9/9.4.5/9.3.7/9.4.9, boots-falhos=0, corrente íntegra |
| Aceite guest: linha `sessao\|desktop\|inicio` | **PASSOU** — presente no log do dia (boot da 9.4.5) |
| Aceite guest: **v14** — Verificar Agora | **PASSOU** — CONCLUI ("Manifesto v14 verificado (Ed25519 OK)"), lista mostra as versões do repo |
| Aceite guest: **v14** — Baixar e Preparar | **PASSOU** — conclui; com a sombra do shell removida, preparou pendentes REAIS (pendentes.json + shell-9.5.9.tar.gz), aplicados no boot seguinte |
| Sanidade final (`atualizar verificar`, desktop) | **PASSOU** — RC=0, "sistema atualizado, nada de novo"; menu/Terminal responsivos |

## 1. Auditoria de /tmp no app empacotado (9.3.7) — quem escreve, quem lê

| Uso | Quem escreve | Quem lê/executa | Estado |
|---|---|---|---|
| Worker `/tmp/ota-ui-worker.py` | o app, via `salvar()` do motor | `python3` via `executar_cmd` | **QUEBRADO**: o `salvar()` do motor não escreve em /tmp no sistema real (aceite da build114, prova isolada) — o arquivo nunca existia |
| Status `ST_ARQ=/tmp/ota-ui-status.txt` (constante) | o worker Python (`open(ST,'w')`) e o truncamento inicial pelo app via `/bin/sh` | o app, via `cat` no `tique_progresso` | a escrita do shell funcionava (o arquivo existia com 0 B); a do worker nunca acontecia porque o worker nunca era criado |
| Lançamento `python3 … >/dev/null 2>&1 &` | — | — | **erro engolido**: sem worker, o python morria em silêncio e a UI esperava para sempre |
| `TMP = SIS + '/tmp-ota'` (dentro do worker) e `ler_manifesto_tmp()` | o worker baixa manifesto/tarballs para `dados/.sistema/tmp-ota/` | o app lê o manifesto de lá | já era em `dados/` — correto, mantido |

## 2. A correção (só na cópia empacotada; diff em `logs/atualizador-9.3.7-vs-9.3.8.diff`)

1. **Worker e status moram agora em `dados/.sistema/tmp-ota/`**
   (`ST_ARQ`/`ST_ABS`/`WORKER_ARQ`/`WORKER_ABS`/`WORKER_LOG`);
   o `ST` dentro do código do worker aponta para o mesmo lugar.
   A pasta é criada na abertura do app e de novo antes de cada
   tarefa (`mkdir -p` via `executar_cmd`).
2. **Nada de erro engolido**: depois do `salvar()`, o app confere
   a gravação com `test -s` no caminho absoluto; se falhar, a
   tarefa nem começa e a UI mostra o erro. O stderr do worker
   vai para `dados/.sistema/tmp-ota/ota-ui-worker.log`
   (nada de `>/dev/null`). Guarda extra no mesmo espírito: se o
   status ficar vazio por >25 tiques (~10 s) com tarefa ativa, a
   UI desiste com erro apontando o log — nunca espera para
   sempre (o sintoma original).
3. **O resto do app é idêntico** — as 4 adaptações da build114
   continuam; `diff -rq` da árvore 9.3.8 contra a 9.3.7 mostra
   apenas `atualizador.propria` e `versao.txt` diferentes.

## 3. Pacote e manifesto v14

- `pacotes/apps-9.3.8.tar.gz` — sha256
  `8af29315aef8f58260cd8127a7d4f87fc108e90233db625fc4afae4518eed023`
  (mesmo formato do 9.3.7: `./opt/...`, `./versao.txt`, dono 0/0).
- Manifesto v14 (`manifesto-v14.json`, 920 B, formato idêntico
  ao da v13): `versao: 14`,
  `anterior: 4a1ec61fed7ea4d15fdc30b45e36b76a81468d5789241f229fc8caa7706d0b74`
  (hash da v13); apps **9.3.8** novo; motor 9.7, shell 9.5.9,
  desktop 9.4.5 e servicos 9.4.9 herdados da v13 (hashes
  recalculados dos tarballs do repo). sha256 do manifesto:
  `5b782e7ac61cac377432763eecd5c3301dcc37a3f4b4b16eb278012e7fc63962`.
  Assinado com a chave de `~/workspace/propria-os/assinatura/`
  (`openssl pkeyutl -sign -rawin`; a privada não saiu da pasta)
  e **verificado com a pública** ("Signature Verified
  Successfully") — na geração e de novo sobre a cópia publicada.
- Publicação local: backup do manifesto v13 + `.sig` em
  `repo-v13-backup/` (hash conferido `4a1ec61f…`);
  `build100/repo` agora serve a v14 (manifesto + `.sig` +
  `apps-9.3.8.tar.gz`).
- Conjunto GitHub em `~/workspace/propria-os/github-ota/v14/`:
  `manifesto.json`, `manifesto.json.sig`, `apps-9.3.8.tar.gz`
  (hashes conferidos após a cópia).

## 4. Smoke funcional no host (antes do guest)

Fixture espelhando o sistema real (`/opt/propria` com a chave
pública, `dados/` e `componentes/` do fixture; removido ao
final): o app 9.3.8 no motor 9.7 sob Xvfb, repo = repo local
(v14), fixture no estado da v13 com apps 9.3.7. Screenshots
lidos em `scratch/`:

- `smoke-app-aberto.png` — app abre; **`tmp-ota/` criado na
  abertura**; lista com as versões do fixture.
- Clique em **Verificar Agora** → em ~1 s o status vira
  `OK_VER:Manifesto v14 verificado (Ed25519 OK).`; o worker
  existe em `tmp-ota/ota-ui-worker.py` (2.871 B) e o log existe
  (0 B). `smoke-verificado.png`: a lista mostra o repo
  (apps 9.3.8 **[DISPONIVEL]**, demais [atual]).
- Clique em **Baixar e Preparar** → `OK_PREP:Pronto! 1
  componente(s) preparados…`; `pendentes/` com
  `apps-9.3.8.tar.gz` + `pendentes.json` no formato do
  aplicador; manifesto ancorado (`14.json=5b782e7a…` no
  `indice.txt`). `smoke-preparado.png`: estado "Pendente p/
  proximo boot".

## 5. Aceite em guest — cadeia completa (provas em `aceite/provas/`, 34 telas lidas)

Instalação fresca da imagem 9.1.2 (disco de 16 GiB, senha
`senhaTeste115`, instalador batch): `INSTALOU_RC=0`,
"CONCLUIDO: Propria OS instalado em sdb", senha aplicada
(`inst-andando3.png`). Daí, um boot por degrau, repo local
servido por HTTP com a vista da vez:

- **v11** (shell `atualizar`): assinatura verificada, os 5
  componentes baixados e estagiados (`v11-atu1.png`); boot
  seguinte aplica — registro-sombra motor 9.6 / shell 9.5.8 /
  desktop 9.4.2 / servicos 9.4.8 / apps 9.3.6, boots-falhos=0,
  `11.json` ancorado = `d88666f9…` (`v12-reg2.png`).
- **v12** (pop-up do desktop → Sim): "Atualização baixada";
  pendentes apps-9.3.7 + desktop-9.4.4 (`v12-sim.png`,
  `v12-pend.png`); boot aplica — registro desktop 9.4.4 /
  apps 9.3.7, `12.json` = `31b93e5e…` (`v13-reg2.png`).
- **v13** (pop-up → Sim): pendentes motor-9.7, shell-9.5.9,
  desktop-9.4.5, servicos-9.4.9 (`v13-pend.png`); boot aplica —
  **registro vivo: motor=9.7, shell=9.5.9, desktop=9.4.5,
  servicos=9.4.9, apps=9.3.7 MANTIDO; boots-falhos=0;
  `13.json` ancorado = `4a1ec61f…`** (`v14-reg.png`).
  - Menu Iniciar da 9.4.5 com o item **Atualizador** e o ícone
    do dono (`v14-menu.png`); bandeja completa (VPN off,
    Wi-Fi (cabo), Som, Normal, relógio com data).
  - **Biblioteca de brilho**: `/opt/propria/modulos/brilho.propria`
    presente (servicos 9.4.9) e o `desktop_sessao.propria` da
    9.4.5 resolvido o importa (`v14-log.png`). No QEMU não há
    dispositivo de backlight, então o item de brilho não
    aparece na bandeja — o caminho funcional (clique → sysfs)
    é o do smoke Xvfb da finalização da build112 (468→561).
  - **Log do dia** (`2026-12-03.log`): a linha
    **`2026-12-03 04:08:08 | sessao | desktop | inicio | sessao grafica`**
    está presente — é do boot com a desktop 9.4.5; os boots
    anteriores (9.4.2/9.4.4) têm as demais linhas de desktop
    mas **não** têm a de `sessao|inicio` (`v14-log2.png`). A
    correção do `registrar_sessao` está provada em campo.
- **v14** (pop-up → Sim): pendente só `apps-9.3.8.tar.gz`
  (`v14-pend.png`); boot aplica — **registro apps=9.3.8** com
  os demais da v13, boots-falhos=0, `14.json` ancorado =
  `5b782e7a…` (`app-reg.png`).

### As provas dos botões (o coração desta build)

Com o sistema na v14, o Atualizador aberto pelo menu
(`app-aberto.png`: repo do `atualizar.conf`, "Sistema
estavel", apps ativo 9.3.8):

1. **Verificar Agora** → **CONCLUI**: a linha de progresso
   mostra **"Manifesto v14 verificado (Ed25519 OK)."** e a
   lista passa a mostrar as versões do repo (todas [atual])
   (`app-verificando.png`). O arquivo de status contém
   `OK_VER:Manifesto v14 verificado (Ed25519 OK).` e o
   `tmp-ota/` contém `ota-ui-worker.py` (2.871 B),
   `ota-ui-worker.log` (0 B) e o manifesto baixado
   (`app-status1.png`, `app-status2.png`).
2. **Baixar e Preparar** (tudo atual) → **CONCLUI**:
   `OK_PREP:Todos os componentes ja estao atualizados.`,
   mesma frase na UI (`app-status2.png`).
3. **Pendentes reais**: removida a sombra do shell
   (`dados/.sistema/componentes/shell`), a lista passa a
   mostrar "shell: ativo 9.5.3 (imagem) | repo: 9.5.9
   [DISPONIVEL]"; novo **Baixar e Preparar** → status
   `OK_PREP:Pronto! 1 componente(s) preparados p/ o proximo
   boot.` e `pendentes/` com **`shell-9.5.9.tar.gz` +
   `pendentes.json`** =
   `{"versao": 14, "componentes": {"shell": {"arquivo":
   "shell-9.5.9.tar.gz", "versao": "9.5.9"}}}` — o formato
   exato do aplicador de boot (`app-status3.png`).

### Sanidade final

Boot seguinte aplica o pendente que o próprio app preparou:
registro completo outra vez (shell de volta a 9.5.9),
boots-falhos=0 (`fim-reg.png`); `atualizar verificar` do
shell: **RC=0, "Verificacao: sistema atualizado, nada de
novo."** — sem acusar elo quebrado depois de o app ancorar a
v14 e estagiar pendentes (`fim-ver2.png`); desktop
responsivo: menu abre com todos os itens + Atualizador e o
Terminal abre e trabalha (`fim-menu.png`).

## 6. Método e incidentes (transparência)

- A primeira tentativa de orquestração reutilizou o
  `aceite114.py` (fases por serial esperando "MODO TESTE" após
  `sair`) — nesta linhagem `sair` **reinicia** o shell (achado
  das builds 111/113), a fase falhou no passo do root e foi
  descartada. O aceite final usou o fluxo que de fato produziu
  o aceite da build114: driver por fila
  (`guest115.py`/`drv115.py`, cópias do 114 com a BASE nova) +
  Terminal gráfico (xterm root) + `typefile` dos comandos.
- No meio da rodada o serviço reiniciou uma vez e matou o
  guest da etapa v12 ainda no boot; o disco estava íntegro
  (pendentes da v11 já gravados e o guest anterior desligado
  com `poweroff`), e a etapa foi simplesmente relançada.
- Achado de caminho: `/opt/propria/componentes/` é a loja da
  **imagem** (mostra as versões de fábrica); o registro vivo é
  a **sombra** `dados/.sistema/componentes/` — foi ela a
  conferida em todos os degraus (com fallback para a imagem).
- No menu da desktop 9.4.4/9.4.5 o item Terminal fica em
  y≈398 (na 9.3.0 era y≈421); um clique no ponto antigo abriu
  o Arquivos por engano — registrado aqui para as próximas
  rodadas.
- O wizard de primeira inicialização do live boot apareceu
  numa inicialização e não em outra (intermitente, como na
  build114); a instalação batch não depende dele (a senha vai
  no plano).

## Parciais honestos

- Os dois ramos de segurança novos (erro visível se o
  `test -s` falhar; desistência por timeout de ~10 s) **não
  foram disparados em campo** — nos dois ambientes (host e
  guest) o worker respondeu em ~1 s. Eles estão no código
  publicado, documentados no diff; o caminho feliz está
  provado de ponta a ponta nos dois ambientes.
- O item de brilho da bandeja não é visível no QEMU (sem
  dispositivo de backlight); presença da biblioteca + import
  pelo desktop provados no guest, e o clique funcional no
  smoke Xvfb da finalização da v13.
- Backlight/FN reais continuam sendo prova do dono no
  Fujitsu, como nas rodadas anteriores.

## Arquivos desta build

- `comp-apps/` — árvore do apps 9.3.8 (só `atualizador.propria`
  e `versao.txt` mudam em relação à 9.3.7).
- `logs/atualizador-9.3.7-vs-9.3.8.diff` — o diff registrado
  da correção.
- `pacotes/apps-9.3.8.tar.gz`; `manifesto-v14.json` (+ `.sig`).
- `repo-v13-backup/` — manifesto v13 + `.sig` anteriores à
  publicação local.
- `scratch/` — fixture e screenshots do smoke no host.
- `aceite/` — scripts (`guest115.py`, `drv115.py`, comandos),
  vistas do repo por versão (`repo-v11/12/13`, `repo-atual`),
  logs das sessões e 34 screenshots em `provas/`. Discos de
  teste apagados; nenhuma VM ou servidor ficou rodando.
- `~/workspace/propria-os/build100/repo/` — repo local na v14.
- `~/workspace/propria-os/github-ota/v14/` — conjunto pronto
  para a conversa principal subir à Release.
