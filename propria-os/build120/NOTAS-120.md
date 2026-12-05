# NOTAS-120 — build120 (Rodada do dono, entrega 2) + RECUPERAÇÃO

Rodada: entrega 2 da "Rodada do dono" (inventário do dono de 2026-12-04
01:41 JST): (a) ferramenta de captura com gravação; (b) app Usuários
Propria Terminal com checklist imposto; (c) Tarefas de Matemática
nativo; (d) impressora via CUPS; (e) Gerenciador de Dispositivos.

O agente original da build120 encerrou SEM relatório no meio do
trabalho. Esta nota foi escrita pela **recuperação** (2026-12-04), que
auditou o que existia, completou o aceite que faltava no rig KVM e
registrou os vereditos. **Nada foi publicado**: o GitHub continua
servindo a **v18** (84f3fb50…); toda a cascata abaixo é LOCAL.

## 1. O que a recuperação encontrou

- Em vez de uma entrega única, o agente empacotou uma **cascata local
  v19→v24** (um manifesto por conserto, como nas rodadas de aceite
  anteriores): `build120/manifesto-v19..v24.json` (+.sig), pacotes em
  `build120/pacotes/`, stagings em `github-ota/v19..v24/`, repo local
  `build100/repo` servindo a v24.
- Cadeia **íntegra** (re-verificada): v19.anterior = sha da v18
  publicada; cada manifesto seguinte encadeia no sha do anterior;
  sha256(manifesto-v24.json) =
  `489686f465248d5d3e931417f820cff133b9316da0394469d07fb5e0aa1ce1ed`.
- `build120/aceite/` tinha só um `provas/` VAZIO e `logs/` VAZIO — o
  agente não salvou prova local nenhuma. Os screenshots do trabalho
  dele foram recuperados do host do rig (p*.png, meio.png) e estão em
  `aceite/brutas/` junto com as provas novas da recuperação (f*.png);
  o conjunto curado está em `aceite/provas/` (provas120-01..30).
- O guest `a120` estava rodando no rig, parado na **v21** (a caminhada
  dele parou no meio). A recuperação completou a caminhada até a v24.
- Árvores `comp-*` conferem com os tarballs finais empacotados
  (diff completo em apps 9.3.16 e desktop 9.4.9; arquivos-chave em
  servicos 9.4.16) — **com UMA exceção criada pela própria
  recuperação**: a correção do item (d) abaixo, feita na árvore
  DEPOIS do empacotamento (ver §4).

## 2. Mapa da cascata v19→v24

Motor **9.9** e shell **9.5.10** em todas. Componentes que mudam:

| Versão | apps | desktop | servicos | Conteúdo |
|---|---|---|---|---|
| v19 | 9.3.12 | 9.4.8 | 9.4.13 | A entrega inteira: Captura (app + captura.py + captura-tecla.sh + fechamento ffmpeg sob demanda), Usuários Terminal, seção Impressoras no Configurações, Dispositivos (app no desktop), Tarefas (serviço web local), CUPS (impressoras.sh + cupsd.conf) |
| v20 | 9.3.13 | — | — | Conserto do `temporizador()`: a forma de 3 argumentos (jan, ms, fn) quebrava a Captura (`tique_habilitar` indefinido) e os Drivers; forma certa é (ms, fn) — captura.propria + configuracoes.propria |
| v21 | 9.3.14 | — | — | Usuários Terminal: o app esperava "OK" mas o usuarios.py responde "USUARIO-CRIADO:"/"USUARIO-REMOVIDO:" — a 1ª versão tratava a criação como falha e não salvava os acessos |
| v22 | 9.3.15 | 9.4.9 | 9.4.14 | servicos: guarda de permissões de leitura na subida (40-midia.start) — bibliotecas da imagem em 750 e arquivos OTA sem leitura quebravam as sessões xrdp dos usuários do terminal; sessao-remota.sh ganha MOZ_DISABLE_CONTENT_SANDBOX=1; tarefas.sh sem --pidfile (o darkhttpd morria). **apps 9.3.15 e desktop 9.4.9 são bump só de carimbo** (conteúdo idêntico ao anterior, muda só versao.txt) |
| v23 | — | — | 9.4.15 | CUPS: FileDevice estava no cupsd.conf (errado — mora no cups-files.conf); impressoras.sh passa a ajustar o arquivo certo a cada subida |
| v24 | 9.3.16 | — | 9.4.16 | CUPS: o pacote cups 2.4.18 do Alpine NÃO traz o backend "file" — a fila de teste vira **socket://127.0.0.1:9101** (ouvinte local nc); botão vira "Criar fila de teste (local)"; FileDevice sai do cupsd.conf |

Hashes dos manifestos locais (sha256, 12 primeiros): v19 `ab42ea016617`,
v20 `1d9a657da948`, v21 `369a9267ee59`, v22 `3466f29c014a`, v23
`a9bcc03b3535`, v24 `489686f46524` (arquivos em build120/).

