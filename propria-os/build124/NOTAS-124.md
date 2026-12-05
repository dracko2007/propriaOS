# Build 124 — NOTAS (rodada de correções do dono)

Aceite OBRIGATÓRIO no rig KVM do notebook dele (1366×768), screenshots lidos
um a um. Provas em `aceite/provas/` (ROTEIRO em `aceite/ROTEIRO.md`).

**Empacotamento: OTA v23** encadeada na v22 publicada
(anterior = `bdeb3ff346a6b2a317960424cb4f488f20bd864aa4da94f6609122797088c370`).
Staging em `github-ota/v23/` + walk link `manifesto-22.json/.sig` byte-exatos.
**NÃO subido ao GitHub** (publicação só com o toque dele).

| Componente | Versão | sha256 do tarball |
|---|---|---|
| servicos | 9.4.22 | `6dc1478a44299be1ea2807db4064cac18f0bb35782b19157fddd33293b10449e` |
| apps | 9.3.20 | `3b561077c150600f0de4bec16c91ec949d09b9dc3df2465f549e5cbe5f5f28db` |
| desktop | 9.4.12 | `7dd662d92b3e28819e6d70b011527fe0ec47036a72de997f4eade7712463dc3a` |
| motor / shell | 9.9 / 9.5.10 | inalterados |

Manifesto v23 final: sha256 `1eb03db43417204aab33ab408b4d74a5814e3ced5926445db2a562aecf727f09`, assinado (Ed25519).

> Nota de processo: o guest aplicou uma v23 intermediária (manifesto
> `919a364d…`, servicos `28a4832f…`) porque o aceite aconteceu em cima dela.
> As diferenças para a v23 final são só os arquivos `drivers.sh` (correção
> Bluetooth) e `ia_janela.py` (3 correções) e `ia_conversa.propria` (2
> correções) — todos provados por hot-patch byte-idêntico no mesmo guest,
> antes do empacotamento final. As versões (9.4.22/9.3.20/9.4.12) são as mesmas.

---

## FRENTE 1 — Som e Bluetooth: detecção mentirosa

### Diagnóstico no hardware dele (via Debian, SSH)
- Dois controladores HDA: `00:03.0` Haswell **HDMI** (8086:0c0c) e `00:1b.0`
  PCH 8 Series (8086:8c20). **Placa 0 = HDMI** (codec Intel 0x80862807, 3
  saídas HDMI); **placa 1 = PCH com codec analógico Realtek ALC269VC**
  (0x10ec0269, playback 1 + capture 1). Ou seja: na máquina dele o som de
  verdade é a placa **1**, e tudo apontava para a placa 0 (HDMI, sem alto-falante).
- Bluetooth: adaptador **Intel 8087:07dc** (USB); no Debian o hci0 existe
  (DOWN porque o bluetoothd não roda lá — normal).
- Na imagem Propria já existiam: `snd-hda-codec-realtek.ko`, firmware Intel BT
  (`ibt-11-5.sfi/.ddc.zst`), `btusb.ko`/`btintel.ko`. Não faltava módulo nem
  firmware — faltava **detecção e configuração honestas**.

### Causa raiz (provada no guest)
1. `/dev/snd/*` é `root:audio 0660` e **nenhum usuário humano está no grupo
   audio** → contextos não-root (SSH, xrdp) recebem "cannot find card" da ALSA.
2. Placa padrão = 0 = HDMI (sem controle Master) → `amixer get Master` da
   bandeja falhava → "Sem placa de som". E o Configurações dizia FUNCIONANDO
   porque o `estado` do drivers.sh só checava "existe alguma placa" + "amixer
   existe", e mostrava o nome da PRIMEIRA placa (a HDMI).

### Correções (servicos 9.4.22 + apps 9.3.20 + desktop 9.4.12)
- `drivers.sh detectar_audio()`: lê `/proc/asound/pcm`; playback não-HDMI =
  analógico. `estado` emite `audio_tipo=analogico|hdmi|nenhum`, `audio_carta`
  e `audio_nome` **da placa relevante**. Testes com fixtures (máquina dele →
  analogico|1|PCH; só-HDMI → hdmi|0; guest → analogico|0; vazio → nenhum|-1).
