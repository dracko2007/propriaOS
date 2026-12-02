# Propria OS — Etapa 3: Motor 9.3 (imagem) + apps próprios — notas

## Versões publicadas (repositório cumulativo em build92/repo/, manifesto assinado Ed25519)
- motor 9.2 → **9.3** (primitiva `imagem()`)
- apps 9.0.1 → **9.1** (4 apps novos: fotos, arquivos, vpn, compartilhar)
- desktop 9.0 → **9.1** (menu com os apps novos + indicador de dispositivos)
- servicos **9.0.1** e shell **9.0.2** republicados da Etapa 2 (cumulativo)
- Nada de imagem nova; máquina de aceite = 9.0 pristine (combinada-teste).

## (a) Motor 9.3
- `imagem(janela, caminho, x, y, largura, altura[, funcao])`: decodifica
  PNG (libpng) e JPEG (libjpeg-turbo) pela assinatura do arquivo, escala
  (vizinho mais próximo) para a caixa e desenha via XImage/XPutImage,
  com redesenho no Expose. Decodifica uma vez, na criação.
- Extensão documentada ao spec: o 7º argumento opcional é um retorno de
  chamada de clique que recebe o caminho — é o que permite clicar numa
  miniatura do Fotos (o spec (a) não previa clique; sem ele o item (b)
  era impossível). Sem o 7º argumento, é só desenho.
- Erros (arquivo inexistente, formato inválido, caminho fora da base —
  mesmo confinamento de carregar/salvar) = erro Propria capturável por
  tentar/erro. PNG com alfa: canal descartado. Limite 20000×20000 px.
- Disciplina de memória: buffers de pixels são malloc/free de verdade;
  o buffer decodificado é liberado após a escala em todos os caminhos;
  o buffer escalado é do XImage e sai por XDestroyImage no
  gui_destruir. Strings seguem str_alloc/valor_decref como antes.
- Host: libjpeg-turbo8-dev instalado via apt (libpng-dev já havia).
  Chroot Alpine (build89/root89): libpng-dev + libjpeg-turbo-dev via
  apk.static --allow-untrusted (repositório 3.21).
- **Nenhuma biblioteca extra no componente motor**: a imagem 9.0 já
  contém libpng16.so.16 (1.6.59), libjpeg.so.8 (8.3.2) e libz.so.1
  (vieram no fechamento do Firefox/gdk-pixbuf) — mesmas versões do
  chroot de build. O binário musl linka ssl/crypto/X11/png/jpeg, tudo
  já presente no guest (provado no aceite: --versao e apps rodando).
- Testes: ./testar 11/11; gui/gui2/gui3 PASSOU (normal + ASan/UBSan);
  NOVO testar-gui4.sh PASSOU nos dois binários — captura
  testes/gui-v9/tela4.png LIDA: PNG de 4 quadrantes (vermelho/verde/
  azul/amarelo) e JPEG de 2 metades (magenta/ciano) nas posições
  certas, escalados; erros capturáveis conferidos por marcadores.
- Backup do motor 9.2: motor-c/propria-9.2.c.bak. GUI.md e ROADMAP.md
  atualizados (primitiva na tabela, limites, seção v9.3).

## (b) Apps (linguagem-propria/apps/, sincronizados no componente apps
## e em overlay/opt/propria/apps/)
- fotos.propria: grade 4×3 (máx. 12, com aviso de quantos faltam —
  sem rolagem nesta versão), miniaturas via imagem() com clique que
  abre a foto grande (900×640); ignora o que não é .png/.jpg/.jpeg.
- arquivos.propria: navega a partir de dados/ (pastas primeiro com
  [pasta], ".." volta, nunca sai de dados/); visualizador simples:
  imagem via imagem(), texto com as primeiras 22 linhas (cortadas em
  92 caracteres), resto = "sem visualização". Sem edição/exclusão.
  Janela recriada a cada navegação (fechar + mostrar de novo).
