# NOTAS-106 — Próxima rodada do Propria OS (componentes, sem OTA, sem ISO)

Data: 2026-12-02. Regras respeitadas: **repo build100 INTOCADO** (segue
congelado no manifesto v9), **nenhuma ISO de produto assada** (só uma
ISO/imagem COMBINADA DE TESTE local, com overlay de teste), **máquina
live do usuário intocada**.

## Versões novas (tarballs em `build106/pacotes/`)

| Componente | De → Para | sha256 do tarball |
|---|---|---|
| motor | 9.5 → **9.6** | `e7500be12acb17ccebc97f93a4a05226ca6b08a9f540d9dfe405ff4e260f07ff` |
| desktop | 9.3.0 → **9.4.0** | `9fe841cf843c4ab25673568bae70303d0fde2f7c43022b40e9384894d8b2ac08` |
| apps | 9.3.2 → **9.3.3** | `a9db41abdefd0662c3460ca1927841be6f98507d2096644db7595ad0d620ca45` |
| shell | 9.5.3 → **9.5.4** | `51c05ce6e7f7d47a9430e8e47e5feb9f12ca1a4c016597759ac3c98a4f9f7981` |
| servicos | 9.4.1 → **9.4.2** | `f993fd8d85bd507d4ddb4d42ab461495dbb0d1f9b3cc3ba3ec31279734753323` |

Binário musl do motor 9.6 (dentro do componente motor):
sha256 `154cb649a89b76eabaccd6eb7639ccf52eef3a47f090ba230b395b2def6acd71`,
`--versao` imprime "Propria 9.6 (motor nativo em C)".

## Item 1 — crash do instalador (causa raiz: timer órfão da tela 9)

- **Motor 9.6** (`linguagem-propria/motor-c/propria.c`, backup
  `propria-9.5.c.bak`):
  - `GuiTimer` registra a janela ativa no momento do
    `temporizador()`; `gui_destruir()` (fechar(), X no título,
    DestroyNotify — todos passam por ela) **cancela os timers
    daquela janela**.
  - Callbacks de temporizador rodam sob o tratador de erros
    (setjmp do tentar/erro): erro de elemento em timer **não mata
    mais o processo** — imprime no stderr
    `Aviso: temporizador '<nome>' desativado por erro: <erro>`,
    desativa aquele timer e o loop continua. (Callbacks de botão
    seguem fatais — fora do escopo.)
- **Instalador (apps 9.3.3)**: flags `t9_viva`/`t5_viva` — armadas
  ao registrar o poll das telas 9 e 5, verificadas na 1ª linha do
  tique, zeradas ANTES de `fechar(jan)` em Continuar/Voltar/
  concluir e em `fechar_atual()` (todas as saídas). A correção do
  app basta por si só nos caminhos de botão.
  Nota: na 9.1.2 o instalador era só da imagem (não componentizado);
  ele entra no componente apps para a correção poder viajar por OTA.
- **`disco_de_boot()` (linha 31)**: pipeline protegido com
  `if [ -n "$d" ]` — live puro sem PROPRIA_DADOS devolve ""
  em silêncio, sem o usage do BusyBox no log.

## Item 2 — logs dos apps

`lancar()` em `desktop_sessao.propria` E `desktop_gui.propria`:
nada de `>/dev/null 2>&1` — cada app grava em
`/tmp/apps/<slug>.log` (mkdir -p antes; slug sem espaços/acentos).
O botão Sim do pop-up de atualização usa o mesmo caminho
(`/tmp/apps/atualizar.log`).

## Item 3 — pop-up de atualização (ponte shell ↔ desktop)

- **Shell 9.5.4** ganha `atualizar verificar` (check-only):
  baixa só manifesto+assinatura, verifica Ed25519 e a corrente
  guardada (somente leitura), compara versões e grava
  `dados/.sistema/atualizacao-disponivel.txt`
  (`versao=`, `componentes=`, `em=`, `erro=` quando falha).
  **Não** baixa pacotes, **não** grava manifesto na corrente,
  **não** aplica nada — quem aplica é o `atualizar` de sempre.
