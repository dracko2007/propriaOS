# Build117 — Rodada de UX, parte 1: JANELAS (SPEC-janelas, estágios 1+2)

**Veredito: FECHADA com aceite em guest no rig KVM do dono, em 1366×768.**
Componentes novos: **desktop 9.4.6** e **apps 9.3.9**, no **manifesto v16**
(anterior = v15 `4a638ef9…`), publicado no repo LOCAL (build100/repo) e
staged em `github-ota/v16/` — **nada foi enviado ao GitHub** (upload é da
conversa principal).

## Pacotes (hashes finais)

| componente | arquivo | sha256 |
|---|---|---|
| apps 9.3.9 | apps-9.3.9.tar.gz | `b6d5c7bb4520ca087d396d9e3cc17aa77ce26a74fb457c81f2753647269592b1` |
| desktop 9.4.6 | desktop-9.4.6.tar.gz | `7575fc8005939a4b44d0305efdd3f7fd4602882dd8c31c53ced6b8a0ecebce10` |
| motor 9.7 (inalterado) | motor-9.7.tar.gz | `ea782b3d430e6a116b40669dd6306cc231461af7133645512111f3c51559a3a5` |
| servicos 9.4.9 (inalterado) | servicos-9.4.9.tar.gz | `91428fee630e20cfb0f3bf43321df78a2b0d02b4c7f1e2b19b8aac0747aa9d3f` |
| shell 9.5.10 (inalterado) | shell-9.5.10.tar.gz | `a4ef8ed63625255526394eba617bf876263f710a5f1594396228881815accf1b` |
| **manifesto v16** | manifesto.json | **`c276312a2d880a92e2dcb8b6c77f36f4836352c0a841ab57d924eec4b6c9d4d2`** |

⚠️ O manifesto v16 teve três formas durante a rodada (correções do aceite,
todas ANTES de qualquer upload): `95f18b83…` (exceções por título no
winoptions — não funcionam, ver abaixo), `9d29ca29…` (correção painel()) e a
final `c276312a…` (idem + log do ajudante com fila de repetição). Só a final
está no repo local e no staging. Backup do manifesto v15 em
`build117/repo-v15-backup/`. Assinatura Ed25519 verificada com a chave
pública; a chave privada não saiu de `assinatura/`.

## O que mudou em cada componente

### desktop 9.4.6 (diff: `logs/desktop-9.4.5-vs-9.4.6.diff`)

1. **Reserva da faixa da barra (estágio 1 da SPEC — fim do corte de tela).**
   Causa raiz, lida no código: `painel()` no motor (propria.c ~linha 2686)
   grava SÓ a dica de classe — **nenhum strut existia em lugar nenhum**, logo
   o IceWM tratava a área útil como a tela inteira e as janelas deslizavam
   para baixo da barra de 40 px. Sem mudar o motor (regra da SPEC): novo
   ajudante **`etc/propria/barra_strut.py`** (python3 + ctypes/libX11, o
   python3 que a imagem já tem) lançado pelo `xinitrc` logo após o IceWM.
   Ele vigia (1 s) a janela de título "Barra Propria", lê a geometria dela e
   grava `_NET_WM_STRUT_PARTIAL` (bottom = altura da barra) +
   `_NET_WM_STRUT` legado. Se a barra renascer (a sessão reinicia ao aplicar
   configurações), ele reaplica. Verificado no host sob Xvfb: a propriedade
   lida de volta foi exatamente `[0,0,0,40, 0,0,0,0, 0,0,0,1365]`.
2. **Janelas de verdade (estágio 2).** O `etc/icewm/winoptions` antigo tinha
   a regra de classe `PropriaGUI.dTitleBar: 0` + `dBorder: 0` — TODO app
   Propria nascia sem título, sem botões, sem arrastar, sem resize. As duas
   linhas **saíram**: app Propria agora é janela normal do IceWM (barra de
   título, 3 botões, arrastar pelo centro do título, bordas de resize; o
   conteúdo continua em coordenadas absolutas, como manda a SPEC).
