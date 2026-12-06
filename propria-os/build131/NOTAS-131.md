# BUILD131 — v28.5 (staging, NÃO publicada)

Rodada de correção dupla sobre a v28 publicada. Staging em
`github-ota/v28.5/` pronto para a conversa principal verificar e
publicar pelo fluxo contínuo do dono.

## Versões finais

| Componente | Versão | Origem |
|---|---|---|
| motor | 9.14 | byte-exato da v28 |
| shell | 9.5.11 | byte-exato da v28 |
| desktop | **9.4.24** | novo (Frente A + 2 correções do aceite) |
| servicos | **9.4.29** | novo (Frente B) |
| apps | **9.3.27** | novo (Frente B + encurtamento do aviso) |

**Manifesto v28.5 sha256 (FINAL):
`ebdfdb90dd069a65c655d903d1652b0cf3d51685461b8ea85480840f7f0af512`**
(versao 28.5, anterior = v28 `eec8025e…`; walk link
manifesto-28.json/.sig byte-exato do staging v28; assinatura
verificada com a chave pública a cada emissão.)

Tarballs: desktop-9.4.24 `4f82af96…` (86.820 B), apps-9.3.27
`9688ff52…` (113.054 B), servicos-9.4.29 `1f57b7f6…`
(372.288.133 B). Empacotadores: `empacotar-v28.5.py` (emissão
inicial), `empacotar-v28.5b.py` (fixture 47), `empacotar-v28.5c.py`
(fixture 48/final).

## FRENTE A — Luna fiel ao preview do dono

Referência: `tema-luna-dono/propriaOS-xp-luna/preview/preview_desktop_xp.png`.
Tudo no `desktop_sessao.propria` (modo Luna) + `interface-aplicar.sh`;
o modo Propria UX não foi tocado.

**Aceite no guest (fixture 48 = código final), item a item:**

1. **Boot em Luna com os 3 ícones XP + Bliss** — PROVADO
   (b131-61): Lixeira, Meu Computador, Meus Documentos; os 8
   clássicos ficam guardados intactos em
   `~/.local/share/propria/icones-classicos/` (b131-55). Ordem dos
   ícones é alfabética do PCManFM (Lixeira primeiro), diferente da
   ordem do preview — é o gerenciador de arquivos quem ordena.
2. **Menu Iniciar igual ao preview** — PROVADO (b131-72, foto-chave):
   cabeçalho em gradiente azul com foto do usuário + "Propria OS" /
   "Propria UX • Sessão Luna"; coluna esquerda branca (Navegador,
   Bloco de Notas, Calculadora, Terminal, Explorador de Arquivos,
   Fotos e Vídeos, Painel do NAS, Central de apps) com "Todos os
   programas ▸" no pé; coluna direita azul-clara (Meus Documentos,
   Meu Computador, Painel de Controle, VPN, Compartilhar, Monitor,
   Saúde, Executar... — "Instalar o Propria OS" só aparece em
   sistema não instalado); rodapé [Fazer logoff] laranja →
   tela de login (b131-76) e [Desligar o computador] vermelho →
   painel Energia e sessão real (b131-75).
3. **Janela de app com moldura Luna** — PROVADO (b131-73): Bloco de
   Notas aberto do menu, barra de título azul Luna, X vermelho,
   slot com o nome na barra.
4. **Barra Luna completa** — PROVADO: gradiente azul, Iniciar verde
   com bandeira, botão [Janelas] funcional (painel lista e levanta a
   janela, b131-74), slots das janelas, bandeja (wifi/som/USB/escudo
   no guest; brilho e bateria aparecem onde há hardware) e **relógio
   empilhado** (hora sobre data). Clique no relógio abre o popup
   **Data e Hora** igual ao preview (b131-69): cartão branco "Agora:
   DD/MM/AAAA HH:MM" + "Sistema: up HH:MM, load X,XX", botões
   [Segundos] [Data] azuis, [Mais...] verde, [Fechar] vermelho —
   [Segundos] tira os segundos do relógio na hora e persiste
   (b131-70). Clique na bandeja abre o quick-settings da v26 com a
   faixa em gradiente Luna (b131-71), conteúdo intacto.
5. **Volta ao Propria UX sem regressão** — PROVADO (b131-79): os 8
   ícones clássicos restaurados da guarda, barra/menu UX idênticos,
   papel de parede UX de volta. Guest deixado em UX ao fim do aceite.

**Ícones da área de trabalho (destinos reais, todos provados):**
Meus Documentos → PCManFM em `/opt/propria/dados/documentos`
(b131-43); Meu Computador → PCManFM em `/opt/propria` — o mesmo
destino do item do menu (b131-66); Lixeira → PCManFM na pasta real
`~/.local/share/Trash/files`, criada pelo script (b131-68).

### Defeitos achados NO aceite e corrigidos na própria rodada

1. **CRASH ao abrir o menu Luna (desktop 9.4.22 → 9.4.23):** a
   sessão gráfica caía com `linha 2801: chave nao encontrada:
   pc:documentos` — o loop de desenho da coluna direita buscava
   `icone_de["pc:documentos"]` antes do desvio que trata essa chave
   especial. O fluxo de crash da build126 funcionou ponta a ponta
   (pacote `2026-12-06_005701-sessao-grafica` + alerta, b131-46/53/54).
   Corrigido (guarda antes da busca) e re-provado: o menu abre.