- `acertar_som()` na subida: modprobe dos codecs, `chmod 0666 /dev/snd/*`
  (resolve o grupo vazio), se há analógica escreve `/etc/asound.conf`
  (defaults pcm/ctl = placa analógica) e tira o Master do mudo a 70%.
- Configurações→Drivers: FUNCIONANDO só com analógica+amixer; só-HDMI mostra
  "SÓ HDMI" com explicação; sem placa = FALTA DRIVER.
- Bandeja: `amixer -c <placa analógica>` sempre; mensagens honestas por modo.
- **Bluetooth — bug real achado no aceite**: o log `drivers-bt.log` mostrou
  `bluetoothd: not found` — o script chamava o daemon pelo nome puro, mas ele
  mora em `/usr/lib/bluetooth/bluetoothd` (a checagem de "instalado" usava o
  caminho certo; só a chamada estava errada). **É o "instalou, mas nao subiu"
  da foto dele também.** Correção: resolução do daemon
  (`/usr/lib/bluetooth/` → `/usr/libexec/bluetooth/` → PATH), `mkdir
  /var/lib/bluetooth`, espera do socket do barramento, log em
  `dados/.sistema/drivers-bt.log` com a última linha no `motivo`.

### Provas no guest
- Bandeja: volume **73% → 78%** ao clicar Aumentar (provas 24/25; painel e
  barra concordam); `acertar_som` deixou 70% na instalação.
- Configurações→Drivers: **"FUNCIONANDO - HDA-Intel - HDA Intel"** (nome da
  analógica, não mais HDMI) e Bluetooth: **"Sem adaptador Bluetooth nesta
  máquina. (O serviço pode subir, mas não há hardware para usar.)"** (prova 27).
- Após o hot-patch do Bluetooth + "Instalar o que falta": **"Resultado:
  INSTALADO E FUNCIONANDO. Pacotes no lugar, som (amixer), energia (acpid) e
  Bluetooth no ar."** (prova 30); daemon de pé ≥2 min sem adaptador, log limpo.

### PARCIAL honesto (só o hardware dele prova)
- Codec **ALC269VC real** (placa 1) e o **adaptador Intel BT 8087:07dc**:
  o guest só tem a analógica virtual (placa 0). Para ele confirmar no
  hardware real, após a v23: abrir Configurações→Drivers (deve dizer
  FUNCIONANDO com o nome da placa PCH/Realtek e Bluetooth funcionando) e
  testar o volume pela bandeja. A lógica está provada com fixtures dos
  `/proc/asound` dele e no guest.

---

## FRENTE 2 — Conversa da IA: balões, cópia e redimensionamento

App `ia_conversa.propria` reescrito (apps 9.3.20) + ajudante novo
`ia_janela.py` (servicos 9.4.22, ctypes/libX11 — mesmo precedente do
`barra_strut.py`; o motor não tem evento de resize nem consulta de tamanho).

- **Balões**: conversa como lista de mensagens; dono à direita (verde
  `#2e5d3a`), IA à esquerda (azul `#2f5d75`), borda clara, nome de quem
  escreveu acima de cada balão, largura medida pelo texto. Rolagem por
  "▲ Mais antigas / ▼ Recentes" seguindo o fim por padrão.
- **Cópia**: botões "Copiar conversa" e "Copiar resposta". O ajudante
  `ia_janela.py copiar <arquivo>` vira dono de CLIPBOARD+PRIMARY servindo
  pedidos de colar por até 10 min; `colar` lê de volta. **Fallback sempre
  junto**: a conversa também é salva em `dados/IA-conversa.txt` (e a resposta
  em `dados/IA-resposta.txt`), avisado na tela.
- **Redimensionamento real**: o app vigia o tamanho da janela a cada ~3
  tiques (`ia_janela.py tamanho` mede o CLIENTE da janela); se mudar >12px,
  remonta o layout no tamanho novo preservando o texto do campo. Limites:
  área útil 1366×728, mínimo 520×440.

### Bugs do ajudante achados e corrigidos DURANTE o aceite
1. A busca da janela pegava o QUADRO do IceWM (mesmo título) → passou a pegar
   a janela mais funda com o título.
2. `XTranslateCoords` não existe — o símbolo é **`XTranslateCoordinates`**;
   o ajudante morria em silêncio e o resize nunca acontecia (a "maximizada"
   era só o quadro; o layout ficava 680×580).
