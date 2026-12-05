# build127 — NOTAS (rodada da v25.5)

Rodada montada 100% do uso real do dono na v25 (2026-12-05): os
crashes, a foto da tela de Modelos, a foto do medidor, o pop-up
cortado e o desligar travado da sessão dele. Base: v25 (motor
9.13, shell 9.5.11, desktop 9.4.14, servicos 9.4.24, apps 9.3.22).

**Versões da v25.5:** motor 9.13 (inalterado), shell 9.5.11
(inalterada), **desktop 9.4.16**, **servicos 9.4.25**, **apps
9.3.23**. Staging em `github-ota/v25.5/` — manifesto sha256
`a387649e69384cdd643d685ff704f6b3a335e345a9a5514636ec95895817748f`,
anterior = v25 publicada (`f147e3b1…`), walk link manifesto-25
byte-exato. **NÃO PUBLICADO** — aguarda a conversa principal.

Aceite no guest do rig KVM (fixture 29 = o conteúdo da v25.5 com
rótulos de fixture; fixture 30 = só o desktop 9.4.16). Provas
(screenshots lidos) em `build127/aceite/provas/`. Observação
honesta: parte dos PNGs das provas intermediárias se perdeu com
a limpeza do /tmp do sandbox antes da cópia final; cada veredito
abaixo foi lido na tela no momento da prova e está registrado no
diário (`build127/logs/diario.md`).

---

## Frente 1 — PCManFM segfaulta (gestor-de-arquivos, sinal 11)

**Diagnóstico corrigido pela inspeção do guest:** o banco de
mime está COMPLETO na imagem (a leitura inicial de "mime vazio"
era erro de comando). Os defeitos reais, presentes nos dois
pacotes de crash do dono:

- o `loaders.cache` do gdk-pixbuf EMBARCADO estava velho: 11
  loaders, **sem o SVG**; o `gdk-pixbuf-query-loaders` do
  próprio guest gera 12 (com svg). O tema GTK falha no
  `bullet-symbolic.svg` — é a última linha antes do
  "Segmentation fault" nos dois pacotes;
- `~/Templates` ausente (aviso nos dois pacotes).

**Correção (servicos 9.4.25):** loaders.cache regenerado (os
bytes foram gerados pelo próprio guest) + criação de Templates
(root, /, dados e por usuário) no `05-usuarios.start`.

**Prova no guest:** pcmanfm novo sobe com **pixbuf = 0 e
Templates = 0** no log de partida; os 3 Templates existem;
navegação por raiz/capturas/dados (45 itens), 3 abas, processo
vivo. A cascata de GLib-GIO-CRITICAL da partida (10 linhas) é um
ruído conhecido do libfm/glib e aparece igual antes e depois —
declarado, não é o defeito. **O segfault em si NÃO reproduziu no
guest** apesar da navegação pesada: o gatilho do dono
provavelmente envolve os volumes do hardware real (NTFS sda4,
Debian sda2, USB). A captura de crash segue armada; se voltar,
o pacote novo vem sem o ruído do tema.

## Frente 2 — Desligar travou: a sequência em passos do dono

**Desenho entregue (espec literal dele):** `sistema/energia.sh`
(servicos 9.4.25) executa desligar/reiniciar/suspender/sair como
uma sequência de passos, cada um gravado com `sync` na trilha
persistente `dados/.sistema/energia.log`: pedido recebido →
marca de fim de sessão (só nas 3 ações terminais; suspender não
marca, porque o /tmp sobrevive à suspensão e uma marca velha
calaria diálogos de crash reais depois) → servidor da IA parado
(TERM, espera, KILL) → sincronização → **"tudo pronto" + sync —
o log é desligado POR ÚLTIMO** — e só então o comando final
(poweroff/reboot/mem/sair do X). Se travar de novo, a última
linha da trilha nomeia o passo. O desktop delega ao script por
nome, com retorno ao comando cru se o script faltar.