2. **Ícones Meu Computador/Lixeira mortos (→ 9.4.23):** as URIs
   `computer:///` e `trash:///` do PCManFM não funcionam nesta
   imagem ("Operation not supported", sem gvfs — b131-41/45).
   Substituídas pelos destinos reais acima.
3. **Meu Computador inconsistente (→ 9.4.24):** o ícone abria o app
   `arquivos.propria` e o item do menu abria o PCManFM em
   `/opt/propria`; o ícone passou a abrir o mesmo destino do menu.

## FRENTE B — honestidade da IA

Achados de `build130/aceite/PROVA-TETRIS-8B.md`: com o servidor
morto, o `ia` ecoava o trecho recuperado + "Fontes:" disfarçado de
resposta do modelo. Correções no `ia.py` (servicos 9.4.29) e no
`ia_conversa.propria` (apps 9.3.27):

1. **Fallback rotulado:** servidor indisponível → a resposta sai com
   o rótulo "O modelo está indisponível agora. Trecho mais relevante
   das suas notas/documentos:", SEM linha de "Fontes:", e grava o
   marcador `resposta-fallback.txt`, que faz o app mostrar o aviso
   de que o modelo não subiu e tratar o balão como trecho, não
   geração. Vale para os três caminhos de queda (sem-modelo, exceção
   no meio da geração, servidor que não sobe).
2. **Detecção de eco:** resposta ≥90% semelhante a um trecho
   enviado (ou contendo-o) é rebaixada para o fallback rotulado —
   inclusive no `ia` do shell.
3. **Aviso de cabimento no gerenciador:** parser GGUF próprio
   (cabeçalho) estima modelo + KV do contexto de 16k (q8_0) contra
   a RAM de `/proc/meminfo`; `ia.py modelos` ganha o campo
   `cabe`/`nao-cabe`, `usar` imprime `AVISO:` e o app mostra o aviso
   na tela Modelos e nos detalhes das sugestões — **avisa, nunca
   bloqueia**.

**Aceite no guest (4096 MB, vault de 10 notas, índice de 159
trechos), item a item:**

- (a) **Servidor morto (8B ativo, que não cabe):** a pergunta
  fundamentada recebe o trecho ROTULADO, sem "Fontes:" — no shell
  (log serial) e no app (b131-25), com o aviso de queda no topo.
- (b) **Servidor vivo (1.7B):** a MESMA pergunta recebe resposta
  GERADA com "Fontes: Receita do Tetris (§...)" e sem rótulo
  (b131-31 — os dois balões, o trecho rotulado e a geração, um
  sobre o outro na mesma conversa).
- (c) **Aviso do gerenciador:** no shell, `modelos` marca o 8B
  `nao-cabe` e o 1.7B/Ternary-8B `cabe` (b131-15; conta real:
  8B 5,03 GB + ~1,28 GB de KV = 6,31 GB > 4,11 GB de RAM; 1.7B
  2,83 GB < RAM). No app, o aviso aparece com o 8B selecionado
  (b131-27) e NÃO aparece com o 1.7B (b131-28).
- **Sem regressões:** memória da conversa e medidor de contexto
  vivos (445 tokens, 2,7%), Biblioteca com as 10 notas (b131-32),
  Guardar resposta presente, portão RAG intacto. Após a fixture
  final, o app (9.3.27) abre saudável com o 1.7B ativo e sem aviso
  de queda (b131-81).

**Limite honesto:** a detecção de eco foi provada em testes locais
(13/13 unitários + 7/7 de integração, com eco literal rebaixado e
síntese real preservada com fontes), mas NÃO ocorreu no guest — o
1.7B parafraseou de verdade em vez de ecoar, então não houve um
evento de eco ao vivo para rebaixar. O caminho está coberto por
teste e pelo mesmo código que serve o shell e o app.

## Estado do guest ao fim do aceite

Fixture 48 aplicada (desktop 9.4.24, apps 9.3.27, servicos
9.4.29); modo de interface de volta ao **Propria UX** (como foi
encontrado); modelo ativo da IA é o **Qwen3-1.7B** (trocado durante
o aceite da Frente B — o guest tinha o 8B ativo ao abrir a rodada);
preferência de terminal do PCManFM ajustada para `xterm` durante o
diagnóstico dos ícones (só no guest). Nenhum QEMU foi morto à força
em nenhum momento.

## Fotos-chave (em `build131/aceite/provas/`)

- **b131-72-MENU-LUNA-final.png** — O menu Iniciar Luna novo,
  idêntico ao preview do dono (cabeçalho com foto, duas colunas,
  rodapé logoff/desligar).
- b131-61-luna48-desktop.png — desktop Luna: Bliss + 3 ícones XP +
  relógio empilhado.
- b131-69-datahora.png — popup Data e Hora.
- b131-31 — par da honestidade: trecho rotulado × resposta gerada
  com fontes, na mesma conversa.
- b131-27 / b131-28 — aviso de cabimento do 8B × silêncio do 1.7B.
- b131-79-volta-ux.png — volta ao Propria UX sem regressão.
