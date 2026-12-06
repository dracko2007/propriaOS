# F4 — Tarefas de Matemática lento dentro do OS + endpoints locais (build135)

Entrega: servidor de API local novo, `tarefas.sh` adaptado, **bundle sem
patch** (prova abaixo). Nada publicado; rig KVM/notebook não usados.

Arquivos:
- NOVO `comp-servicos/opt/propria/sistema/tarefas-api.py` (Python stdlib,
  ThreadingHTTPServer, 127.0.0.1:9000)
- EDITADO `comp-servicos/opt/propria/sistema/tarefas.sh` (sobe a API junto
  do darkhttpd; `estado` ganha `api=sim|nao`)
- `etc/local.d/40-midia.start`: **sem mudança** — o gancho já chama
  `tarefas.sh boot`, que agora levanta os dois processos.
- `apps-web/tarefas/` (app.js, index.html, sw.js): **byte-exatos**
  (app.js md5 `f0903db07dde26ae453dbd5be1e4af43`, igual ao início da frente).

---

## 1. Mapa das chamadas de rede do bundle servido

Fonte: `apps-web/tarefas/app.js` (1.159.591 B, minificado; contextos
extraídos ao redor de cada ocorrência) cruzado com as fontes legíveis em
`~/workspace/tarefas-de-matematica/implementacao/src/` (`backend.ts`,
`professorLLM.ts`, `professor.ts`, `gen.ts`, `sync.ts`, `storage.ts`,
`converse.ts`, `jpConverse.ts`), que correspondem ao bundle nesses trechos.

### 1.1 A "detecção de backend" — NÃO há sonda de rede

A auditoria antiga (B2) falava em "detecção de backend"; no bundle ela é
só uma decisão por hostname, sem bater em caminho nenhum:

```js
var kn="http://127.0.0.1:9000",
    ir=typeof location<"u"&&(location.hostname==="localhost"||location.hostname==="127.0.0.1");
function Aa(e,s){return ir?fetch(`${kn}${e}`,s):Promise.reject(new Error("backend desligado"))}
function Qd(e,s){let a=`/api/tts?lang=${encodeURIComponent(e)}&text=${encodeURIComponent(s)}`;
                 return fetch(ir?`${kn}${a}`:a)}
```

- `kn` = `API_BASE = "http://127.0.0.1:9000"` (backend.ts:5).
- `ir` = `BACKEND_ENABLED`: verdadeiro quando a página é servida de
  `localhost`/`127.0.0.1` — dentro do OS (127.0.0.1:8085) é **sempre
  verdadeiro**. Fora do OS (Vercel), `Aa` rejeita na hora, sem rede.
- Consequência: dentro do OS o app **sempre** tenta a :9000; como nada
  escutava lá, cada chamada dependia do comportamento da falha (ver §2).
- Não existe chamada a `/api/health` no bundle (0 ocorrências) — a rota
  existe no server.js de referência e foi servida localmente por paridade.

### 1.2 Tabela de chamadas (todas via `Aa` → `http://127.0.0.1:9000`, exceto a relativa)