## 3. Vereditos por item do escopo (conjunto FINAL: apps 9.3.16 + desktop 9.4.9 + servicos 9.4.16 + motor 9.9 + shell 9.5.10)

Registro final no guest: `atualizar historico` lista os manifestos
19–24 e fecha com **"corrente integra (OK) - 6 manifesto(s)
encadeados por sha256"**; Atualizador mostra "Versão atual do
sistema: v24", "boots-falhos: 0" e, no Verificar, **"Você está na
versão mais recente (v24)"** / "Manifesto v24 verificado (Ed25519
OK)" (provas 12, 27, 28).

### (a) Captura de tela — ✅ PROVADO (com 1 parcial menor)

No conjunto final, em guest: app abre pelo menu (3 modos); captura de
**tela cheia** salva em `dados/capturas/` com prévia; captura de
**área** salva após arrasto (o overlay estilo Debian — retângulo
pontilhado + alças nos 4 cantos — está na prova 03, do agente
original); a tecla **PrintScreen reabre a ferramenta** (ligação do
IceWM → captura-tecla.sh); **gravação de tela** produz .mkv real
(ffprobe do agente: 31,28s, h264 1366×768 25fps; recuperação: "Vídeo
salvo … gravacao-…mkv (105659 bytes)"). O fechamento ffmpeg (235
pacotes, 779 MiB) instala sob demanda de `sistema/pacotes-captura/`
do próprio componente servicos. Provas 03, 04, 14–19.
- **Parcial**: o contador de segundos da gravação usa um
  temporizador que se re-arma a cada 1s e **morre no limite de
  temporizadores do motor (~15 ticks)** — o contador congela em
  gravações longas; a gravação em si completa e salva certo. Aviso
  no log: `temporizador 'tique_gravando' desativado … limite de
  temporizadores atingido`. Correção (usar um único temporizador
  ou relógio) fica para a conversa principal decidir.
- Parcial declarado no próprio app: a janela de controle da
  gravação APARECE no vídeo (não há compositor/bandeja para
  escondê-la).

### (b) Usuários Propria Terminal — ✅ PROVADO ponta a ponta

- GUI cria o usuário (agente: `aluno`), checklist editável, salvamento
  confirmado ("Acessos de aluno salvos: 2 app(s)") — provas 05, 06.
- No conjunto final: o app lista o aluno (persistiu ao reboot da
  v24) e o checklist recarrega EXATO: **[X] Firefox, [X] Tarefas de
  Matemática**, resto desmarcado (prova 21). Arquivo em disco:
  `dados/.config/acesso-usuarios.txt` =
  `aluno=Firefox|Tarefas de Matemática` (prova 22).
- A conta funciona: **SSH como aluno** entra, HOME =
  `dados/usuarios/aluno`.
- **Imposição AO VIVO provada pela recuperação**: sessão gráfica
  remota do aluno (Xvnc :10 + sessao-remota.sh, o mesmo caminho do
  xrdp) sobe limpa no conjunto final — a guarda de permissões da
  9.4.14 resolveu a classe de defeito que quebrou a tentativa do
  agente original (log antigo: `modulo nao encontrado:
  brilho.propria`, depois DISPLAY morto, em laço). O menu Iniciar
  da sessão do aluno mostra **SÓ Firefox e Tarefas de Matemática**
  (+ Energia/Programas) — nenhum app de administração, nenhum outro
  app (provas 29, 30). A imposição é dupla no desktop 9.4.9:
  `itens_visiveis()` filtra menu/Programas e `escolher()` (o funil
  único de lançamento) RECUSA o não permitido; root nunca é
  restrito; usuário sem entrada não é restrito (legado da shell);
  apps de administração são invisíveis a qualquer não-root.
- Parcial declarado no usuarios-acesso.sh: ao REDEFINIR a senha,
  File Browser/Nextcloud **não** são sincronizados (mantêm a senha
  da criação); sistema/Samba/painel sim.

### (c) Tarefas de Matemática — ⚠️ PARCIAL (estrutura sim, conteúdo não)

- Estrutura completa e provada: servicos serve
  `apps-web/tarefas/` via darkhttpd em **127.0.0.1:8085** a cada
  boot (tarefas.sh no gancho do 40-midia.start); o item "Tarefas de
  Matemática" do menu abre o Firefox nesse endereço (provas 07,
  26); está no checklist de acessos (e o aluno o tem liberado).