3. `ConnectionNumber` é MACRO, não símbolo — o dono da seleção morria antes
   do loop de eventos e ninguém respondia ao colar; virou sleep-poll de 0,05s.
4. **Cópia pelo botão do app falhava** (colar rc=1) embora o mesmo comando
   funcionasse no terminal e num programa sem janela: o dono da seleção,
   filho direto do processo gráfico, morria no remontar da janela. Correção:
   lançamento **destacado** (`nohup … &`, o mesmo padrão dos outros fundos
   do app). Provado em seguida pelo botão.

### Provas no guest
- Balões: prova 41/48 — "Você: qual a capital da Franca" (verde, direita) e
  "IA Propria: A capital da França é Paris." (azul, esquerda).
- Maximizar DE VERDADE: cliente medido **1366×708 em (0,20)**; prova 39 —
  balão do dono encostado na direita, campo com ~1135px, botões no rodapé.
- Cópia: prova 40 (aviso na tela) + `dados/IA-conversa.txt` com o texto
  exato; **round-trip X11 provado**: após clicar "Copiar conversa" NO APP,
  `ia_janela.py colar` devolveu a conversa inteira (rc=0).

---

## FRENTE 3 — Fim da atualização: progresso + Reiniciar agora

Onde vivia o fluxo: o **pop-up de atualização do desktop**
(`desktop_sessao.propria`, desktop 9.4.12). Ao Sim, o desktop antigo mostrava
só "Atualização baixada - será aplicada no próximo boot." com um OK
(prova 13 = o "antes", capturado na OTA v22→v23 deste aceite).
Nota: o app **Atualizador** já tinha barra de progresso desde a v17 e botão
de reiniciar — a reclamação era do fluxo do pop-up, e foi ele que mudou.

Agora:
- Ao Sim abre `abrir_atualiz_progresso()`: janela com **barra de progresso +
  %**. A fração é honesta: vem das linhas "(baixando)" do log da shell
  (componente k de N → barra = (k−1)/N); antes do primeiro componente, fase
  indeterminada animada, **sem % inventado**.
- No fim, `atualiz_final()`: baixada → texto claro + botões
  **[Reiniciar agora]** e **[Fechar]**. "Reiniciar agora" usa o caminho de
  energia do próprio desktop (`pedir_confirmacao("reiniciar")` →
  Confirmar/Cancelar). Falha de download tem tela própria.

### Prova no guest (fixtures v24/v25, só para o aceite — NÃO é publicação)
Cadeia: guest na v23 → servidor fixture `repo124b` (manifesto v24
`4c5b7ba8…`, anterior = âncora do guest) → boot limpo → pop-up "Nova versão
do sistema: 24, servicos 9.4.22 -> 9.4.23" (prova 60) → Sim → download
(rápido no fixture local) → **tela final com [Reiniciar agora] e [Fechar]**
(prova 62) → Reiniciar agora → **confirmação "Reiniciar agora para aplicar
a atualização? Os serviços do NAS param junto."** (prova 63) → Confirmar →
reboot → `ota.log`: **"2026-12-04 13:20:57 atualizacao aplicada
(servicos 9.4.23)"**.
A janela de progresso em si foi capturada numa segunda volta (fixture v25,
servicos 9.4.24, `repo124c`): pop-up (prova 64) → Sim → **"Baixando a
atualização... Verificando a assinatura e a corrente de manifestos..." com
a barra Fluent animada na fase indeterminada** — provas 65 e 66, tiradas com
~3s de distância, mostram o segmento laranja AVANÇANDO, sem % inventado —
→ tela final de novo (prova 67), fechada com [Fechar] (a v25 ficou pendente
no guest do rig, sem aplicar — estado de teste, sem efeito no pacote).

### Incidente do aceite (transparência)
A primeira aplicação da v23 falhou 2× com `tarfile EOFError`. Causa raiz:
**kills duros meus no QEMU** (corte de energia sem sync) rasgaram escritas
recentes da partição de dados do guest (o tarball em pendentes truncou em
192.937.984 B). A shell (confere sha256 pós-download) e o aplicador (manteve
pendentes e fez rollback limpo) eram inocentes. Reparo com tarball íntegro +
`sync` + reboot iniciado pelo guest → aplicado. **Lição: nunca matar o QEMU;
reiniciar sempre por dentro do guest.**