| # | Rota | Método | Payload | Resposta esperada | Timeout | Quem chama / quando |
|---|------|--------|---------|-------------------|---------|---------------------|
| 1 | `/api/professor/exercises` | POST JSON | `{studentName, grade, topicIndex, topic, level, age, count}` | `{exercises:[{prompt, answer, choices[], steps[], source}], source:"ollama"\|"empty", cached, generating, modelReady, model, lastError}` | **8000 ms** (AbortController próprio, `km(...,Dy)`, `Dy=8e3`) | `Bn` ← `fetchProfessorExercises`. **AGUARDADO** em `startProfessorBatch` antes de `beginLesson`; e no refill de fundo (a cada 25 s, `Ix=25e3`) |
| 2 | `/api/professor/status` | GET `?grade&topicIndex&level` | — | `{modelReady, model, cached, generating, queued, lastError, tokPerSec}` | 4000 ms (`Qy=4e3`) | `Tm` ← `fetchProfessorStatus`; `void` (não bloqueia) no início do lote |
| 3 | `/api/professor/prefetch` | POST JSON | `{grade, level, topicIndex?}` | (ignora o corpo; só `.catch`) | **nenhum** (fetch puro via `Aa`) | `prefetchProfessor`, ao navegar séries/tópicos; cooldown de 60 s por chave no cliente |
| 4 | `/api/tts?lang=&text=` | GET | query | áudio (blob; só usa `res.ok` + `.blob()`) | **nenhum**; 2 tentativas com pausa de 200 ms | `Qd` ← `$0`/`fetchClip` ← `He`/`speak`: chamado a **cada questão exibida** e a cada passo de explicação |
| 5 | `/api/chat` | POST JSON | `{topic, history, message}` | JSON (lê `.json()` após checar `ok`) | **nenhum** | conversa de inglês (tela própria; fora do fluxo de questões) |
| 6 | `/api/jp-chat` | POST JSON | `{topic, grade, history, message}` | idem | `AbortSignal.timeout(6e4)` = 60 s | conversa de japonês (idem) |
| 7 | `/api/progress/<id>` | GET e POST JSON | progresso do aluno (POST pode levar header `X-Allow-Reset: 1`) | GET: objeto de progresso; POST: ignora corpo | **nenhum** | sync em segundo plano (debounce; `.catch(()=>{})`) — não bloqueia a UI |
| 8 | `/api/students` | GET e POST JSON | registro de perfis | GET: `{profiles:[...]}` | **nenhum** | idem, segundo plano |
| 9 | `/api/professor` (**relativo**, origem :8085) | POST JSON | contrato da Vercel (ver §3) | `{passos:[{mostrar,falar}], resultado_final}` | 30 000 ms no cliente de referência | **NÃO está neste bundle** (0 ocorrências de `"/api/professor"`, `resposta_certa`, `8084`): o `pedirExplicacao` de `src/professorExplica.ts`/`lesson.ts` é de uma geração mais nova do app que a cópia servida. A rota local foi implementada mesmo assim (§3), por contrato do ESCOPO e paridade com a Vercel |

Trechos-chave do bundle (minificado, literais):

```js
var Dy=8e3,Qy=4e3;
async function km(e,s,a){let o=new AbortController,r=setTimeout(()=>o.abort(),a);
  try{let t=await Aa(e,{...s,signal:o.signal});if(!t.ok)return null;
      let i=await t.json();return typeof i=="object"&&i!==null?i:null}
  catch{return null}finally{clearTimeout(r)}}
async function Bn(e){let s=await km("/api/professor/exercises",
  {method:"POST",headers:{"Content-Type":"application/json"},
   body:JSON.stringify(e)},Dy); ...}
async function Tm(e,s,a){let o=await km(
  `/api/professor/status?grade=${e}&topicIndex=${s}&level=${a}`,
  {method:"GET"},Qy); ...}
// prefetch (sem timeout, fire-and-forget):
Aa("/api/professor/prefetch",{method:"POST",headers:{"Content-Type":"application/json"},
  body:JSON.stringify(i)}).catch(()=>{Ft.delete(o)})
// TTS (sem timeout, 2 tentativas, pausa de 200 ms):
async function $0(e,s){ ... for(let r=0;r<2;r++)try{let t=await Qd(s,e);
  if(t.ok){let i=await t.blob(); ...}}catch{r===0&&await Tn(200)} return null}
```

### 1.3 sw.js e index.html

- `sw.js`: GETs de `/api/` e de qualquer URL com `:9000` **não são
  interceptados** (`if (event.request.url.includes(":9000") ||
  includes("/api/")) return;`) — o service worker não participa do defeito
  nem da correção.
