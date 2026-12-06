# NOTAS-133 — build133 / v29.5 — relatório único do aceite consolidado

**Pacote aceitado (o original da rodada):** motor **9.15**, shell **9.5.12**,
desktop **9.4.26**, apps **9.3.30**, servicos **9.4.30** (byte-exato da v29).
Manifesto sha256 `667118f9102475f6c3e456ec07503dbca77e5dc0c35b107b2e4b11f74e200725`,
anterior = v29 (`73343724…`).

**Guest:** `a132.qcow2` do zero no rig KVM do notebook do dono — instalação
limpa do ISO 9.1.3 (com o desvio conhecido do P1: `modprobe ext4`), corrente
OTA aplicada **em ordem** até a v29 e então a v29.5 pelo caminho do app do
dono sobre o índice envenenado replicado; fim da aplicação: "sistema
atualizado". Resolução 1366×768 em tudo.

**Organização (ordem do dono, 2026-12-06 13:31):** 8 agentes em duplas
(1 constrói + 1 revisa por frente) + 1 supervisor; o aceite em guest foi
fechado pelo supervisor final. **Veredito e publicação: conversa principal**
(este relatório não publica nada).

**Correção fora deste pacote:** o item do dono das 15:33 (no Luna,
"Configurações" deve abrir **janela Luna de verdade com todas as áreas numa
tela só**) foi registrado como **FALHA de forma** neste pacote e corrigido no
staging regenerado (apps **9.3.32**, desktop **9.4.27**) — **reteste à parte**,
não entra neste veredito.

---

## F1 — Luna funcional (desktop 9.4.26)

| Item | Veredito | Evidência |
|---|---|---|
| Crash `ao_todos_luna` (aridade) corrigido na fonte | **PASSA** | assinatura `(arg)` + filtro `clique_tipo()==1`; auditoria de aridade de todos os callbacks Luna sem outros casos |
| "Todos os programas" no guest, sessão viva | **PASSA** | `f1-01-todos-programas-sessao-viva.png` — painel com os 22 apps abre e a sessão gráfica segue viva (era o crash real do dono de 2026-12-06 12:31) |
| Configurações pelo Painel de Controle (menu Luna) | **PASSA** (abre) | `f1-05-config-via-painel-controle.png` |
| Configurações por Todos os programas | **PASSA** (abre) | `f1-04-config-via-todos.png` (o app abriu na seção Drivers — restaura a última seção; abrir é o que o item pedia) |
| FORMA da janela de Configurações no Luna | **FALHA** (pré-registrada) | abre o painel escuro "Escolha uma seção:" (`f1-04`/`f1-05`), não a janela Luna com todas as áreas do preview do dono → correção 9.3.32 em staging, reteste à parte |
| [Fazer logoff] → greeter → login de volta | **PASSA** | `f1-02-logoff-greeter.png`, `f1-03-login-de-volta-luna.png` (sessão volta em Luna; senha `aceite132` aceita) |
| [Desligar o computador] → energia → Desligar → Confirmar | **PASSA** | `f1-03-energia.png` (painel "Energia e sessão"); guest desligou pelo fluxo real (rig: "nenhuma VM rodando") |
| Log por último no desligamento | **PASSA** | `energia.log` do guest: `07:55:41 desligar \| pedido recebido → marca de fim de sessao gravada → sincronizacao dos discos feita → tudo pronto`; log do dia termina em `07:55:41 desktop \| energia \| desligar`; partição montada no host sem dano |
| Energia: Sair pelo painel (sessão 07:54) | **PASSA** | idem no `energia.log` (`sair \| … servidor da IA parado … tudo pronto`) |

## F2 — Luna fiel ao preview (desktop 9.4.26)

