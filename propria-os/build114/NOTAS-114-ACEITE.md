# NOTAS-114-ACEITE — Aceite em guest da v12 (build114)

Data: 2026-12-03 (JST). Executor: subagente de aceite (VM QEMU, uma por vez).
Escopo: provas 1–4 do aceite da v12 antes do upload ao GitHub, mesmo padrão
das builds 111/113. Repo local somente leitura; GitHub/Drive não tocados.

## Veredito resumido

| Prova | Resultado |
|---|---|
| 1. Instalação fresca → v11 → oferta/aplicação da v12 | **PASSOU** (registro apps 9.3.7 + desktop 9.4.4, boots-falhos=0, cadeia íntegra) |
| 2. Menu com "Atualizador" + ícone; app abre pelo menu | **PASSOU** (screenshots lidos) |
| 3. "Verificar Agora" no app + detalhe de componente | **PARCIAL — defeito real encontrado** (ver §3: o worker do app nunca é criado; `salvar()` do motor 9.6 descarta escrita em /tmp silenciosamente). Detalhe de componente **PASSOU** |
| 4. Sanidade pós-v12 (shell `atualizar`, desktop) | **PASSOU** |

## 1. Caminho completo de atualização — PASSOU

- Instalação fresca a partir da imagem 9.1.2 (atalho das builds 111–113),
  disco de teste de 16 GiB, senha `senhaTeste114`, instalador em modo batch:
  `INSTALOU_RC=0`, status `CONCLUIDO: Propria OS instalado em sdb`,
  `aplicar-senha: concluido (modo alvo)`. (prova: `aceite/provas/inst-andando2.png`)
- Boot do sistema instalado → repo local apontado em
  `dados/.config/atualizar.conf` (`http://10.0.2.2:8899`, vista da v11) →
  `atualizar` pelo caminho assinado: "Assinatura do manifesto verificada",
  "Corrente de manifestos: este manifesto ancora o historico local",
  5 componentes baixados (apps 9.3.2→9.3.6, desktop 9.3.0→9.4.2,
  motor 9.5→9.6, servicos 9.4.1→9.4.8, shell 9.5.3→9.5.8),
  "sera aplicada no proximo boot"; pendentes com os 5 tarballs +
  pendentes.json. (prova: `aceite/provas/v11-at2.png`)
- Boot seguinte aplica a v11. Registro vivo conferido em
  `dados/.sistema/componentes`: motor=9.6, shell=9.5.8, desktop=9.4.2,
  servicos=9.4.8, apps=9.3.6; `boots-falhos=0`; manifesto ancorado
  `11.json` sha256 `d88666f90f…`. (provas: `v11b-reg2.png`, `v11b-reg3.png`)
- Com o servidor servindo a v12, o boot seguinte mostrou o pop-up do desktop
  (screenshot lido): **"Atualização disponível / Nova versão do sistema: 12 /
  apps: 9.3.6 -> 9.3.7; desktop: 9.4.2 -> 9.4.4 / Baixar agora? A instalação
  acontece no próximo boot."** Clique em **Sim** → diálogo "Atualização
  baixada - será aplicada no próximo boot." → pendentes apenas com
  `apps-9.3.7.tar.gz`, `desktop-9.4.4.tar.gz` e pendentes.json coerente.
  (provas: `v12-pop1.png`, `v12-possim.png`, `v12-pend.png`)
- Boot seguinte aplica a v12. **Registro vivo final: motor=9.6, shell=9.5.8,
  desktop=9.4.4, servicos=9.4.8, apps=9.3.7; `boots-falhos=0`.**
  Manifestos ancorados em `dados/.sistema/manifestos/`:
  `11.json` sha256 `d88666f90fb3f595fc0cb22526d4ba607ed9e6586516b65a7d9aa48c6a4f9223` e
  `12.json` sha256 `31b93e5e0862efff9c7df7de289f04c1024266381025b40a8709336dd19bac2`
  (= hash publicado da v12; anterior da v12 = hash da v11 → cadeia íntegra).
  (provas: `v12b-reg.png`, `v12b-reg2.png`, `v12b-ver2.png`)

Nota de proveniência: durante este aceite, o repo local `build100/repo`
avançou para a v13 pela cadeia do agente principal. A oferta da v12 foi
então servida de uma vista preservada do aceite
(`aceite/repo-v12/`: `manifesto-v12.json` + `.sig` da build114, sha256
conferido `31b93e5e…`, tarballs do próprio repo) — o pacote testado é
byte-idêntico ao publicado pela build114.

## 2. Menu e abertura do app — PASSOU

- Menu Iniciar do desktop 9.4.4 (screenshot lido, `v12b-menu.png`): item
  **"Atualizador"** presente na coluna esquerda, com o ícone do dono
  (quadrado azul com setas circulares brancas), abaixo de "Instalar o
  Propria OS"; menu cresceu como descrito nas NOTAS-114.