- `index.html`: nenhuma URL externa (0 ocorrências de `http(s)://`).
- Outras redes do bundle, fora do backend local: Firebase
  (`firestore.googleapis.com`, `identitytoolkit.googleapis.com`,
  `securetoken.googleapis.com` — login/sync em nuvem, fora do fluxo de
  questões) e embed do YouTube (`youtube-nocookie.com`). Não são o defeito.

---

## 2. A causa provada dos ~10 s

O ponto de espera é o **início do lote do Professor Virtual**
(`startProfessorBatch`, `src/professor.ts:468`), que é o fluxo de
"começar/trocar de questão" nesse modo:

```ts
void fetchProfessorStatus(...)                    // 4 s, NÃO aguardado
const fetched = await fetchProfessorExercises(ctx); // ← AGUARDADO
const { exercises, aiCount } = composeQueue(ctx, fetched?.exercises ?? []);
beginLesson({ queue: toProblems(exercises, ...), ... });
```

- `fetchProfessorExercises` = POST `http://127.0.0.1:9000/api/professor/
  exercises` com AbortController de **8000 ms** (`Dy=8e3` no bundle;
  `EXERCISES_TIMEOUT_MS = 8000` na fonte). Sem servidor na :9000, a
  lição só começa quando essa espera se resolve — por recusa imediata
  ou pelo timeout de 8 s, conforme o comportamento da pilha no guest —
  e só então o app cai no banco determinístico local (`composeQueue`).
- Somam-se no mesmo caminho as chamadas **sem timeout nenhum**: o TTS
  de cada questão (`speak` → `fetchClip`, 2 tentativas) e o `prefetch`
  — com a :9000 morta elas não travam a renderização, mas penduram a
  voz e disputam o mesmo destino morto a cada troca.
- Aritmética que bate com o relato do dono: **8 s (exercises aguardado)
  + ~2 s (status/TTS/tentativas no mesmo caminho) ≈ 10 s por troca**.

Com a API local no ar, a mesma chamada responde em **~2 ms** (medido,
§5) e a lição começa na hora — com exercícios da IA quando o cache de
fundo tem, ou `exercises: []` imediato e o banco do app completa, que é
exatamente o desenho do cliente (`composeQueue` garante o lote cheio).

O que falta provar é só a partilha exata dos 8 s no Firefox real do
guest (recusa vs. timeout) — instruções no §6.

---

## 3. O servidor de API local (`tarefas-api.py`)

Python **stdlib apenas** (`ThreadingHTTPServer`), bind só em
`127.0.0.1:9000` (porta sobreponível por `TAREFAS_API_PORT` p/ testes).
Sobe junto do serviço do Tarefas (§4). CORS: ecoa a `Origin` (a página
vem de :8085, a API é :9000 — sem isso o navegador bloqueia a leitura) e
responde o preflight `OPTIONS` (o POST com `Content-Type:
application/json` o exige).