| Item | Veredito | Evidência |
|---|---|---|
| Papel de parede Bliss inteiro, sem corte | **PASSA** | `f2-01-desktop-luna-inteiro.png` — desenho 1366×768 inteiro, borda a borda, sem tarjas pretas; a faixa azul no canto inferior esquerdo **é do desenho original do dono** (provado por pixels: no bliss 1280×800 dele, x≈7% vira de verde para `#3A6EA5` a ~88% da altura; no redesenho, a ~85%) |
| Ícones do desktop (Lixeira/Meu Computador/Meus Documentos) | **PASSA** | `f2-01` — Lixeira com o balde XP novo desenhado (`1f6cb7f2…`); os 24 arquivos de ícone do Luna são byte-idênticos ao pacote do dono (hashes conferidos pela revisão) |
| Barra Luna: Iniciar verde, Janelas, slots, bandeja, relógio empilhado | **PASSA** | `f2-01` e `f1-00-menu-luna-aberto.png` (hora sobre data, 4 ícones na bandeja) |
| Menu Iniciar de duas colunas igual ao preview | **PASSA** | `f1-00` — cabeçalho em gradiente, coluna branca de apps, coluna azul-clara de lugares, rodapé [Fazer logoff] laranja / [Desligar o computador] vermelho |
| Ressalva R1 (script não age se `desktop-items-0.conf` não existe) | **CONFIRMADA, sem efeito prático** | no guest o arquivo **nunca existiu** e o PCManFM **não roda** como provedor de desktop (sessão do `nas`, `find` vazio em /opt, /root, /home): quem pinta papel de parede e ícones no Luna é o **próprio app desktop**. O ramo de papel de parede do `interface-aplicar.sh` é hoje código morto — se um dia o PCManFM voltar a prover o desktop, a R1 morde. O efeito pretendido (fit, sem corte, fundo não-preto) está entregue pelo desktop |
| Ressalva R2 (ramo com PCManFM vivo nunca exercitado) | **SUPERADA pelo mesmo fato** | as trocas de interface ao vivo (2× neste aceite) funcionaram sem PCManFM |
| Limites conhecidos (não são desta rodada) | registrados | ordem dos ícones do desktop é alfabética do gerenciador (Lixeira primeiro), não a do preview; rótulo "Meus Document…" trunca |

## F3 — Tela Modelos sem pisca/atropelo (apps 9.3.30)

| Item | Veredito | Evidência |
|---|---|---|
| Seleção não remonta a tela; detalhe no lugar | **PASSA** | `f3-01-modelos-base.png`, `f3-02-modelos-8b-aviso.png` (aviso de memória do 8B aparece no lugar) |
| Botões [Baixar]/[Copiar o link]/[Procurar] alcançáveis | **PASSA** | `f3-03-botoes-alcancados.png` (rolagem pelo trilho, mecanismo `ao_area`) |
| [Copiar o link] avisa no lugar, sem fechar a janela | **PASSA** | `f3-04-copiar-link-aviso.png` |
| Sequência Gemma 3: longo → curto sem fantasma → longo idêntico | **PASSA** | `f3-05-gemma3-longo.png`, `f3-06-curto-sem-fantasma.png`, `f3-07-gemma3-volta.png` |
| Janela mínima 520×440: monta limpa, sem atropelo | **PASSA** | `f3-08-minima-520x440-topo.png` (tamanho confirmado pelo ajudante do próprio app: `520 440`), `f3-09-minima-regiao-rolada.png`; itens entram inteiros ou não entram — nada cortado no meio |
| Selo da Biblioteca `[resposta da IA]` | **PASSA** | `f3-10-biblioteca-selo.png` — a nota "qual a receita do adubo organico da horta?" carrega o selo na lista da Biblioteca (9 notas) |
| **Observação P3 (nova)** — navegação na janela mínima | registrada | em 520×440 a vista da região tem 106 px e o passo da roda é 57 px: os deslocamentos da roda (múltiplos de 57) **nunca** caem na faixa estreita (16–22 px) em que a lista de sugeridos (100 px) cabe inteira — pela roda ela é inalcançável nesse tamanho; pelo arrasto do trilho o posicionamento é contínuo, mas o aceite não conseguiu pousar nela com o input sintético. Em 680×440 (uso normal) a lista é alcançável e foi provada (`f3-03`). Sugestão à conversa principal: passo de roda menor ou regra de desenho que encaixe a lista na vista |

## F4 — Motor 9.15

| Item | Veredito | Evidência |
|---|---|---|
| Lista longa trunca com "…" | **PASSA** | `f4-01-lista-longa-reticencias.png` |
| Ícone com alfa (degrau A, XRender) | **REPROVADO** | `f4-02-alfa-degrau-a-cantos-pretos.png` — cantos transparentes pintam **preto** sobre o gradiente Luna. Alcance observado no guest: ícones do menu Luna, da bandeja e do desktop UX sobre **quadrados pretos** (`f1-00`, `reg-04-retorno-ux.png`); os ícones do desktop Luna (pintados fora do motor) não sofrem. **Plano B (XShape) corre como frente separada por ordem da conversa principal — não retestado aqui** (provas `plano-b-*.png` são daquela frente) |

