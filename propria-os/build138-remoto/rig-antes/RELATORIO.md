# RELATÓRIO RIG-ANTES — build138-remoto: reprodução dos sintomas S1/S2/S3 no guest v31

**Frente:** RIG-ANTES (reprodução e coleta de evidência, SEM corrigir nada).
**Data:** 2026-12-07, 21:52–22:10 JST.
**Guest:** `a132.qcow2` no rig KVM do notebook Debian (instalação do zero + cadeia OTA até a v31).
**Resultado em uma frase:** a sessão remota **nem chega a abrir** neste guest — o xrdp autentica o único usuário existente (`nas`), mas o sesman não consegue criar a sessão porque o Xvnc morre com `Permission denied` sobre o HOME do usuário; S1, S2 e S3 ficaram **bloqueados por um sintoma anterior (S0)**, provado 3×, e não foram simulados.

---

## Ambiente e método (o que foi feito, sem rodeio)

- Host Debian no ar, nenhuma VM rodando no início. VM `a132` subida pelo rig (`pc.py rig iniciar a132`, 2048 MB, KVM).
- O `vm.sh` usa rede user do QEMU **sem hostfwd**. Para alcançar o xrdp do guest a partir do host, adicionei em tempo de execução, via socket de monitor do QEMU (HMP `hostfwd_add`, sem tocar em nenhum arquivo): `tcp::3389-:3389` e `tcp::2222-:22`. Os forwards morrem com a VM.
- No host foram instalados pacotes de ferramenta que faltavam (ambiente do host, não do guest): `freerdp3-x11` (só havia as libs), `scrot`, `sshpass`. Já existiam: `xvfb-run`, `xdotool`, ImageMagick.
- Cliente RDP real: `xfreerdp3` sob `Xvfb :99` (1280×800), dirigido por `xdotool`, fotografado com `scrot`. Console local do guest acompanhado por screendump QMP (`qmp.py shot`) e cliques/teclas QMP.
- Credenciais: as dos registros — usuário da instalação `nas` (o greeter anuncia "Sessao do usuario principal (nas)"; o nome "shiokawa" das fotos da build132 era o rótulo da prova, não uma conta) e senha de fixture `aceite132` (NOTAS-132). Login local pelo greeter com essa senha **funcionou** (desktop Luna no ar), então a credencial está certa.
- Nada foi corrigido nem alterado no guest nem nas árvores de fontes. Únicas escritas no guest: o uso normal (boot, login local, abrir terminal) e a pasta de coleta `dados/coleta-rigantes/` com CÓPIAS de logs. Desligamento final por `poweroff` digitado no terminal local (ver ressalva no fim).

## Linha do tempo (JST; os logs do guest estão em UTC, −9h)

| Hora JST | Evento | Evidência |
|---|---|---|
| 21:53 | VM a132 no ar; boot até o greeter local | `fotos/console-boot.png` |
| 21:55:12 | **Tentativa RDP 1** como `nas` (credenciais na linha de comando do xfreerdp): sesman aceita o login ("login was successful - creating session") e falha: **"Can't create session for user nas - X server could not be started"** | `fotos/r1-login.png`; `logs/xrdp-sesman.log` |
| 21:55:56 | **Tentativa RDP 2** como `nas`, login interativo na janela do xrdp (único tipo de sessão oferecido: **Xvnc**): mesma falha, mesma tela | `fotos/r1b-apos-ok.png` (janela de login), `fotos/r2-sessao.png`, `fotos/r3-dropdown.png` (dropdown só tem Xvnc) |
| 21:57:52 | Login LOCAL pelo greeter → desktop Luna no ar (para espelhar o estado do servidor do dono, que tinha a sessão local ativa) | `fotos/rigantes-console-desktop.png`; `logs/diario-2026-12-07.log` ("sessao grafica inicio") |
| 21:58:22 | **Tentativa RDP 3** como `nas`, com a sessão local ativa: **mesma falha** (a foto é byte-idêntica à da tentativa 1) | `fotos/r4-sessao-localativa.png` |
| ~22:01 | **Tentativa RDP 4** como `root`/`aceite132`: recusada já na autenticação — "User does not exist, or could not be authenticated" | `fotos/r5-root.png` |
| ~22:02 | Diagnóstico pelo terminal local (root): leitura de `/var/log/xrdp-sesman.log`, `/etc/passwd` e permissões | `fotos/rigantes-sesman.png`, `fotos/rigantes-passwd.png`, `fotos/rigantes-usuarios.png` |
| ~22:04 | Cópias dos logs para `dados/coleta-rigantes/`; `poweroff` local; qcow2 montado **read-only** no host (qemu-nbd) e logs extraídos byte a byte | `logs/` desta pasta |