3. **As janelas da própria sessão continuam sem decoração — pelo mecanismo
   certo.** Menu Iniciar, lista de janelas, os 5 popups da bandeja, o aviso
   do atualizador, o resultado e a confirmação de energia são criados pela
   sessão; a 9.4.6 chama **`painel(<janela>)`** logo após criar cada uma
   (10 pontos em `desktop_sessao.propria`; a barra já chamava). `painel()`
   troca a classe WM para `propria-barra/PropriaBarra`, que o winoptions
   mantém sem título/borda e em todas as áreas — e só muda a dica de classe
   (sem efeito em foco/eventos; o popup de Wi-Fi tem campo de senha e segue
   funcionando).
   **Achado do aceite:** a primeira tentativa usou exceções por TÍTULO no
   winoptions ("Menu Iniciar.dTitleBar: 0") — **não funcionam no IceWM
   3.6.0**: a chave do winoptions é `res_name.res_class`, nunca o título
   (WM_NAME). As linhas por título do ficheiro antigo ("Barra Propria",
   "Menu Iniciar") eram inertes desde sempre, mascaradas pela regra de
   classe. O winoptions final só tem regras de classe + o comentário com o
   achado.
4. **Menu Iniciar esconde "Instalar o Propria OS" no sistema instalado**
   (item do dono). Detecção abaixo. Instalado: menu com altura 376, Saúde e
   Atualizador na última linha de apps, seção de energia logo acima da
   barra. Live: layout de sempre (altura 416, instalador presente).
5. **Log do ajudante com fila de repetição** (`_flush_log`): a linha de log
   não se perde se o /var/log ainda não estiver pronto quando o ajudante
   arranca (ver parcial P2).

### apps 9.3.9 (diff: `logs/apps-9.3.8-vs-9.3.9.diff`)

- **Só o Configurações** (`configuracoes.propria`): layout compactado para
  caber na área útil de 1366×768. Altura da janela 750 → **688** (limitada a
  `tela - 40 (barra) - 28 (título+bordas do IceWM)`) e posicionada centrada
  **dentro da área útil**, não da tela. Só mudaram coordenadas Y e o
  tamanho/posição da janela — todos os ids de elemento, callbacks e a ordem
  são os mesmos. Salvar/Fechar terminam em y≈678 < 688, acima da barra.

## Como o modo instalado/live é detectado

Função `sistema_instalado()` em `desktop_sessao.propria` (a sessão lê na
abertura; global `instalado`). Sinal primário: **`/proc/cmdline`** — a
entrada do GRUB que o instalador grava boota com `root=UUID=<uuid da
PROPRIA_RAIZ> rootfstype=ext4`; a sessão live da ISO boota **sem root= de
disco** (raiz tmpfs). Reforço: uma linha de `/proc/mounts` com dispositivo
`/dev/…` montado em `/`. Instalado ⟺ cmdline contém `root=UUID=` ou
`root=/dev/`.
Leitura via `executar_cmd(["cat", …])` — NÃO `carregar()`: o motor recusa
caminhos fora da árvore do programa ("caminho fora da pasta permitida",
provado no smoke de host).
Evidência real dos dois lados, capturada no guest:
- live: `BOOT_IMAGE=/boot/vmlinuz-lts modules=loop,squashfs,sd-mod,usb-storage quiet initrd=/boot/initramfs-lts` (sem root=) — `aceite/provas/live-sinais.png`
- instalado: `BOOT_IMAGE=/boot/vmlinuz-lts root=UUID=9a9a98d9-38aa-42c8-96bd-79936042a060 rootfstype=ext4 rootflags=rw quiet …` — `aceite/provas/instalado-sinais.png`

## Aceite (rig KVM do dono, 1366×768 via virtio-vga, 4096 MB)

