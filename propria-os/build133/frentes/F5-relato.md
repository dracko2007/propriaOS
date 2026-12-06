# F5 — Relato (PARCIAL: Fase 1 completa + item 3 entregue; itens 1–2 aguardando portão)

- **Data:** 2026-12-06 · **Pacote alvo:** v29.5 (build133). **Nada publicado por esta frente.**
- Diagnóstico e plano completos: `build133/frentes/F5-diagnostico.md`.

## Estado dos portões (verificado nesta rodada)

| Portão | Estado |
|---|---|
| Fase 2 — itens 1/2: `build132/comp-servicos` + `build132/comp-apps` + `build132/NOTAS-132.md` | Árvores existem (servicos 9.4.30, apps 9.3.28), **`NOTAS-132.md` NÃO existe → portão FECHADO**. Nenhuma cópia/edição feita. A build132 está com o guest dela (a132) em aceite — rig não tocado pela F5 (há ainda o claim da F4 em `build133/logs/`). |
| Item 3 — desktop: `build133/frentes/F1-relato.md` existe | **ABERTO e executado** (abaixo). |

⚠️ **Divergência de árvore que a conversa principal precisa confirmar no portão** (detalhe no diagnóstico §0): a shell **não** mora em `comp-servicos` — `propria_os.propria` é o componente **shell**, cuja árvore viva é `build128/comp-shell` (9.5.11, byte-idêntica ao tarball `shell-9.5.11.tar.gz` da fixture 48 — diff vazio conferido). A Fase 2 do item 1 precisa de um `build133/comp-shell` a partir dela (bump esperado: shell **9.5.12**), além das cópias de servicos/apps previstas.

## Item 3 — ENTREGUE (desktop 9.4.25 → 9.4.26)

Árvore: `build133/comp-desktop` (sobre o trabalho da F1; o trecho de atualizações estava byte-igual ao da 9.4.24 — conferido antes de mexer). `versao.txt` = **9.4.26**.

Mudanças em `opt/propria/apps/desktop_sessao.propria`, só em `verificar_atualizacao()` + uma janelinha nova:
1. O parser passa a capturar a linha `erro=` **inteira** (`comeca_com` + `resto_depois`, helpers do próprio arquivo — o `dividir(l,"=")` antigo truncaria motivo com `=`).
2. `versao` vazia + `erro=` presente → **aviso discreto, uma vez por sessão** (flag `atualiz_erro_mostrado`): janela "Atualizações" com `Não consegui verificar atualizações:` + o motivo + `O sistema segue como está, sem mudanças.` + [Fechar]. Sem formato de oferta (nada de Sim/Não), e o arquivo de estado **não** é apagado pelo aviso.
3. `versao` preenchida mantém precedência: o pop-up de oferta é o de sempre, sem aviso de erro por cima.
4. Log da sessão: `registrar_log("atualizacao", "erro-verificacao", <motivo>)`.

### Provas do item 3 — SIMULAÇÃO LOCAL DECLARADA (nenhum guest)
O desktop real 9.4.26 rodando no motor compilado de `build133/comp-motor`, sob Xvfb em **1366×768**, com `dados/.sistema/atualizacao-disponivel.txt` plantado — mesmo método das provas `f1-sim-` da F1. **Não é prova de guest**; a prova de guest entra no aceite da F5 quando o rig liberar (roteiro no diagnóstico §5).
- `build133/aceite/provas/f5-sim-erro-verificacao.png` — estado envenenado (`versao=` vazio + `erro=historico de atualizacoes nao confere`, o arquivo real do dono): o aviso discreto **aparece** com o motivo. (Primeira versão do texto vazava da janela; encurtado e re-provado — a foto é da versão final.)
- `build133/aceite/provas/f5-sim-saudavel-popup.png` — caminho saudável (`versao=29.5`): o pop-up de oferta de sempre, intacto, sem aviso de erro.

## Itens 1 e 2 — DESENHADOS, NÃO IMPLEMENTADOS (portão fechado)

- **Item 1 (shell):** nova `reparar_historico()` — caminhada **para trás** a partir do manifesto servido assinado (a `caminhar_cadeia` existente parte do índice local, que é o que está envenenado, e é inalcançável: `atualizar`/`verificar` abortam antes, em `conferir_guardados()`), reconstruindo `manifestos/*.json` + `indice.txt` (regravação atômica, uma linha por versão, hash servido vence duplicidade — a edição corrigida da 25.5 ganha), com backup `indice.txt.pre-reparo`, sem tocar em componente nem na versão aplicada, e reconferência obrigatória antes de seguir. Ajuste companheiro: `conferir_guardados()` passa a acusar duplicidade de linha explicitamente. Desenho completo no diagnóstico §2.
- **Item 2 (apps):** o worker do Atualizador (hoje ancora com `open(...,'a').write(...)` sem conferir nada — atualizador.propria ~l. 397–399) ganha âncora disciplinada: caso direto sem duplicar, salto via caminhada em Python (assinatura+elos), e recusa com mensagem clara mandando usar o aviso/terminal quando a caminhada for impossível. Desenho completo no diagnóstico §3.

## Aceite no guest — NÃO EXECUTADO (pendente de portão + rig)
Roteiro completo no diagnóstico §5: guest limpo (ISO 9.1.3, disco novo, 1366×768) → controle saudável → envenenar (25.5 3× nas duas edições + âncora de salto 28.5) → fixture F5 → `atualizar verificar` autorrepara, índice íntegro, pop-up aparece; app sem âncora de salto nem duplicidade. **Nenhuma prova desta frente foi feita em guest até aqui** — as únicas fotos são as duas de simulação local acima, declaradas como tal.