**Prova do script (guest):** as três ações terminais executadas
pelo script produziram trilhas completas e ordenadas, lidas no
arquivo depois de cada ação — sair (com "servidor da IA parado",
ele estava rodando), reiniciar e desligar (o guest desligou de
verdade; QEMU encerrou). Print da trilha completa no diário.

**ACHADO MAIOR DA RODADA — o defeito por trás do travamento do
dono:** pelo **menu Energia**, o desktop NÃO executa o comando
de energia depois da confirmação. Reproduzido 2× no guest (o
[Reiniciar agora] da fixture 29 no desktop 9.4.14 e o Sair no
9.4.15): a janela "Encerrando…" aparece, o relógio segue
andando, **a trilha nem é criada** e o servidor da IA segue
vivo. Rodando o `energia.sh` na mão, tudo funciona — o defeito
está no **spawn do desktop nesse caminho**: `ao_confirmar`/
`ao_sair` fazem `executar_cmd(touch …)`, criam a janela
"Encerrando…" e só então chamam o spawn da energia — esse
segundo spawn se perde (o spawn único do caminho de download
da atualização, que funciona, não tem essa forma). É o mesmo
sintoma do desligar travado dele no hardware real: a v25 já
tinha esse defeito; ele não nasceu na build127.

**Correção (desktop 9.4.16):** a confirmação agora só **agenda**
a ação (`agendar_energia`); quem dispara o spawn é o **tique**
do desktop, como primeiro ato do tique — o mesmo caminho dos
spawns confiáveis da sessão (a vigia da atualização). Parse
conferido no motor real. **Prova no guest: PENDENTE** — a
fixture 30 (só o desktop 9.4.16) foi aplicada pelo fluxo real
(pop-up → Sim → baixada) e o guest foi reiniciado para ativá-la,
mas o notebook do dono saiu do Tailscale antes do clique final
no menu Energia. Retomar: login → Iniciar → Energia → Reiniciar
→ Confirmar; o guest tem que reiniciar sozinho e a trilha
"reiniciar" tem que existir. Se o spawn do tique também falhar,
a frente vira defeito do motor (executar_cmd) e é a frente nº 1
da próxima rodada — a instrumentação já está toda no lugar
para o log do dono mostrar isso na primeira tentativa.

**Suspender:** o script cobre (sem marca, por desenho); a prova
no guest ficou de fora (risco de o guest não acordar pelo QMP e
prender o aceite) — fica para o hardware real dele.

## Frente 3 — Modelos: a região rolável quebrada

**Raiz (no código, não no uso):** em `montar_modelos()`, a
`area_clique` de tela cheia da região era criada POR ÚLTIMO —
ficava por cima da lista de Sugeridos e dos botões e engolia
cliques e roda; cada tique de roda roubado marcava remontagem
(a tela PISCAVA) sem mover nada; e a matemática da região dava
deslocamento máximo 0, então ela nem rolava.

**Correção (apps 9.3.23):** a área de tela cheia acabou; área
só na faixa da barra de rolagem (26 px) e só quando o conteúdo
estoura a vista; a guarda da roda não remonta mais quando nada
pode se mover.

**Prova no guest (as três queixas do dono, uma a uma):** a roda
sobre Sugeridos **rolou a lista até o fim** (o cursor da barra
desceu, sem piscar); o clique em "Bonsai-27B (Prism, 1-bit)"
**selecionou** (contorno laranja) e o bloco de detalhe abriu
com o link oficial; a região rolou junto para mostrar o
detalhe.

## Frente 4 — Copiar texto em todas as telas

**VPN (caso nº 1 dele):** com URL de login presente, o app
mostra o botão **[Copiar URL]**; ao clicar, o rótulo vira "URL
copiada! Cole no navegador com Ctrl+V:" e a URL vai para a área
de transferência de verdade (o ajudante `ia_janela.py copiar`,
o mesmo caminho provado do Copiar da conversa da IA).
**Prova no guest:** URL plantada → botão → `ia_janela.py colar`
devolveu exatamente a URL plantada.

**Modelos:** o "Copiar o link" já existia — estava morto sob a
área da Frente 3; com a correção ele voltou. **Prova:** clique
em Bonsai-27B → Copiar o link → a área de transferência contém
exatamente a URL oficial do GGUF.

