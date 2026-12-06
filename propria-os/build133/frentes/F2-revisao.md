# F2 — REVISÃO independente (build133, Luna visual fiel)

Revisor da dupla F2. Nenhuma árvore do executor foi editada; tudo
abaixo foi refeito do zero nesta sessão (hashes, harness próprio,
medição própria do bliss). Achados viram itens de correção no fim.

## 1. Hashes dos 24 ícones Luna × pacote do dono — ✅ CONFERE

Refeito: SHA-256 de cada arquivo de
`build133/comp-desktop/opt/propria/icones/luna/` contra o arquivo de
mesmo nome em
`tema-luna-dono/propriaOS-xp-luna/propria-os/build106/comp-desktop/opt/propria/icones/`.

Resultado: **24/24 byte-idênticos** (arquivos, calc, central,
compartilhar, config, firefox, fotos, gestor, iniciar_xp,
instalador, monitor, notepad, painel, saude, terminal, torrent,
tray_brilho, tray_modo, tray_som, tray_usb, tray_vpn, tray_wifi,
usuario_xp, vpn) — hashes e tamanhos iguais em todos (ex.:
iniciar_xp `69acd01a…` 1752 B; saude `346dd2ea…` 234 B).

Extras na pasta luna da build133, conferidos à parte:
`desligar.png` (`f7605f8d…`, pré-existente da build131, fora das
fotos) e `lixeira.png` (`1f6cb7f2…` — bate com o hash declarado
pelo executor). Hashes declarados dele também batem:
bliss novo `9ecee1f0…`, interface-aplicar.sh `d886f4d7…`.

Conferência cruzada dos 3 desvios de uso em território F1:
o relato da F1 registra os 3 corrigidos (Explorador=gestor,
Executar... sem ícone, slot da bandeja com `tray_modo.png`) e o
código da build133 confirma — `desktop_sessao.propria:3119` usa
`icones/luna/tray_modo.png` com comentário da correção.

## 2. Harness do interface-aplicar.sh — ✅ CONFERE (2 ressalvas)

Harness próprio (cópia do script real com só UXCONF/PREFS
redirecionados p/ sandbox; `sh -n` limpo; sem pcmanfm rodando,
ramo VIVO=0). Diagnóstico da guarda antiga também conferido na
fonte: build131 linha 47 só agia `if ! grep "^wallpaper=$BLISS"`
— com o caminho certo, pulava tudo, como o executor descreveu.

| Estado | Resultado |
|---|---|
| A — máquina do dono (caminho certo, `wallpaper_mode=crop`, `desktop_bg=#000000`) | ✅ corrigido p/ `wallpaper_mode=fit` + `desktop_bg=#266cda`, caminho preservado |
| B — chaves ausentes (só `[*]` + `show_trash=1`) | ✅ as 3 chaves inseridas após o `[*]`; chave alheia intacta (ordem de inserção invertida entre elas — irrelevante p/ o PCManFM) |
| C — já corrigido | ✅ arquivo byte-idêntico após a execução (nada a fazer) |
| Idempotência (2ª execução em A e B) | ✅ conteúdo inalterado nas duas |
| Ramo Propria UX | ✅ limpa `wallpaper=`, remove os 3 `.desktop` Luna, restaura a guarda (`Antigo.desktop` voltou) e o tema IceWM volta a PropriaUX. Os `.desktop` Luna gerados apontam certo: Meu Computador→gestor.png, Meus Documentos→arquivos.png, Lixeira→`luna/lixeira.png` |

Ressalvas (itens de correção/verificação, não reprovação):
- **R1 — arquivo ITEMS inexistente:** se
  `desktop-items-0.conf` não existe, a guarda `[ -f "$ITEMS" ]`
  faz o script não fazer nada (provado no harness, caso F).
  O executor não alegou esse caso (alegou "sem as chaves", que
  passa), e o PCManFM normalmente cria o arquivo — mas o aceite
  no guest limpo do supervisor deve confirmar que o arquivo
  existe antes da 1ª aplicação; se não existir, a correção é
  criar a pasta + `[*]` antes de acertar as chaves.
- **R2 — ramo VIVO=1 não exercitado:** nem o harness dele nem o
  meu rodaram com `pcmanfm --desktop` vivo (mata -9, edita,
  relança). É o caminho já provado na build129/131 segundo o
  código/comentários, mas a prova desta rodada é só do ramo
  VIVO=0; o guest limpo cobre o ramo vivo.