## F5 — Atualizador e histórico (shell 9.5.12 + desktop 9.4.26 + apps 9.3.30)

**Tudo PASSA** (fechado na primeira parte deste aceite, com o veneno real do
dono replicado no guest): aviso de erro de verificação **visível** no desktop
novo (`f5-03`); **autorreparo** do histórico com `indice.txt.pre-reparo`
preservado (`f5-02a`); pop-up de oferta **no mesmo ciclo** do reparo
(`f5-04`); corrente servida quebrada é **recusada** (`f5-07`); o app novo
**caminha** 28.5→29→29.5→30 (`f5-08`) e **recusa salto sem elo** (`f5-09`).
A máquina do dono se autorrepara ao receber a v29.5 pelo app (caminho que
hoje funciona) — sem edição manual do índice.

## Regressões

| Item | Veredito | Evidência |
|---|---|---|
| Conversa da IA (abrir, responder, Fontes) | **PASSA** | `reg-01-ia-conversa.png` |
| Quick-settings em UX (painel único, sliders, tiles) | **PASSA** | `reg-02-quick-settings-ux.png` |
| Quick-settings em Luna (mesmo painel, estilo Luna) | **PASSA** | `reg-03-quick-settings-luna.png` |
| Troca de interface UX → Luna | **PASSA** | `f2-01-desktop-luna-inteiro.png` |
| Troca de interface Luna → UX | **PASSA** | `reg-04-retorno-ux.png` — observação: o fundo do UX voltou **azul** porque o tema "luna" escolhido na tela Aparência persiste (tema ≠ interface; registrado para o juiz) |

## Achados incidentais (fora das frentes)

1. **Pacote de crash de um xterm esquecido** (`crashes/2026-12-06_074954-terminal`,
   código 84): um xterm aberto às 06:49 (fases anteriores do aceite) morreu
   quando o servidor X caiu na troca de sessão (logoff das 07:49) —
   `fatal IO error 104 … on X server ":0"`. O sistema de crashes empacotou e
   registrou certo (evento 49 da cadeia, íntegra). Não é defeito do produto.
2. **Rótulo final do quick-settings é mais largo que o painel** e corta na
   borda direita ("…toque na barra de volume p…") — cosmético, **pré-existente**
   (igual em UX e Luna; não é regressão da v29.5).
3. A cadeia de eventos do guest fecha íntegra (hash encadeado 44→49
   conferido na leitura do disco).

## Estado final do guest

Desligado **pelo fluxo real** (Iniciar Luna → [Desligar o computador] →
Desligar → Confirmar → `energia.sh`), com o rastro completo no
`energia.log` e a partição de dados lida no host sem dano (nbd desconectado
ao fim). Nenhum QEMU foi morto à força em nenhum ponto do aceite.

## Resumo para o veredito (conversa principal)

- **F1 PASSA** (com a FORMA da Configurações no Luna como FALHA separada,
  cuja correção 9.3.32 aguarda reteste no staging regenerado).
- **F2 PASSA** (R1 confirmada como código morto hoje; R2 superada).
- **F3 PASSA** (com a observação P3 de navegação na janela mínima).
- **F4 DIVIDIDO**: "…" PASSA; alfa REPROVADO no degrau A (plano B é frente
  separada).
- **F5 PASSA** integral.
- **Regressões PASSAM.**

---

# ADENDO — RETESTE FOCADO do pacote FINAL (2026-12-06, noite)

Escopo: só as correções que entraram DEPOIS do aceite consolidado, sobre o
staging final da v29.5 (`github-ota/v29.5/`, manifesto
`b63655414a23c5eb33efeecb0f1d4b998aeb7b41be5120c66f0dcc7aff45d6ad`;
motor **9.16**, shell 9.5.12, desktop **9.4.27**, apps **9.3.32**,
servicos 9.4.30; anterior = v29 `73343724…`). Guest: o mesmo a132.qcow2
do zero, que terminou o aceite consolidado com a v29.5 ORIGINAL aplicada
(9.15/9.4.26/9.3.30). Fotos em `aceite/provas/` com prefixo `rt-`.

