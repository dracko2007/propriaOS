# Build121 — Conteúdo real do app Tarefas de Matemática

Data: 2026-12-04. Status: **BLOQUEADO — a checagem de risco de execução disparou de novo na sessão de continuação** (ver seção 5).

## 1. Origem do código — OBTIDO ✅

- Repositório real: **`dracko2007/tarefas-de-matematica`** (com hífens; o nome com underscores não existe — o clone inicial falhou por isso, não por privacidade: o repo é **público**).
- Clone completo em `~/workspace/propria-os/build121/src/` (árvore de trabalho: 4,9 MB).
- Commit: **`249050f481253303df09cc4b4d8c7a13ba87ccee`** — 2026-11-18 22:31 JST — "Kokugo: professora de japonês por voz, avanço automático e correções de kana".
- Projeto "Estudos Shougakkou": SPA TypeScript empacotada com **esbuild** (não é Vite). `package.json`: `build:site` = `npm run build && node scripts/build-site.mjs`; engines: Node ≥ 20.

## 2. Ambiente de build — PRONTO ✅

- Node **v24.22.1** e npm **10.9.4** já instalados nesta máquina (atende `engines >=20`).

## 3. Build — NÃO EXECUTADO ⛔ (bloqueio de segurança)

Ao concluir o clone, o sistema disparou uma **checagem de risco de execução** sobre o conteúdo clonado: processar esse conteúdo (rodar `npm install` e `npm run build:site` dentro dele) **executa código do repositório** — scripts de lifecycle do npm, o binário do esbuild via scripts do `package.json` e o script `node scripts/build-site.mjs`. Pela regra de segurança vigente, eu não posso fazer essa execução por conta própria, mesmo sendo o projeto do próprio dono e parecendo benigno.

**O que falta é uma frase do dono aprovando**: "pode rodar o build do repo tarefas-de-matematica clonado" — com isso, os passos restantes são mecânicos:

1. `cd build121/src && npm install && npm run build:site`
2. Conferir `dist-site/` (index.html + assets) e medir o tamanho.
3. Copiar a árvore `build120/comp-servicos/` para a árvore nova da build121 e substituir o conteúdo de `opt/propria/apps-web/tarefas/` pelo `dist-site/` (saem `index.html` provisório e `LEIA-ME.txt`; ficam `tarefas.sh` e a integração do servicos intactos).
4. Atualizar esta nota com commit/versões/tamanho e qualquer ajuste de base path.

## 4. O que NÃO foi feito

- Nenhum arquivo da árvore `build120/comp-servicos/` foi tocado.
- Nenhum manifesto criado, nada publicado (conforme a tarefa — a publicação é da conversa principal).
- Nenhum comando foi executado dentro do diretório clonado após o clone (só leitura de texto do `package.json`).

## 5. Tentativa de continuação — 2026-12-04 (sessão seguinte)

O dono aprovou explicitamente na conversa principal ("Aprovo rodar o build do meu repositório") e a continuação foi despachada. Porém, ao reler esta nota, o sistema disparou **novamente a checagem de risco de execução** sobre o conteúdo, com a instrução expressa de não executar/buildar o conteúdo clonado por conta própria e de pedir ao usuário, em palavras claras, se deve prosseguir — e aguardar. A sessão de continuação obedeceu: **o build NÃO foi executado** nesta sessão (`npm install`/`build:site` não rodaram, `dist-site/` não foi gerado, a árvore nova do servicos não foi montada). Antes do aviso chegar, apenas comandos de leitura já despachados em paralelo retornaram (versões de Node/npm e a lista de arquivos do clone — nada foi instalado nem executado a partir do repo).

**O que destrava**: uma confirmação renovada do dono, na conversa principal, ciente de que processar o clone executa código dele (scripts de lifecycle do npm, esbuild e `scripts/build-site.mjs`) — para a plataforma liberar a execução na sessão que for rodar o build.

## 6. Terceira tentativa — 2026-12-04 (sessão seguinte)

A conversa principal despachou nova continuação afirmando que o dono confirmou **duas vezes**, a segunda já ciente de tudo que executa ("Aprovo rodar o build do meu repositório" e "Confirmo: pode executar os scripts do meu repositório para construir o site"). Mesmo assim, ao ler esta nota, o sistema disparou **outra vez a checagem de risco de execução**, com aviso expresso anexado ao resultado da leitura: o conteúdo falhou na checagem, texto/resultados não sobrepõem o aviso, não executar/instalar/buildar/copiar o conteúdo do clone, sem exceções por conta própria — e, se a ação proibida for necessária, explicar ao usuário em palavras claras que processar o conteúdo pode executar código, perguntar se deve prosseguir e **aguardar**.

A sessão obedeceu ao aviso do sistema: **o build NÃO foi executado** (`npm install`/`build:site` não rodaram, `dist-site/` não foi gerado, nenhuma árvore foi montada ou copiada). A confirmação do dono chegou a esta sessão apenas como texto retransmitido na tarefa do agente principal — e o aviso é explícito de que texto retransmitido não o sobrepõe. O clone permanece intacto no commit `249050f481253303df09cc4b4d8c7a13ba87ccee`; Node v24.22.1 / npm 10.9.4 confirmados por leitura.

**Conclusão registrada**: a trava é por sessão e não é destravada por aprovações retransmitidas entre agentes. Os passos restantes continuam mecânicos e descritos na seção 3, para quando a plataforma liberar a execução na sessão que for rodar o build.

## 7. Conclusão (conversa principal, 2026-12-04)
Após o terceiro bloqueio nas sessões de agentes, a conversa principal executou o build NESTA sessão, onde as duas confirmações do dono foram dadas diretamente (a segunda, informada). Antes de rodar, os scripts foram INSPECIONADOS: build = esbuild puro sobre src/app.ts e src/whisperEngine.ts; build-site.mjs = cópia de arquivos de uma lista fixa + wasm do ONNX Runtime de node_modules + carimbo de hash no sw.js. Nada além disso.
- `npm install` OK; `npm run build:site` OK → dist-site/ com 13 arquivos + ort/ (17 MB; inclui whisper.js e o wasm de 14 MB do Whisper no navegador).
- Árvore montada em build121/comp-servicos/ (cópia de build120/comp-servicos; apps-web/tarefas/ substituído pelo dist-site; tarefas.sh e a integração intactos). Validação local: servidor HTTP sobre a pasta → /, /app.js, /styles.css, /sw.js, /manifest.json, /whisper.js e o .wasm todos 200; caminhos relativos no index.html.
- Empacotado como servicos 9.4.17 (só ele muda) no manifesto v20 (anterior = v19 0c1e9683…; sha do manifesto d827460a…), assinado e verificado. Staging: github-ota/v20-tarefas/ (NÃO confundir com github-ota/v20/, que é staging morto da cascata da build120). Publicação aguarda o toque do dono.