- **O CONTEÚDO nunca foi empacotado**: a pasta traz só a página
  provisória ("A estrutura está pronta; o conteúdo do app ainda
  não foi instalado nesta máquina"). O agente original foi
  **barrado por uma checagem de segurança do ambiente** ao tentar
  processar o clone do repositório do dono
  (dracko2007/tarefas_de_matematica — "Estudos Shougakkou", PWA
  TypeScript): leitura apenas, sem compilar/copiar. A receita
  manual está em `apps-web/tarefas/LEIA-ME.txt` (npm install;
  npm run build:site; copiar dist-site/* por cima). **Precisa da
  aprovação explícita do dono** para processar o conteúdo do
  repositório — decisão da conversa principal/dono.

### (d) Impressora via CUPS — ✅ PROVADO (com defeito achado e corrigido na árvore)

- No conjunto final, após reboot limpo: `impressoras.sh estado` =
  `cups=sim cupsd=sim habilitadas=sim filas=1 status=ok` (o CUPS
  sobe sozinho pelo gancho de boot); Configurações → Impressoras
  mostra o estado e as filas (provas 23, 24). A saga file:// →
  socket:// está no mapa da cascata (v23/v24).
- **DEFEITO achado pela recuperação** no `impressoras.sh` empacotado
  (linha 190): o ouvinte do teste era
  `nc -l -p 9101 > teste.ps < /dev/null >>log 2>&1 &` — a SEGUNDA
  redireção de stdout vence, então **a página de teste ia para o
  log e o teste.ps ficava com 0 bytes**, enquanto script e GUI
  diziam "concluido … (pagina recebida em dados/impressoes/
  teste.ps)". Provado 2× no código empacotado (prova 22 mostra o
  log com o texto da página; a prova "payload idêntico" do agente
  original, prova 09, só funcionou porque o ouvinte nc DELE,
  manual, ganhou a porta).
- **CORREÇÃO aplicada NA ÁRVORE** (`comp-servicos/opt/propria/
  sistema/impressoras.sh`): `>>"$LOG"` → `2>>"$LOG"` + comentário.
  Verificada no guest com o arquivo corrigido: `impressoras.sh
  teste Teste` → "concluido: Teste-7" e **teste.ps = 234 bytes,
  `cmp` idêntico ao /usr/share/cups/data/testprint** (prova 25).
  ⚠️ **O tarball servicos-9.4.16.tar.gz (e o staging
  github-ota/v24) ainda contêm a linha defeituosa** — árvore ≠
  pacote por este único arquivo até a conversa principal decidir o
  reempacotamento.
- Parcial: das 2 filas criadas pelo agente (Teste file:// +
  TesteRede socket://), só **uma** sobreviveu ao reboot (filas=1),
  embora o adicionar chame salvar_filas — a persistência de filas
  perdeu uma; causa não investigada até a raiz.

### (e) Gerenciador de Dispositivos — ✅ PROVADO

App "Dispositivos" no menu (desktop final): lista PCI com
driver/SEM DRIVER por dispositivo (Ponte 8086:1237 e 8086:7000 SEM
DRIVER; ata_piix, uhci_hcd, piix4_smbus, virtio-pci VGA,
snd_hda_intel, e1000 com driver), seção USB, e rodapé com o estado
do CUPS ("filas=1 status=ok" no conjunto final). Provas 10, 20.

## 4. Correções feitas pela recuperação (só na árvore)

1. `comp-servicos/opt/propria/sistema/impressoras.sh` linha 190 —
   redireção do ouvinte nc (item d). **Nenhuma versão nova foi
   criada e nada foi reempacotado**; a decisão é da conversa
   principal.
2. Nenhuma outra árvore foi alterada. O contador da gravação
   (item a) foi só REGISTRADO, não corrigido (precisa de ciclo
   próprio de reteste).

Operações de fixture (não são produto): o repo do rig passou a
servir a v24 (estava na v22) para completar a caminhada do guest;
o impressoras.sh corrigido foi copiado para dentro do guest de
aceite para a re-prova. O guest de aceite usou a senha de fixture
`teste120`; o usuário de fixture `aluno` tem senha `aluno123`.

## 5. Estado final do rig

- Guest `a120` **desligado** ao concluir; discos de teste
  `a120.qcow2` e o restante `a119.qcow2` **apagados** de
  `~/propria-aceite/discos/`; screenshots de rascunho do host
  removidos (tudo preservado em `aceite/brutas/` e `aceite/provas/`).
- O repo do rig (`~/propria-aceite/repo/`) ficou servindo a **v24**
  (manifesto + links de caminhada 22–24), como o `build100/repo`.
- **GitHub INTOCADO**: a Release pública continua na v18. A cascata
  v19–v24 existe só localmente (build120/ + github-ota/v19..v24/).
  ⚠️ Atenção à numeração: a build119 deixou um candidato "v19"
  diferente (servicos 9.4.12, conserto do pgrep) — antes de
  publicar qualquer coisa, a conversa principal precisa reconciliar
  os números.

## 6. Pendências para a conversa principal / dono

1. Reempacotar o servicos com a correção do impressoras.sh (nova
   versão de componente ou 9.4.16 refeita) e decidir o destino da
   cascata v19–v24 (publicar em cadeia a partir da v18, ou fundir).
2. Tarefas: aprovar o processamento do repositório
   tarefas_de_matematica para empacotar o conteúdo real.
3. Contador da gravação de tela (limite de temporizadores).
4. Persistência de filas do CUPS (uma fila perdida no reboot).