- vpn.propria: estado real de `tailscale status`/`tailscale ip -4`
  (conectado exige IP + status não-deslogado — só o texto do status
  engana entre versões do tailscale), Conectar destacado gravando
  dados/.config/tailscale-login.txt (URL de login aparece na tela),
  Desconectar, lista de aparelhos (nome - IP por linha do status).
- compartilhar.propria: frente de estado/links (explícito no arquivo
  e na tela): acesso externo é via Tailscale; endereços DENTRO da VPN:
  painel http://<ip>:8082, torrent http://<ip>:8080, mídia
  https://<ip>:8443 (portas pós-Etapa 2 conferidas) + lista de
  dados/midia.
- Teste no host (Xvfb, fixture em /tmp/appteste): os 4 abriram,
  desenharam e encerraram pelo Fechar; capturas lidas (build92/
  host-*.png): Fotos com as 2 miniaturas certas e nomes; Arquivos
  com [pasta] midia/pasta1 antes de leia-me.txt; Compartilhar com a
  lista da mídia e o aviso de VPN desconectada.

## (c) Sessão (componente desktop 9.1)
- Menu Iniciar: Terminal, Firefox, **Arquivos**, **Fotos e Vídeos**,
  **VPN**, **Compartilhar**, Torrent, Painel do NAS, Monitor,
  **Gestor de arquivos**. Decisão: "Arquivos" passou a lançar o app
  próprio (apps/arquivos.propria), como o enunciado da etapa agrupa
  os 4 itens lançando apps/*.propria; o PCManFM continua no menu
  como "Gestor de arquivos" (nada se perdeu). Menu cresceu para
  220×204 em (0, 556).
- Barra: indicador de dispositivos à direita do "NAS pronto" e antes
  do relógio — "Disp: N" (nº de linhas do `tailscale status`) relido
  a cada ~15 s pelo temporizador de 1 s; desconectado = "VPN off"
  (escolha documentada no cabeçalho do arquivo).
- Fonte da sessão: overlay/opt/propria/apps/desktop_sessao.propria
  (não há cópia em linguagem-propria/apps — a fonte sempre viveu no
  overlay; a cópia do componente foi sincronizada dela).

## (d) Aceite — testar_ota92.py: **27/27** (logs/ota92.log,
## logs/resultado-ota92.txt)
- Boot 1 (9.0 pristine): hook de senha; fixture foto-exemplo.png
  plantada em dados/midia via HTTP; `atualizar` com assinatura
  verificada baixou os 5: motor 9.2→9.3, apps 9.0→9.1, desktop
  9.0→9.1, servicos 9.0→9.0.1, shell 9.0.1→9.0.2.
- Boot 2: ota.log com 5 "componente aplicado"; versao.txt ativos
  conferidos; `./propria-c --versao` (sombreado) = "Propria 9.3
  (motor nativo em C)"; shell responde versao/ajuda/discos;
  regressão Etapa 2 barata: login do painel ok e /api/resources
  sem .config.
- Sessão (apps lançados com DISPLAY=:0 do console root):
  - vt7-fotos92.png LIDO: app Fotos aberto na sessão mostrando a
    miniatura da foto-exemplo.png (4 quadrantes nítidos), o nome
    sob a miniatura e "1 foto(s). Clique numa miniatura...".
  - vt7-vpn92.png LIDO: app VPN mostrando o estado verdadeiro do
    sandbox — "Estado: DESCONECTADO / Detalhe: Logged out.",
    botões Conectar/Desconectar/Atualizar e lista de aparelhos
    vazia.
  - O indicador de dispositivos aparece na barra nos dois dumps:
    "VPN off" à esquerda do relógio (29/11/2026 + hora andando).

## Observação honesta (não é regressão do código novo)
- Nos screendumps com um app PropriaGUI aberto, a barra aparece
  encaixada na borda SUPERIOR e a janela do app logo abaixo dela
  (sem app aberto, a barra fica no rodapé, como na Etapa 1). É o
  IceWM rearranjando janelas da classe PropriaGUI (winoptions as
  trata como Dock desde a 8.9) quando um segundo "dock" (a janela
  do app) aparece — os ícones do PCManFM não se movem. Fica como
  item conhecido para a etapa de Propria UX (tema/winoptions).