## Preparação e aplicação (evidência)

- A loja de manifestos do guest tinha só `28.5.json=ebdfdb90…` ancorado
  (última manipulação do aceite); backups internos intactos
  (`manifestos.bak-f5`, `manifestos.bak-ok`). Estado mantido de propósito:
  com o índice terminando em 28.5, o caminho normal anda 28.5→29 pela
  ligação assinada e ancora a 29.5 final. (Restaurar o bak-ok quebraria:
  o `ultimo_sha` viraria a edição ORIGINAL `667118f9…`, que o `anterior`
  da edição final não referencia, e a caminhada é só para frente.)
- `pendentes/` continha SOBRA do andaime F5 do aceite (teste da v30
  fictícia): `pendentes.json` = `{"versao":30,"componentes":{"apps":
  9.3.31}}` + `apps-9.3.31.tar.gz`. Removido por inteiro via mount nbd
  no host com o guest desligado (mesma higiene dos scripts de restore
  do aceite) — sem isso, o boot aplicaria o pendente obsoleto.
- Fixture: staging final copiado para `~/propria-aceite/repo-b133`
  (servido pelo http.server 8081 do rig); hashes servidos conferidos
  por curl no host: manifesto `b6365541…`, manifesto-29 `73343724…`,
  motor `d330c2ab…`, desktop `80fdc0ca…`, apps `d0f373ae…`,
  shell `ea664c55…`, servicos `f28fa5ef…`. (O shell-9.5.12.tar.gz que
  estava no repo-b133 era OUTRA compilação 9.5.12, `a2d8c534…` —
  substituído pelo do staging final.)
- Aplicação pelo caminho normal do shell: `atualizar verificar` ofereceu
  exatamente "manifesto 29.5 (apps: 9.3.30 -> 9.3.32; desktop: 9.4.26 ->
  9.4.27; motor: 9.15 -> 9.16)"; `atualizar` andou a cadeia (1
  intermediário ancorado), baixou os 3 componentes; `reiniciar` pelo
  fluxo real; no boot seguinte o log gravou "atualizacao aplicada
  (apps 9.3.32, desktop 9.4.27, motor 9.16)" e `atualizar verificar`
  respondeu "sistema atualizado, nada de novo". `propria-c --versao`
  no guest: **Propria 9.16**. Histórico íntegro 28.5→29→29.5.

## O bloqueio do greeter — diagnóstico completo (NÃO é defeito do pacote)

Nos dois primeiros boots com o pacote final, a tela de login não
respondia aos cliques/teclas do harness QMP (drv132): a senha não
aparecia no campo, [Entrar]/[Desligar] mortos, e TODA foto saía
byte-idêntica (sha `0d18e2c8…`). Investigação, em ordem:

1. Xorg são (VT7, sem EE, dispositivos adicionados), CPU ociosa,
   `login_sessao.propria` byte-idêntico ao da 9.4.26 que funcionava;
2. clientes estranhos (xterm, sonda) conectavam e rodavam, mas não
   apareciam — estavam SOB a janela cheia do greeter, como se provou
   depois do login (foto `rt-00b-pos-login-sonda.png`: a sonda aberta
   na sessão, com moldura Luna e slot na barra);
3. o MESMO greeter sobre o motor 9.16 glibc compilado da mesma fonte,
   em Xvfb local, responde a clique e digitação normalmente
   ("aceite132|" no campo);
4. **a virada**: injeção XTest DENTRO do guest (python/ctypes,
   libXtst): warp+clique no campo + digitação → a senha apareceu;
   [Entrar] → login completo. A sessão inteira (menu, apps, painel,
   quick-settings, IA) respondeu por esse caminho até o fim do reteste.

Conclusão: o caminho de ponteiro do harness QMP (input-send-event abs
→ tablet USB → evdev/libinput) não entregou foco/cliques utilizáveis
ao greeter nestes boots — o campo só ganha foco por clique, e sem
clique nem a digitação (que chegava) tinha destino. NÃO é regressão
do pacote: apps, motor musl 9.16 e sessão provados vivos e corretos
pelo caminho XTest. Fica como item de infra do rig: investigar por que
o tablet/QMP falhou nestes dois boots quando o mesmo harness serviu
ao aceite consolidado horas antes (suspeita: corrida de subida do
dispositivo/estado do ponteiro no boot; o aceite pegou a sessão já
aberta, o reteste pegou o greeter frio duas vezes).