**Seleção geral em rótulos** (arrastar para selecionar qualquer
texto da tela) é peça do **motor** e ficou DESENHADA, não feita:
o motor hoje só tem seleção nos campos de texto e na conversa
da IA (ajudante de banda). O passo desenhado: expor no motor um
modo "rótulo selecionável" que reutilize a banda da conversa
(marcar retângulos + ajudante) e o copiar atual. Não entrou na
v25.5 porque mexe no caminho de pintura de todos os apps —
risco desproporcional para uma rodada de correções; os dois
casos concretos que o dono citou (VPN e Modelos) estão
resolvidos com botão Copiar.

## Frente 5 — Tokens/s ao vivo na IA

**Correção:** a vigia de geração do `ia.py` grava a taxa no
`uso-atual.txt` (5º campo, `taxa_txt=`): durante a geração, a
média acumulada desde o primeiro token (só após ≥2 s); ao fim
do turno, a **taxa exata** (dos `timings` da resposta, senão
tokens/tempo de relógio). O app mostra no medidor: "· gerando a
X tok/s" ao vivo e "· X tok/s no último turno" no fim.

**Prova no guest:** três turnos reais na rota PRISM terminaram
com a taxa exata no medidor ("0,1 tok/s no último turno" — a
velocidade real deste guest) e o arquivo no formato novo foi
conferido ao vivo. **A foto do "gerando a" no meio da geração
não saiu:** neste guest o processamento do prompt domina
(minutos) e as janelas de decode são curtas demais para o
polling de screenshots; o caminho vigia→arquivo→app é o mesmo
que grava a taxa final provada. No hardware dele (27B a
~1,3 tok/s) a fase de geração é longa e o sufixo ao vivo vai
aparecer — confirmação dele na v25.5 fecha esta frente.

## Frente 6 — Pop-up de atualização cortado

**Correção (desktop):** um componente por linha no diálogo; a
janela cresce 22 px por componente além do primeiro e os
botões acompanham.