## S0 (bloqueante, novo neste guest) — a sessão remota não é criada: REPRODUZIDO 3/3

O `xrdp-sesman.log` registra, nas três tentativas (12:55:12, 12:55:56, 12:58:22 UTC), a mesma sequência para o usuário `nas`:

```
[INFO ] Access permitted for user: nas
[INFO ] Received sys login status for nas : logged in
[INFO ] Received request from xrdp to create a session for user nas
[ERROR] Error creating .vnc directory: Permission denied
[ERROR] Error calling exec (executable: /usr/libexec/xrdp/waitforx, ...) returned errno: 13, description: Permission denied
[ERROR] Can't run /usr/libexec/xrdp/waitforx - Permission denied
[WARN ] Cannot write VNC password hash to file /opt/propria/dados/.vnc/sesman_passwd-nas@propriaos:10: Permission denied
[INFO ] Starting X server on display 10: Xvnc :10 -auth .Xauthority -geometry 1280x800 -depth 24 -rfbauth /opt/propria/dados/.vnc/sesman_passwd-nas@propriaos:10 ...
[ERROR] An error occurred waiting for the X server
[ERROR] Error calling exec (executable: Xvnc, ...) returned errno: 13, description: Permission denied
[ERROR] A fatal error has occurred attempting to start the X server on display 10, aborting connection
```

Causa estrutural, conferida no próprio guest (terminal local como root):

- `/etc/passwd`: o **único** usuário humano é `nas` (uid 1000, home `/opt/propria/dados`, shell `/bin/sh`); fora ele, só contas de serviço e `qbitt` (1001). **Não existe usuário comum** neste guest: `dados/usuarios/` está **vazio**.
- `/opt` é `drwx------ root:nobody` e `/opt/propria` é `drwx------ root:root`: o usuário `nas` **não consegue nem atravessar** o caminho até o próprio HOME (`/opt/propria/dados`, que por si é `drwxr-sr-x nas:nas`). Daí todos os `Permission denied` do sesman/Xvnc acima (criar `.vnc`, gravar o `sesman_passwd`, o `waitforx` e o próprio Xvnc rodando como `nas`).
- Contraste com o hardware real do dono: lá a sessão remota era do usuário comum `teste`, com home sob `dados/usuarios/` — e a sessão **abriu** (display :10, evidência da build137). Neste guest esse pré-requisito não existe, e a conta que existe (`nas`) é justamente a que não consegue ter sessão Xvnc.

## S1 — apps não abrem na sessão remota: NÃO TESTÁVEL neste guest (bloqueado por S0)

Sem sessão remota criada, não há menu Iniciar remoto para clicar. Não simulei por outro caminho. O que a coleta mostra de relevante:

- `desktop-remoto.log` **não existe** em nenhum lugar da partição de dados deste guest (`find` na partição montada: zero resultados) — coerente: ele é gravado pela `sessao-remota.sh`, que nunca rodou aqui.
- O log do dia (`logs/diario-2026-12-07.log`) não tem **nenhuma** linha de sessão remota; só boot (12:53:44 UTC, incluindo "servidor-rdp-ativo: porta 3389"), o meu login local e o terminal local que abri para diagnosticar.