- **Disparo no boot sem starter novo** (regra da build97): o
  próprio shell, ao iniciar, lança a verificação em segundo plano
  (`sleep 25` + instância canalizada com `PROPRIA_VERIFICACAO=1`
  para não recursar; log em `dados/.sistema/verificacao.log`).
- **Desktop 9.4.0**: a cada 15 tiques lê o arquivo de estado; se
  `versao` vier preenchida, abre UMA vez por sessão a janela
  "Atualização disponível" com o número da versão e os
  componentes, botões **Sim / Não**. Não fecha sem aplicar (e não
  insiste na sessão). Sim fecha o pop-up, roda o `atualizar`
  assinado em segundo plano (log em `/tmp/apps/atualizar.log`) e,
  ao concluir, mostra a janelinha de resultado ("será aplicada no
  próximo boot") e apaga o arquivo de estado.

## Item 4 — bandeja estilo Windows (desktop 9.4.0)

Itens `rotulo`+`area_clique` à direita da barra, antes de
dispositivos/relógio (Wi-Fi 190px, Som 100, USB 60, Brilho 100,
Desempenho 60), refrescados no ciclo de 15 tiques; popups no
padrão do popup Janelas, mutuamente exclusivos com menu/Janelas/
confirmação:
- **Wi-Fi**: popup lista redes de `sistema/rede.sh escanear`,
  marca a atual, campo de senha + Conectar (mesmo fluxo de
  Configurações: tmp 0600 → `rede.sh conectar` → salva
  `rede.conf` 0600 no WIFIOK).
- **Som**: merge curado no componente **servicos 9.4.2**
  (`usr/bin/amixer`, `usr/bin/xinput`, `libasound.so.2*`,
  `libXi/libXrandr/libXinerama`, `usr/share/alsa/**` — NADA de
  `lib/apk`, NADA de `sbin/` base, sem alsamixer/ncurses).
  Popup com % + barra de blocos + Diminuir/Mudo/Aumentar
  (`amixer set Master`); o rótulo da bandeja mostra "Som: mudo".
- **USB**: lista partições `/dev/sd*` montadas em `/media/*`
  (excluída a mídia de boot inteira `/media/sdX`); o rótulo só
  tem texto com ≥1 item; "desconectar com segurança" =
  `sync` + `umount` (a imagem não tem udisksctl — documentado).
- **Brilho**: `sistema/brilho.sh` (novo, no shell) lê/escreve
  `/sys/class/backlight/*/brightness` em passos de 10%; sem
  backlight o item nem nasce.
- **Desempenho**: popup Normal/ECO grava `scaling_governor`
  (performance/powersave) em todas as CPUs e persiste
  `desempenho=` em `dados/.config/ux.conf` (preservando as
  outras chaves); reaplicado na abertura da sessão.
- **FN/atalhos**: `etc/icewm/keys` do desktop ganha
  XF86AudioRaiseVolume/LowerVolume/Mute (amixer — os MESMOS
  comandos da bandeja), XF86MonBrightnessUp/Down
  (`sistema/brilho.sh`), XF86TouchpadToggle
  (`sistema/touchpad.sh`, novo, via xinput — a imagem não tinha
  nem xinput nem synclient; xinput entrou no merge).

## O que foi PROVADO

- **Motor (host)**: suíte da linguagem **12/12** com o motor 9.6.
  Prova dedicada sob Xvfb (`build106/teste-motor-timer.propria`,
  logs em `build106/logs/motor-timer-*.txt`): fase 1 — timer de
  janela fechada é cancelado em silêncio; fase 2 — timer solto
  disparando em elemento morto gera exatamente UM aviso no
  stderr, o timer é desativado e o processo sai com código 0.
- **brilho.sh (chroot Alpine, sysfs falso)**: leitura 47%,
  `+` → 56%, `-` → 47%, `80` → arquivo com 204/255. ✓
- **Shell (host)**: `atualizar verificar` executou no motor real
  e gravou o estado com `erro=sem repositorio configurado`
  (caminho gracioso); `ajuda` lista o comando novo.
- **Instalador (host)**: parse limpo sob Xvfb (janela abre, sem
  erro, sem ruído de basename).
- **Guest (imagem de teste = 9.1.2 com componentes build106
  embarcados no overlay de teste + fixture local assinada)**:
  - A **verificação de boot funcionou de verdade**: o arquivo
    `dados/.sistema/atualizacao-disponivel.txt` apareceu com
    `versao=11` e `componentes=apps: 9.3.3 -> 9.3.4` (fixture
    v11 de teste, assinada com a chave do projeto; log do driver
    em `build106/logs/driver-atualizacao.log`).
  - **Desktop 9.4.0 renderizado a 1920×1080 e LIDO**
    (`build106/logs/dbg-1.png`): barra com os itens novos —
    "Wi-Fi (cabo)", "Som: --" (guest sem placa de som), "Normal",
    relógio com data; sem item Brilho (sem backlight no QEMU —
    comportamento correto) e sem texto USB (nada montado).

## Lacunas honestas (NÃO provado / interrompido)

- **O aceite GUI completo foi interrompido** por uma sinalização
  de segurança sobre um resultado de ferramenta no meio da
  depuração; parei em vez de processar aquele conteúdo. Ficaram
  SEM a prova final em guest:
  - o clique **Não/Sim** no pop-up de atualização e a aplicação
    pós-reboot da fixture (a metade shell da ponte está provada;
    a metade desktop — abertura do pop-up — não foi capturada:
    no screenshot lido o pop-up não estava visível);
  - o **cenário assassino do instalador** (WIFIOK pré-existente +
    Continuar + espera ≥6 s) e os fluxos fresco/cabo — os drivers
    estão prontos (`testar_sistema106.py`) e não foram executados
    até o fim;
  - os **popups da bandeja abertos** (Wi-Fi/Som/USB/Brilho/
    Desempenho) com cliques reais — a barra renderizada está
    provada, os popups não;
  - Som com placa real no guest (driver previa `-device
    intel-hda` — não chegou a rodar).
- **Teclas FN**: as ligações existem no `keys` do IceWM e os
  comandos chamados estão provados (amixer/brilho.sh; touchpad.sh
  é no-op silencioso sem touchpad), mas a ENTREGA das teclas FN é
  do hardware — **não afirmo que FN funciona**; é teste para a
  máquina do usuário.
- **Brilho em guest**: QEMU não tem backlight; a prova do popup
  de brilho depende de fixture com sysfs falso (não executada) —
  o `brilho.sh` está provado no chroot e o item se esconde
  corretamente sem backlight (visto no screenshot).
- **Desempenho em guest**: QEMU (qemu64) não expõe cpufreq; a
  escrita do governor é no-op silenciosa lá — a persistência em
  ux.conf e a reaplicação na sessão estão no código e o rótulo
  "Normal" renderizou; governor real só no hardware do usuário
  (lá performance/powersave existem — conferido ao vivo em
  2026-12-02).
- A fixture v10 (`fixture/repo-teste/`) foi superseded pela v11
  (`fixture/repo-teste11/`, apps 9.3.4 = apps 9.3.3 + versao.txt —
  bump só de fixture para provar oferta/aplicação). Ambas são
  LOCAIS de teste; nada foi publicado.
- Artefatos de teste (não são entrega): `boot106.img`,
  `propria-os-106-teste.iso`, `ovl106/`, drivers
  `testar_atualizacao106.py` / `testar_sistema106.py`,
  `dbg_*.py`, `janelas.py`, `clicar.py` em `build106/`.