- Observação sem correção: na volta ao UX sobram
  `wallpaper_mode=fit`/`desktop_bg=#266cda` no arquivo — inócuo
  com `wallpaper=` vazio e é o padrão que a remoção da build131
  já tinha. Não é regressão da F2.

## 3. Geometria do bliss 1366×768 — ✅ CONFERE

Comparação própria (numérica + visual das duas previews, do
bliss novo e do lado a lado dele):

- Dimensões: novo **1366×768** (proporção 1,7786 = painel
  1366×768 exato); original do dono 1280×800 (1,60).
- Cobertura: em 1:1 com `wallpaper_mode=fit` a escala é 1,0 —
  **sem corte e sem tarja**. A matemática do executor confere:
  o original em fit no painel daria 1229×768 com **tarjas
  laterais de 69 px**; em crop, 1366×854 com 86 px verticais
  cortados. O redesenho era mesmo necessário, não só o modo.
- Fidelidade ao original: diferença média absoluta entre o bliss
  novo e o original redimensionado p/ 1366×768 = **0,92/255**
  (reproduz o 0,9 alegado; p95 = 1,0). Céu no canto (40,110,219)
  ≈ `desktop_bg #266cda` (38,108,218); faixa inferior
  (58,110,165) idêntica à do original.
- Proporções × preview: horizonte da colina em x=1100 começa em
  y=0,539 da altura no novo × 0,549 no preview; massa de nuvem
  à esquerda ~19,5 mil px brilhantes no novo × ~19,2 mil no
  preview. Visualmente: mesmo gradiente, 2 nuvens, colina clara
  à esquerda, escura à direita, faixa azul embaixo.
- Nota menor sobre a prova dele: a montagem
  `f2-bliss-lado-a-lado.png` (1366×427) comprime os painéis na
  vertical — como figura não é fiel em proporção. O **arquivo**
  bliss está certo (medido acima); a foto de guest do aceite
  consolidado substitui a montagem.

## 4. Ressalva da Lixeira — ✅ CONFERE a decisão do executor

Veredito: **a decisão (ícone XP novo em vez da cruz) é a melhor
leitura das evidências.** Fundamentos, todos conferidos:

1. No `preview_desktop_xp.png`, o ícone rotulado "Lixeira" é a
   cruz vermelha — **o mesmo desenho** do item "Saúde" do menu
   na mesma foto e do `saude.png` da folha de ícones.
2. No `preview_icones_xp.png` há 24 ícones e **nenhum de
   lixeira**; a cruz está rotulada `saude.png` (Saúde).
3. O pacote do dono traz exatamente esses 24 arquivos — nenhum
   arquivo de lixeira existe p/ copiar.
4. Semântica: cruz vermelha = saúde/primeiros socorros; usá-la
   na Lixeira criaria dois ícones idênticos com significados
   opostos na mesma área de trabalho/menu.

A alternativa anterior (user-trash escuro do tema do sistema)
destoava do conjunto; a cruz literal contradiz a própria folha
de ícones do dono. O `lixeira.png` novo (48×48 RGBA, balde claro
com papel amassado) é legível, está no estilo plano/colorido do
conjunto e o script o referencia corretamente (provado no
harness, item 2). **Recomendação:** manter, e o dono confirma
no aceite — se ele quiser a cruz literal, é 1 linha no script,
como o executor registrou. Não é item de correção.

## Itens que NÃO são da F2 (registro)

Ordem dos ícones no desktop (PCManFM alfabético) e o rótulo
"Meus Document…" truncado: o executor declarou sem correção
nesta frente, como limitação do PCManFM já registrada na
build131. Conferido no relato dele — declaração honesta, fica
p/ decisão do dono/F1, não reprova a F2.

## Resumo

| Item | Veredito |
|---|---|
| 1. 24 ícones byte-idênticos | ✅ CONFERE |
| 2. Script: corrige os 3 estados, idempotente, UX intacto | ✅ CONFERE (ressalvas R1/R2 p/ o guest limpo) |
| 3. Bliss 1366×768 sem corte/tarja, fiel ao preview | ✅ CONFERE |
| 4. Lixeira: ícone novo × cruz-placeholder | ✅ CONFERE a decisão; confirmação do dono no aceite |

Correções exigidas à F2: **nenhuma**. Verificações pendentes
p/ o aceite consolidado no guest limpo: R1 (arquivo ITEMS
existe antes da aplicação) e R2 (ramo com PCManFM vivo).