**Prova no guest:** arquivo de atualização plantado com os 5
componentes → o pop-up mostrou os 5, um por linha, nada
cortado ("apps: 9.3.23 -> 9.3.24 / desktop: … / servicos: … /
motor: … / shell: …"), respondido com Não. E a fixture 30
repetiu a prova pelo fluxo real (3 componentes, um por linha —
print em `aceite/provas/f6-f30-popup-fixture30.png`).

## Frente 7 — Medidor: a % com uma casa

**Correção:** a % do medidor de contexto agora é aritmética
inteira com **uma casa decimal e vírgula** (96/16384 → "0,6%").

**Prova no guest:** o medidor exibiu "(2,5%)", "(0,5%)",
"(4,3%)", "(1,3%)" em turnos reais — uma casa, sempre.

## Frente 8 — Resumo a frio na rota PRISM voltava vazio

**Raiz dupla no `garantir_servidor()`:** (a) a espera de saúde
desistia em ~90 s com o processo VIVO (a carga fria do PRISM
leva minutos); (b) a limpeza de pid velho MATAVA qualquer pid
do arquivo com mais de 100 s — assassinava o servidor ainda
carregando e a próxima tentativa recomeçava do zero. Resumo a
frio no PRISM **nunca** podia funcionar.

**Correção:** pid vivo que é llama-server = **esperar junto**
(saúde com teto de 600 s; morte detectada na hora); pid morto
ou reciclado = só limpar o arquivo, não matar ninguém; a
espera por configuração também subiu para 600 s. Vale para o
resumo e para a primeira pergunta a frio.

**Prova no guest (a prova da rodada):** servidor PRISM morto
de verdade (`pkill`, frio total) → `resumir-conversa` sobre um
histórico de 8 mensagens levou **10 min 21 s** (carga +
geração) e devolveu o resumo **não-vazio e correto** — Carlos,
Fukuyama, número da sorte 42, NAS de 8 TB, respostas curtas. O
código velho voltava vazio em ~90 s.

## Frente 9 — Banda da seleção durante o arrasto

**Correção entregue (apps):** o ajudante de banda agora pinta
os retângulos com GXcopy no âmbar do app e **repinta a cada
volta** (~40 ms) enquanto o arrasto dura; apagar usa
XClearArea com expose (o motor repinta o texto por baixo). A
versão "contorno" (XOR) não mudou.

**Prova no guest — parcial honesta:** o destaque **ao soltar**
está perfeito (o intervalo exato arrastado + o botão [Copiar
seleção]). Mas a banda **no meio do arrasto** não apareceu —
e o arrasto da barra de rolagem da conversa também não rolou:
**os eventos de movimento (clique_tipo 2) não estão chegando
ao app nos arrastos sintéticos do rig** (tablet absoluto),
enquanto clique de apertar/soltar chega. Com o código do app
conferido linha a linha (a banda é escrita no movimento) e o
ajudante correto, a causa estreitou para a **entrega de
eventos de movimento** (motor × entrada sintética) — não dá
para separar "defeito do motor" de "artefato do rig" sem
instrumentar o motor. Com o mouse real do dono, o arrasto é o
uso normal dele: a confirmação no hardware real decide; se lá
também não pintar, a frente nº 1 do motor na próxima rodada é
instrumentar o clique_tipo 2.

## Frente 10 — Rajada do menu Iniciar (×10)

**Hipótese com mecanismo:** o log só colapsa eventos idênticos
CONSECUTIVOS e o **fechar** do menu nunca é registrado — o "×10"
são 10 aberturas, cada uma precedida de um fechar silencioso.
Quem fecha sem registrar é a vigia de pop-ups ao consumir a
marca `/tmp/propria-fechar-popups` — e essa marca **não tinha
checagem de frescor** (a marca de energia, em contraste, checa
60 s). Sob carga, uma marca velha consumida tarde fecha o menu
recém-aberto; o dono reabre; o ciclo vira rajada.

**Correção (desktop, duas camadas):** o tique da vigia só fecha
se a marca tiver **≤1 s** (apaga a marca sempre); e quem abre
(Iniciar/Janelas/bandeja) apaga qualquer marca pendente ao
abrir.

**Prova no guest, nos dois sentidos:** marca plantada com data
de 2020 → o menu Iniciar abriu e **ficou aberto**; com o menu
aberto, um clique fora de verdade → **fechou** (marca fresca
honrada).

## Frente 11 — Console

Só conferência, como pedido: o `iniciar.sh` da shell 9.5.11
está **intacto** na árvore (v2 da build126: registra toda saída
do console em `dados/.sistema/console.log`, com backoff), e no
guest o `console.log` existe e é escrito (320 B na sessão do
aceite). Shell inalterada na v25.5.

---

## Resumo para o dono

- **Pronto e provado no guest:** F1 (ambiente GTK), F3
  (Modelos rola/seleciona), F4 (Copiar na VPN e nos Modelos),
  F6 (pop-up por linha), F7 (%), F8 (resumo a frio no PRISM),
  F10 (rajada do Iniciar), F11 (console), e o script+trilha da
  F2 nas três ações terminais.
- **Pronto, prova parcial no guest:** F5 (taxa exata provada; o
  sufixo "gerando a" ao vivo se confirma no hardware dele) e F9
  (correção no ajudante; a entrega de eventos de movimento do
  rig não deixou fotografar o meio do arrasto).
- **A decisão da rodada:** a F2 achou o defeito que travava o
  desligar dele — o spawn de energia do desktop se perdia
  depois da confirmação. A correção (agendar no clique, disparar
  no tique, desktop 9.4.16) está empacotada; a prova final do
  clique no menu ficou pendente porque o notebook saiu do
  Tailscale no meio — é o primeiro teste a fazer quando ele
  voltar (ou o primeiro log dele na v25.5, pelo fluxo novo).
- **Fora, declarado:** seleção geral em rótulos (peça do motor,
  desenhada na F4) e a prova de suspender no guest.