## Vereditos por item

### 1. Painel de Controle (correção do dono) — **PASSA**
- `rt-03-painel-de-controle-luna.png` (A foto decisiva): Iniciar Luna →
  Painel de Controle abre a janela NOVA — moldura IceWM Luna (título em
  gradiente "Painel de Controle", 3 botões), faixa em gradiente com
  ícone e subtítulo, corpo BRANCO com as **6 áreas numa tela só**
  (Aparência e experiência, Data e Hora, Energia, Rede e Wi-Fi,
  Drivers, Impressoras — ícone + título + descrição de 2 linhas),
  rodapé em gradiente com [Fechar] vermelho. Nada do painelzinho
  escuro "Escolha uma seção:".
- Clique em Data e Hora abre a seção dentro do app (`rt-04`); [Voltar]
  retorna ao painel na forma Luna (`rt-05`). Observação: o primeiro
  clique no [Voltar] se perdeu (remontagem de tela) e o segundo
  funcionou — mesmo comportamento de corrida já visto no aceite, sem
  defeito registrado.
- O modo Propria UX não foi tocado pela correção (provado na frente
  da correção, diff de fonte).

### 2. caixa_arredondada nos 5 pontos — **PASSA**
- Calculadora: visor é cartão branco arredondado com borda
  (`rt-06`); de quebra, 7+8=**15** ao vivo (`rt-06b`).
- Bloco de Notas: área de texto é cartão branco arredondado
  (`rt-07`); a faixa azul no topo interno do cartão é idêntica à foto
  de referência da própria correção (`depois-bloco.png`) — desenho do
  app, não defeito.
- Popup Data e Hora (clique no relógio): corpo arredondado E cartão
  interno branco arredondado com "Agora:/Sistema:" (`rt-08`).
- Slots de janela da barra: bordas arredondadas com janela aberta
  (`rt-03`, `rt-06`, slot "Painel de Controle"/"Calculadora").

### 3. Alfa do motor 9.16 na sessão real — **PASSA**
- Desktop inteiro refeito (`rt-01-desktop-luna-inteiro.png`), par
  direto da f2-01: Bliss inteiro em 1366×768, ícones do desktop e da
  bandeja (Wi-Fi, som, USB, escudo) sobre o céu/gradiente **sem
  nenhum quadrado preto**.
- Menu Iniciar Luna (`rt-02`): todos os ícones das duas colunas
  limpos sobre branco/azul-claro.
- "Todos os programas" (`rt-09`): lista completa sobre o painel da
  sessão; os ícones escuros que restam são tiles do próprio conjunto
  de ícones (fundo escuro arredondado desenhado), não o defeito do
  9.15 (canto transparente pintado de preto (0,0,0) — prova f4-02).
  Nos pontos em que o 9.15 falhava (bandeja e menu sobre o gradiente),
  o 9.16 está limpo. O preço conhecido do 1 bit aparece como desenho:
  centro semitransparente vira cor crua — aceito no plano B.

### 4. Sem regressão rápida — **PASSA**
- "Todos os programas" com a sessão VIVA no fim (`rt-09`) — o crash
  do hardware real (`ao_todos_luna`) não existe mais.
- Quick-settings abre pela bandeja (`rt-11`): Status do sistema com
  slider de volume, tiles Wi-Fi/Bluetooth/Desempenho/USB e áreas de
  rede/USB. Observação pré-existente (já anotada no aceite
  consolidado): o painel é largo e a última linha ("Som silenciado…")
  corta na borda direita — cosmético antigo, fora do escopo.
- Conversa da IA abre (`rt-10`) e o serviço acorda: "Modelo ativo:
  Qwen3-1.7B (Q8_0) · Contexto: 520 de 16384 tokens (3,2%)"
  (`rt-10b`), com [Biblioteca]/[Modelos]/[Copiar conversa] no lugar.

## Fechamento

Guest desligado pelo fluxo real da GUI (Iniciar → Desligar o
computador → Desligar → Confirmar; fotos `rt-12` a `rt-14`), rig
confirmando "nenhuma VM rodando". O guest fica com a v29.5 FINAL
aplicada e o histórico íntegro. **Nada foi publicado** — veredito e
publicação são da conversa principal.