---

## FRENTE 4 — Gestão de modelos da IA (acréscimo do dono)

Mesmo app da Frente 2 + `ia.py` (servicos 9.4.22) com subcomandos novos e
`instalar-modelo.sh` generalizado.

- **Estante**: modelos moram em `dados/.sistema/ia/modelos/<arquivo>.gguf`
  (+ `<arquivo>.info`: rótulo e URL de origem). O ativo é o symlink
  `modelo.gguf`. `ia.py organizar` migra o modelo solto antigo para a
  estante (provado: o 1.7B do guest migrou e a conversa mostrou "Modelo
  ativo: Qwen3-1.7B (Q8_0)").
- **Sugeridos** (só oficiais Qwen, GGUF; dados conferidos na API do HF):
  0.6B Q8_0 **639.446.688 B** · 1.7B Q8_0 **1.834.426.016 B** · 4B Q4_K_M
  **2.497.280.256 B** · 8B Q4_K_M **5.027.783.488 B**. A tela mostra link
  completo visível, tamanho e **nota de custo em linguagem simples** (RAM e
  lentidão na CPU dele); botões **Baixar o selecionado** (com progresso em
  MB na tela da conversa) e **Copiar o link**.
- **Trocar**: lista de instalados com o ativo marcado e **Usar o
  selecionado** (troca o symlink, mata o servidor; nada roda no boot).
- **Procurar**: lista os `.gguf` de Downloads e da pasta principal + campo
  de caminho; `ia.py importar` valida existência + extensão + ≥1 MB +
  **magia "GGUF"**; inválido = recusa em linguagem simples.

### Bugs achados no aceite (Frente 4)
- Baixar pela tela de Modelos **não mostrava progresso**: a tela de
  progresso mora na conversa (e o tique que vigia o fim só existe nela).
  Correção: `iniciar_download` troca para a tela da conversa. Re-provado:
  prova 53 — "Baixando Qwen3-0.6B (Q8_0)... 111 MB de ~609 MB (da fonte
  oficial Qwen)."

### Provas no guest
- Tela Modelos: instalados + sugeridos com tamanhos (provas 42/45); link
  oficial completo do 0.6B + nota "O mais leve e rapido desta lista."
  (prova 43).
- **Download real pelo app**: Qwen3-0.6B baixado do Hugging Face —
  **639.446.688 B exatos** (tamanho oficial), `.info` gravado, fim "ok".
- **Troca**: Usar o selecionado → "Modelo ativo: Qwen3-0.6B (Q8_0)"
  (prova 47) → respondeu "A capital da França é Paris." nos balões (prova 48).
- **Procurar**: lista achou os dois arquivos de teste (prova 49); inválido
  recusado — "Esse arquivo nao e um modelo de IA (.gguf) de verdade - nada
  foi importado." (prova 50); válido importado — "Importado:
  ModeloTeste.gguf (609 MB). Ele ja aparece na estante." + [Usar agora]
  (prova 51) → Usar agora → "Modelo ativo: ModeloTeste" (prova 52).
  (Detalhe: o banner de "modelo antigo" da build123 aparece para o
  importado porque a regra é pelo nome — arquivo de origem desconhecida é
  tratado como antigo, com o botão Trocar. Comportamento mantido.)
- Uma primeira tentativa de "Usar agora" fechou o app sem erro registrado;
  **não reproduziu** na repetição com log (fluxo completo OK, log limpo).
  Registrado aqui por honestidade; se recorrer no hardware dele, o log do
  app é o próximo passo.

---

## Resumo do aceite
- Frente 1: provada no guest (detecção, bandeja, Configurações, bluetoothd
  corrigido e no ar). **Parcial**: ALC269VC + adaptador BT reais, só no
  hardware dele.
- Frente 2: provada (balões, maximizar com layout real 1366×708, cópia
  clipboard + .txt com round-trip).
- Frente 3: provada de ponta a ponta no desktop novo (pop-up → progresso →
  [Reiniciar agora]/[Fechar] → confirmação → aplicado, ota.log 13:20:57).
- Frente 4: provada (sugeridos com link/tamanho/custo, download real de
  639.446.688 B, troca entre instalados respondendo, Procurar válido e
  inválido).
- v23 final em `github-ota/v23/`, **aguardando o toque dele para publicar**.