Método: guest fresco da ISO 9.1.3 → instalação completa pela GUI →
`atualizar` apontado para o repo do rig (http://10.0.2.2:8077) → reboot →
provas. A rodada final (pacote `c276312a…`) refez o caminho inteiro num
segundo guest fresco. Screenshots em `build117/aceite/provas/` (cópia local;
originais em `~/propria-aceite/provas117/` no notebook).

| prova | veredito | evidência |
|---|---|---|
| Configurações inteira a 1366×768, Salvar/Fechar alcançáveis | **PASSOU** (nos dois pacotes) | `xterm2.png`/`winops-md5b.png` (1º), `f2-configuracoes.png` (final): janela com título+3 botões, rodapé exatamente no limite da área útil (y≈728), botões visíveis |
| Strut: janela maximizada para ACIMA da barra | **PASSOU** | `xterm-maximizado.png`: xterm maximizado ocupa (0,0)–(1366,728); a barra (728–768) fica 100% visível |
| Ajudante do strut rodando | **PASSOU** | `ps aux` no guest: `python3 /etc/propria/barra_strut.py` ao lado do icewm (nas duas sessões) |
| Mover janela com o mouse (centro do título) | **PASSOU** | `drag-depois.png` → `xterm-movido-mouse.png`: xterm +200 px exatos em x, mesmo tamanho |
| Mover por teclado (Alt+F7) | **PASSOU** | `xterm-movido-teclado.png` → `xterm-movido-teclado2.png` |
| Redimensionar (Alt+F8; e arrasto na faixa de resize do topo, ver P3) | **PASSOU** | `xterm-movido-mouse.png` (490×420) → `xterm-resize-teclado.png` (580×516) |
| Menu do guest INSTALADO sem "Instalar o Propria OS" | **PASSOU** | `v16-menu-instalado.png` (1º pacote — conteúdo certo, mas COM barra de título indevida, ver achado) e **`f2-menu-final.png`** (final): sem o item, **sem decoração**, Saúde+Atualizador na última linha, botões de energia inteiros |
| Menu da sessão LIVE com a opção de instalar | **PASSOU** | `live-menu3.png` (desktop embutido 9.4.1) + smoke de host do código novo nos dois ramos (`sistema_instalado()` verdadeiro/falso) |
| Popup da bandeja (Wi-Fi) sem decoração no pacote final | **PASSOU** | `f2-popup-wifi.png` |
| Cadeia OTA íntegra até a v16 final | **PASSOU** | `f2-atu.png` (download/staging) e `f2-log-hash.png`: `sha256sum` do manifesto ancorado no guest = `c276312a…`, idêntico ao publicado |
| Detecção instalado/live pelos sinais reais | **PASSOU** | cmdlines capturados nos dois modos (acima) |

## Achados e parciais honestos

- **P1 — Instalador da ISO 9.1.3 sem o modprobe pré-montagem (achado do
  aceite, NÃO é da build117).** Em guest virgem, o instalador embutido na
  ISO morre em `mount /dev/sda2` ("Invalid argument") porque o módulo ext4
  não está carregado; `modprobe ext4` manual destrava e a instalação
  completa. O conserto (`garantir_modulos()`) existe desde a build113, mas
  só na linhagem OTA (servicos ≥ 9.4.7) — a ISO 9.1.3 é anterior. No
  hardware do dono funcionou porque a sessão dele já tinha o ext4
  carregado. **A próxima ISO gravada precisa embutir servicos ≥ 9.4.7.**
- **P2 — A linha de log do ajudante não foi observada no guest.** O processo
  roda e o efeito (strut) está provado pela geometria; mas
  `/var/log/barra-strut.log` não apareceu em nenhum dos dois boots, mesmo
  com a fila de repetição da versão final (o código embarcado foi conferido
  no tarball). Hipótese não isolada: corrida com a (re)criação do /var/log
  no arranque da sessão. Fica registado para observação; o log é diagnóstico
  — a reserva em si está provada.
- **P3 — Arrasto de mouse no rig tem zonas traiçoeiras.** A faixa superior
  da moldura é zona de RESIZE (um arrasto horizontal nela não mostra nada;
  um vertical redimensiona — foi assim que o resize por mouse apareceu
  primeiro, em `drag-depois.png`). Mover é pelo centro do título (provado);
  o canto e a borda direita não responderam ao arrasto injetado via QMP —
  no hardware real são gestos padrão do IceWM; a sensação final é prova do
  dono, como as teclas FN.
- **P4 — Cosmético pré-existente (não é desta rodada):** no popup de Wi-Fi
  sem nenhuma rede encontrada, a linha "(nenhuma rede encontrada)" encosta
  na linha da senha. Layout do popup é o mesmo desde a 9.4.5; não foi
  tocado.
- **P5 — Teclado do guest (rig):** o layout X do guest não é US
  (shift+8 = "(", "_" sai "=", "*" sai "("), o que dificultou digitar
  comandos de diagnóstico; a conf do repo foi gravada via `nc` a partir de
  um servidor de uso único no host do rig. Sem impacto no produto.
- O servidor HTTP do repo do rig (porta 8077) ficou de pé no notebook, e o
  repo do rig guarda os ficheiros da v16 final. A VM de aceite foi
  desligada e o disco de teste apagado ao fim da rodada.

## Fora desta rodada (fila do dono, sem mudança)

Progresso (SPEC-progresso) + porte visual Fluent sobre o motor 9.7+ e a
seção de UX de verdade no Configurações = parte 2 da rodada de UX. Ponte
9.8 (`buscar`/lseek + abrir privado) segue como pré-condição para migrar
expandir/instalar. Upload da v16 ao GitHub: conversa principal.