## S2 — botão de desligar não desliga na sessão remota: NÃO TESTÁVEL neste guest (bloqueado por S0)

Idem: não houve sessão remota onde clicar em Desligar. Registro honesto correlato: o `energia.log` coletado (`logs/energia-final.log`) **não tem nenhuma entrada de 2026-12-07** (a última é 2026-12-06 13:19 UTC, da rodada da build136) — nem da sessão remota (que não existiu) nem do meu desligamento de coleta (ver ressalva).

## S3 — Barra Propria flutua na sessão remota: NÃO TESTÁVEL neste guest (bloqueado por S0)

Sem sessão remota, não há barra remota para fotografar. (A barra da sessão LOCAL, fotografada de passagem, está docada no rodapé normalmente: `fotos/rigantes-console-desktop.png` e `fotos/rigantes-menu-iniciar.png` — isso é a sessão local, não prova nada sobre a remota.)

## Coleta (em `logs/` desta pasta, byte a byte via montagem read-only do qcow2)

| Arquivo | Origem | Observação |
|---|---|---|
| `xrdp-sesman.log` (90 linhas) | `/var/log` do guest | contém as 3 tentativas e os erros de S0 |
| `xrdp.log` (196 linhas) | `/var/log` do guest | conexões aceitas de 10.0.2.2 (o hostfwd), TLS ok |
| `diario-2026-12-07.log` (12 linhas) | `dados/.sistema/logs/2026-12-07.log` | boot + sessão local minha; zero linhas remotas |
| `energia-final.log` (23 linhas) | `dados/.sistema/energia.log` | última entrada 2026-12-06; nada de 2026-12-07 |
| `tmp-apps/*.log` (6 arquivos) | `/tmp/apps/` do guest | logs de apps da sessão **local** (vários vazios); nenhum é de sessão remota |
| `desktop-remoto.log` | — | **inexistente neste guest** (nunca houve sessão remota) |
| `dados/.sistema/crashes/` de hoje | listagem | **nenhum pacote de 2026-12-07**; só existe `2026-12-06_074954-terminal` (build136) |

Fotos em `fotos/`: console local (greeter, desktop Luna, menu Iniciar, terminal), as telas do xfreerdp (Connection Log das tentativas 1–3, janela de login do xrdp, dropdown só-Xvnc, recusa do root) e as telas de diagnóstico (sesman.log, passwd/permissões, listagem de dados/usuarios vazio).

## Ressalvas honestas

1. **O desligamento de coleta foi `poweroff` cru no terminal**, não o fluxo de energia do SO — por isso o `energia.log` não ganhou entrada de 2026-12-07. Não confunda essa ausência com o sintoma S2: S2 é sobre o botão **na sessão remota**, que não existiu.
2. O SSH do guest (porta 2222) existe e aceita `nas`/`aceite132`, mas entrega uma shell **enjaulada** (namespace próprio, sem acesso a `/var/log` nem ao HOME) — inútil para coleta; a coleta real foi pelo terminal local + montagem offline.
3. Para reproduzir S1/S2/S3 **dentro** de uma sessão neste guest, falta o pré-requisito que o hardware do dono tinha: **um usuário comum** (tipo o `teste` dele, com home em `dados/usuarios/<nome>`). Criar esse usuário mudaria o estado do guest e ficou fora desta frente (reprodução sem corrigir/alterar); fica como decisão para a frente seguinte. Alternativa de bancada: repetir o teste no próprio hardware do dono, onde a sessão abre.
4. Não dá para afirmar, só com este guest, se o bloqueio de travessia `/opt/propria` 700 também existe no servidor do dono — lá a sessão do `teste` abriu, logo ou as permissões diferem ou o caminho da sessão dele não esbarra nelas. O que está provado é o comportamento **deste** guest v31 instalado do zero.
