# Estudos Shougakkou

App de estudos (Matemática, Kokugo, Português, Inglês e Português Avançado) em TypeScript puro + esbuild.
Funciona como site/PWA (instalável, offline) e, opcionalmente, com um servidor local (voz e IA).

- **Site:** https://tarefas-de-matematica.vercel.app — todo `git push` em `master` publica.
- **Método e currículo:** [METODO_DE_ESTUDO.md](METODO_DE_ESTUDO.md) · **Lista de melhorias:** [MELHORIAS.md](MELHORIAS.md)

## Comandos

| Comando | O que faz |
|---|---|
| `npm install` | instala as dependências de desenvolvimento |
| `npm run build` | gera `app.js` (não é versionado) |
| `npm run build:site` | gera `dist-site/` com só o que vai para a Vercel |
| `npm test` | 89+ testes (conteúdo, regras, fusão de progresso) |
| `npm run typecheck` | `tsc --strict` |
| `node server.js` | servidor local opcional: app em `:8931`, API/voz/IA em `:9000` (precisa de `.env` com `GEMINI_API_KEY` só para o chat de inglês) |

## Estrutura

- `src/app.ts` — ponto de entrada: carrega os módulos, define o estado inicial (`initState`) e abre a tela.
  Estado compartilhado em `src/state.ts` (objeto `S`) e tipos em `src/types.ts`. Um módulo por área:
  `storage` (perfis/progresso no navegador), `sync` (servidor local e nuvem), `rules` (XP, revisão espaçada, fila inteligente),
  `ui` (helpers, telas, barra superior), `home` (início e mapa de fases), `lesson` (fase, pergunta, resposta, resultado),
  `aula`, `youtube`, `fx`, `rest` (pausas), `mic`, `converse`, `dash`, `anzan`, `professor` (Professor Virtual),
  `profiles` (PIN e perfis), `parent` (painel dos pais), `focuscam`, `misc` (PWA, backup, kanji), `audio`.
  Cada módulo liga os seus botões ao ser carregado; módulos que se importam em ciclo só usam funções em tempo de execução.
- `src/gen.ts` — matérias, fases, voz; `src/core.ts` — tipos e gerador de questões; `src/subjects/*` — conteúdo.
- `src/professor*.ts`, `src/bank*.ts` — Professor Virtual (banco determinístico + IA local opcional).
- `src/cloud.ts`, `src/merge.ts` — sincronização entre aparelhos (Firestore, "código da família").
- `firebase/` — regras do Firestore; `firebase.json`/`.firebaserc` — projeto `estudos-shougakkou-5779`.

## Publicar

`git push origin master` → Vercel roda `npm run build:site` e serve `dist-site/` (com CSP e demais cabeçalhos em `vercel.json`).
Regras do Firestore: `npx firebase-tools deploy --only firestore`.

## Dados e privacidade

O progresso fica no navegador de cada aparelho (`localStorage`) e, se a família ativar, também no Firestore sob um código
aleatório de 32 caracteres. `data/` e `.env` nunca vão para o git (nem para o site).