| Rota | Comportamento |
|------|---------------|
| `GET\|HEAD /api/health` | `200 {ok:true, profiles:0, uptime}` — paridade com o server.js |
| `POST /api/professor` | Contrato **exato** do `api/professor.js` da Vercel: valida método (405 `{error:"use POST"}`), JSON (400 `"JSON inválido"`), `resposta_certa` obrigatória (400 `"pedido sem resposta_certa: quem tem a resposta certa é o app"`); gera via `gerar_texto` com o `PROFESSOR_SYSTEM_PROMPT` e o `montarPromptUsuario` copiados linha a linha da implementação de referência; extrai o JSON do texto (mesma tolerância a cercas ```); devolve `200 {passos, resultado_final}`; JSON do modelo inválido → 502 `"o modelo não devolveu um JSON de explicação válido"`; motor indisponível → 500 `{error}` (o mesmo papel do 500 "sem chave" da Vercel: o cliente cai no gabarito determinístico). A trava continua sendo do app — o servidor não confere nem altera a resposta certa |
| `GET /api/tts?lang=&text=` | Contrato do `api/tts.js`: `text` vazio → 400 `{error:"text vazio"}`; senão devolve os bytes de `sintetizar_fala(texto)` como `audio/mpeg` com `Cache-Control: public, max-age=31536000, immutable`; TTS indisponível/`None` → 502 `{error}` e o cliente cai na voz do aparelho |
| `POST /api/professor/exercises` | Valida grade/topicIndex/level com as **mesmas mensagens 400** do server.js. **Nunca espera o modelo**: entrega o que o cache em memória tem (possivelmente `[]`), manda repor em fundo e responde `{exercises, source:"ollama"\|"empty", cached, generating, modelReady, model:"propria-ia", lastError}` no formato que `asExercise`/`ProfessorFetch` esperam |
| `POST /api/professor/prefetch` | Valida igual; enfileira a(s) chave(s) para geração em fundo; `200 {queued, cached, generating, modelReady}` imediato |
| `GET /api/professor/status` | `200 {modelReady, model, cached, generating, queued, lastError, tokPerSec:null}` imediato |
| resto (`/api/chat`, `/api/jp-chat`, `/api/students`, `/api/progress/*`, qualquer outra) | **404 `{error:"Not Found"}` limpo e rápido** (~1 ms medido) — todos esses clientes já degradam com resposta não-ok (banco local, localStorage, voz do aparelho). Implementar chat/students/progress ficou fora desta frente por desenho do ESCOPO ("404 limpo e rápido para o resto") |

Fábrica de exercícios (fundo): thread única com fila; pede 6 exercícios
ao `gerar_texto` (prompt próprio pedindo SOMENTE o JSON
`{exercises:[{prompt, answer, choices, steps]}`), valida cada item com
as regras do `asExercise` do cliente, guarda até 16 por chave
`g{grade}t{topicIndex}L{tier}` (mesmo alvo do server.js). Falha de
geração só grava `lastError` — nenhuma rota sente.

Motor de IA (superfície da F1): o ia.py é importado **por caminho**
(`sistema/ia/ia.py`, vizinho do servidor) de forma preguiçosa e com
cache; consome `gerar_texto(mensagens, max_tokens, timeout) ->
(texto, origem)` e `sintetizar_fala(texto) -> bytes|None`. Se o import
ou a chamada falhar, **só o endpoint falha** no formato `{error}` — o
servidor não cai (provado no §5.2). Para testes,
`TAREFAS_IA_STUB_MOD=/caminho/modulo.py` troca o ia.py por um módulo
com as mesmas duas funções.

Nota de pouso da F1: quando esta frente começou, o ia.py ainda não
tinha `gerar_texto`/`sintetizar_fala`; a F1 pousou durante o trabalho
(ia.py de 14:53, funções nas linhas 1454/1526) e o teste do §5.2 já
rodou contra o ia.py **real**.

## 4. Subida junto do serviço (`tarefas.sh`)

- `boot`: sobe o darkhttpd como antes (mesmo padrão de fundo + pid
  próprio) e, em seguida, `nohup python3 tarefas-api.py` com pid em
  `/tmp/tarefas-api.pid` e log próprio em
  `dados/.sistema/tarefas-api.log` (mesmo padrão de log do
  `tarefas.log`). Guardas `vivo`/`api_viva` independentes: segundo
  `boot` não duplica nenhum dos dois.
- A API é lançada **depois** e **sem** poder afetar o estático: se o
  script da API não existir ou o processo morrer, o darkhttpd segue no
  ar e o app degrada como antes (provado no §5.3).
- `estado` agora: `rodando=sim|nao api=sim|nao arquivos=N` (ninguém mais
  na árvore consome esse formato — conferido por grep).
- Caminhos sobreponíveis por env (`TAREFAS_DIR`, `TAREFAS_DADOS`,
  `TAREFAS_API`) — só para teste fora do OS; sem elas, os caminhos da
  imagem.
- Gancho do boot: `40-midia.start` inalterado (já chama `tarefas.sh
  boot` em background).

## 5. Testes nesta VM (sem guest, sem rig)

### 5.1 Com stub da F1 (`TAREFAS_IA_STUB_MOD`, gerar_texto/sintetizar_fala falsos determinísticos)

Servidor na :9000, tempos do `curl -w '%{time_total}'`:

| Chamada | HTTP | Tempo |
|---------|------|-------|
| GET /api/health | 200 | 0,0020 s |
| HEAD /api/health | 200 | 0,0012 s |
| POST /api/professor (pedido válido) | 200 — corpo = JSON exato do stub `{passos:[{mostrar,falar}×2], resultado_final:15}` | 0,0055 s |
| POST /api/professor sem `resposta_certa` | 400 `{error:"pedido sem resposta_certa: quem tem a resposta certa é o app"}` | 0,0010 s |
| POST /api/professor JSON inválido | 400 `{error:"JSON inválido"}` | 0,0010 s |
| GET /api/professor | 405 `{error:"use POST"}` | 0,0008 s |
| GET /api/tts?lang=pt-BR&text=sete mais oito | 200, 132 B, bytes = MP3 do stub (`FF FB 90 00 "MP3-STUB"…`) | 0,0011 s |
| GET /api/tts sem text | 400 `{error:"text vazio"}` | 0,0012 s |
| POST /api/professor/prefetch | 200 `{queued:["g3t1L2"], cached:{...}, modelReady:true}` | 0,0019 s |
| GET /api/professor/status (após prefetch) | 200, `cached:2` (fundo gerou), `modelReady:true` | 0,0012 s |
| POST /api/professor/exercises (cache quente) | 200, 2 exercícios do stub validados, `source:"ollama"` | 0,0017 s |
| POST /api/professor/exercises (grade 99) | 400 `{error:"grade precisa ser inteiro de 1 a 12"}` | 0,0017 s |
| POST /api/professor/exercises (chave fria) | 200 `exercises:[]`, `source:"empty"` — **responde já, sem esperar o modelo** | 0,0016 s |
| POST /api/chat | 404 `{error:"Not Found"}` | 0,0009 s |
| GET /api/students · GET /api/progress/kid1 · GET /qualquer | 404 | ≤0,0011 s |
| OPTIONS preflight (Origin http://127.0.0.1:8085) | 204 + `Access-Control-Allow-Origin: http://127.0.0.1:8085`, Allow-Methods/Headers corretos | — |
| POST exercises com Origin :8085 | resposta traz `Access-Control-Allow-Origin: http://127.0.0.1:8085` | — |

**Nenhuma rota passou de 6 ms. Nada de timeout de 10 s em lugar nenhum.**

### 5.2 Contra o ia.py REAL (F1 já pousada, sem stub)

Servidor na :9001 importando `sistema/ia/ia.py` de verdade:

| Chamada | Resultado | Tempo |
|---------|-----------|-------|
| GET /api/health | 200 | 0,0015 s |
| POST /api/professor | **500** `{error:"motor de IA do Propria OS indisponível: URLError: <urlopen error [Errno 111] Connection refused>"}` — nesta VM não há chave Gemini configurada nem llama local no ar: o endpoint falha **no formato da Vercel** e o servidor segue vivo | 0,0749 s |
| GET /api/tts?text=ola | **200 com MP3 real** (frames LAME3.100 visíveis nos bytes) — o `sintetizar_fala` da F1 respondeu pela TTS de nuvem do Google | 0,6665 s |
| POST /api/professor/exercises | 200 `exercises:[]`, `modelReady:true`, `generating:true` (fábrica de fundo trabalhando) | 0,0022 s |
| GET /api/health (de novo) | 200 — servidor íntegro após as falhas | 0,0009 s |

### 5.3 Boot conjunto pelo `tarefas.sh` adaptado (ambiente simulado)

Sem darkhttpd nesta VM (binário Alpine), o estático foi simulado por um
shim com a mesma CLI (`darkhttpd DIR --port N --addr A` → servidor
estático Python) e diretórios temporários via env; o `tarefas-api.py`
era o real, com o stub da F1:

- `tarefas.sh boot` → `estado` = `rodando=sim api=sim arquivos=15`;
  `:8085/index.html` 200 (0,0068 s), `:9000/api/health` 200 (0,0015 s),
  `:9000/api/professor` 200 (0,0016 s).
- Logs separados e no padrão: `tarefas.log` (linha de subida do
  estático) e `tarefas-api.log` (`processo lancado` + `ouvindo em
  127.0.0.1:9000` + acessos).
- Segundo `boot`: nenhum processo duplicado (1 listener por porta,
  conferido por `ss` e pelos pidfiles).
- Com `TAREFAS_API` apontando para arquivo inexistente: `boot` rc=0,
  `estado` = `rodando=sim api=nao`, estático 200 — **a API fora não
  quebra o Tarefas**.

## 6. Patches no bundle: NENHUM (com a prova)

O bundle já fala exatamente com a interface servida: a base é
`http://127.0.0.1:9000` (a porta da API nova), as chamadas aguardadas
(exercises/status) já têm AbortController (8 s/4 s) e degradam para o
banco local, e as sem timeout (TTS/prefetch/sync) são voz ou fundo e
agora batem num servidor vivo que responde em ~1 ms. Patchear o
minificado não compraria nada e arriscaria a cópia servida.
Prova: md5 do `app.js` idêntico antes/depois
(`f0903db07dde26ae453dbd5be1e4af43`); idem `index.html`/`sw.js` (não
tocados).

Ressalva registrada (fora desta frente): se uma geração futura do app
trouxer o `pedirExplicacao` (`src/professorExplica.ts`), o POST dele é
**relativo** (`/api/professor` → origem :8085, o darkhttpd estático),
não via `API_BASE` :9000. A rota local já existe e está provada; o
roteamento dessa chamada relativa é decisão para a rodada em que esse
bundle for servido.

## 7. O que medir no guest (aceite central — Firefox real)

Pré-condição: OS atualizado com este componente; conferir
`sh /opt/propria/sistema/tarefas.sh estado` → `rodando=sim api=sim` e
`tail dados/.sistema/tarefas-api.log` com a linha `ouvindo em
127.0.0.1:9000`.

1. **Cronometragem do fluxo (a prova da correção)**: abrir
   `http://127.0.0.1:8085`, entrar no Professor Virtual, escolher
   série/tópico e cronometrar (a) da confirmação da série até a 1ª
   questão na tela e (b) confirmar resposta → próxima questão, 5 vezes
   cada. Esperado: (a) e (b) **< 1 s** (antes: ~10 s). Anotar os tempos.
2. **Rede no DevTools (F12 → Rede)**, repetir o fluxo e registrar, para
   `POST 127.0.0.1:9000/api/professor/exercises`: status (200) e tempo
   (esperado: ms). É este registro que fecha a partilha dos 8 s do §2:
   comparar com o mesmo painel **antes** da correção (ou com a API
   parada — parar só ela: `kill $(cat /tmp/tarefas-api.pid)` — e repetir
   a medição: a espera de ~8–10 s tem que reaparecer; depois
   `tarefas.sh boot` religa).
3. **Voz**: com a API no ar, a narração da questão vem do
   `/api/tts` local (DevTools mostra GET :9000/api/tts 200); com a API
   parada, o app cai na voz do aparelho sem travar a troca de questão.
4. **Explicação do professor**: exercitar um pedido a
   `POST :9000/api/professor` do terminal do guest (curl com o corpo do
   §5.1) — com a chave Gemini configurada (F1/F2), esperado 200 com
   `{passos, resultado_final}`; sem chave e sem modelo local, 500
   `{error}` rápido e o app no gabarito.
5. **Exercícios da IA**: deixar uma sessão do Professor aberta ~1 min
   (refill de 25 s) e conferir no log da API os POSTs de exercises
   subsequentes devolvendo `source:"ollama"` quando o cache de fundo
   tiver gerado com o motor real.