- Clique no item abre o app (screenshot lido, `v12b-app.png`): tema oceano,
  campo "Repositorio OTA:" preenchido com a URL do repo local lida de
  `atualizar.conf`, botão "Salvar Repo", linha de estado
  **"Estado OTA: Sistema estavel | boots-falhos: 0 | Assinatura: Ed25519"**,
  lista com os 5 componentes e versões ativas corretas à direita
  (motor 9.6, shell 9.5.8, desktop 9.4.4, servicos 9.4.8, apps 9.3.7, todos
  "[atual]"), botões Verificar Agora / Baixar e Preparar / Reiniciar p/
  Aplicar / Auditar CVEs / Historico / Log / Rollback / Fechar,
  "Progresso: Pronto."

## 3. Dentro do app — PARCIAL (defeito real, causa raiz identificada)

- Clique em **"Verificar Agora"** com o repositório no repo local: o app
  mostra "Iniciando tarefa (verificar)..." e **nunca conclui** (observado
  por >5 min; `aceite/provas/v12b-verificar*.png`). O arquivo de status
  `/tmp/ota-ui-status.txt` fica com 0 bytes (só truncado) e nenhum manifesto
  é baixado pelo worker.
- **Causa raiz (provada no guest):** o app monta um worker Python e o grava
  com o builtin `salvar()` do motor em `/tmp/ota-ui-worker.py`. No motor 9.6
  do sistema real, **`salvar()` para caminhos em /tmp não escreve nada —
  silenciosamente, sem erro**. Evidências:
  - `/tmp/ota-ui-worker.py` inexistente após o clique; `find /` não o acha
    em lugar nenhum; rodá-lo manualmente dá `[Errno 2] No such file`.
  - Teste isolado via `propria-c`: `salvar("/tmp/x1.txt","A")` → arquivo
    inexistente; `salvar("/opt/propria/x2.txt","B")`,
    `salvar("/opt/propria/dados/x3.txt","C")` e `salvar("x4.txt","D")`
    (relativo) → todos gravados; o programa termina sem erro ("fim").
    (provas: `v12b-salvar.png`, `v12b-salvar2.png`, `v12b-worker.png`,
    `v12b-find2.png`)
  - O lançamento do worker (`python3 /tmp/ota-ui-worker.py ... >/dev/null
    2>&1 &`) engole o erro; o status nunca é escrito; a UI fica esperando
    para sempre com `tarefa_ativa` preso. O mesmo caminho (`iniciar_worker`)
    serve ao **"Baixar e Preparar"**, que fica igualmente bloqueado.
  - O que funciona no app: salvar o repositório (caminho em
    `dados/.config`, fora de /tmp — conf regravada corretamente às 02:34),
    leitura de estado/versões, lista e detalhe.
- **Detalhe de componente — PASSOU:** clique na linha "shell" destaca a
  linha e mostra **"Detalhe [shell]: ativo=9.5.8 | rollback=sim (9.5.3) |
  sem manifesto carregado"** (prova: `v12b-detalhe.png`). Os campos de repo
  do detalhe ficam "-" porque o manifesto nunca é carregado — consequência
  direta do defeito acima, não um segundo defeito.
- Correção sugerida (NÃO aplicada — aceite é só leitura): gravar o worker
  sob `/opt/propria/dados/.sistema/tmp-ota/` (ou via `executar_cmd`), e/ou o
  motor passar a sinalizar erro quando `salvar()` não escreve. Candidata a
  apps 9.3.8. As provas Xvfb da build114 não clicaram "Verificar Agora" até
  o fim no sistema real — por isso o defeito só aparece neste aceite.

## 4. Sanidade pós-v12 — PASSOU

- `atualizar verificar` do shell (via `propria-c`, repo ainda na v12):
  **RC=0, "Verificacao: sistema atualizado, nada de novo."** — sem abortar,
  sem acusar elo quebrado. (prova: `v12b-ver2.png`)
- Desktop responsivo na sessão atualizada: menu abre (com o item novo),
  bandeja completa (VPN off, Wi-Fi (cabo), Som, Normal, relógio com data),
  app antigo **Terminal** aberto e usado durante todas as verificações, e o
  próprio Atualizador abriu e fechou limpo pelo botão Fechar.
  (prova: `v12b-final.png`)

## Método e incidentes de bastidor (transparência)

- Não existe "MODO TESTE" nesta linhagem (`sair` reinicia o shell — achado
  das builds 111/113 confirmado): todo o trabalho em guest foi pelo Terminal
  gráfico (xterm root, `setxkbmap us`) e pelo shell serial real.
- Incidente próprio do aceite: na primeira tentativa de gravar
  `atualizar.conf`, o `setxkbmap us` foi digitado na MESMA linha do
  `printf`, antes de o layout mudar — o arquivo saiu com bytes trocados
  (36 B em vez de 33 B; diagnosticado com `od -c`) e o shell respondeu
  "Nenhum repositorio configurado". Corrigido regravando com o layout já
  ativo; `od -c` final confere byte a byte. Sem relação com o produto.
- Artefatos: `~/workspace/propria-os/build114/aceite/` (scripts próprios
  `guest114.py`/`drv114.py`, logs `saida-*.log`, 38 screenshots em
  `provas/`). Discos de teste (`disco-s.img`, `live912.img`) apagados ao
  encerrar. Nenhuma VM ficou rodando.
