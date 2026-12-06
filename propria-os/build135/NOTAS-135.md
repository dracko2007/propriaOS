# NOTAS-135 — build135 (v31): modo nuvem (Gemini) na IA + Tarefas local

Rodada da decisão do dono de 2026-12-06 23:43, com a inversão de 23:45
(**nuvem é o motor PRIMÁRIO; o local é a reserva**) e o complemento de
23:47 (**Tarefas ganha os endpoints LOCALMENTE no OS**). Escopo fixo em
`ESCOPO-135.md` (+ adendo do coordenador). Publicar NÃO é passo desta
coordenação: a entrega é o staging assinável em `github-ota/v31/`.

## Entrega (staging final, `~/workspace/propria-os/github-ota/v31/`)

| Item | Valor |
|---|---|
| manifesto v31 | sha256 `23c7a9985c2dcba762c08ef4750ef58085c1b0f9b74194d9e3612fcaabf5d530` |
| anterior | v30 `52dae4f4555d5ae9a8c5b3292b5e57ec6ba80537873f720dbe5640ca33bf1769` |
| servicos 9.4.31 | `c38b38d37db0809cce89928d92f73faae778a7936ef78567f1420c231294f741` — 372.319.447 B |
| apps 9.3.34 | `60aa5f71952eca097cccdcf77a2c8ebcf8e188c7bc07b330e0c7154673fbc441` — 136.870 B |
| motor 9.17 / shell 9.5.12 / desktop 9.4.27 | byte-exatos da v30 |
| walk link | `manifesto-30.json`/`.sig` byte-exatos no staging |

Assinaturas verificadas com a chave pública no empacotador. Comparador
independente (nome→(tamanho, sha256, modo), streaming) contra a v30:
**zero diferenças só-de-modo** nos dois tarballs; diferenças de conteúdo
exatamente as das frentes — servicos: `ia.py`, `tarefas.sh`, `versao.txt`
+ NOVO `tarefas-api.py` (+ o `.pyc` regenerado do ia.py); apps:
`ia_conversa.propria` + `versao.txt`.

## F1 — provedor Gemini no ia.py (servicos 9.4.31) — `frentes/F1-ia-nuvem.md`

Contrato seguido sem desvios: chave em `dados/.config/ia-nuvem.conf`
(modo **600**, nunca embutida); `gerar_texto()` com a nuvem primária e
reserva local; `resposta-origem.txt` por turno; motivos
`nuvem-rede|chave|cota|erro|sem-chave`; CLI `nuvem
estado|configurar|testar|apagar`; `sintetizar_fala()` (TTS do Google,
MP3); frontmatter `provedor: nuvem|local` nas notas guardadas. Suíte
própria: **79 verificações, 0 falhas, 9 cenários** contra stubs locais
(`aceite/provas/teste-f1-ia-nuvem.py`), incl. regressões comportamentais
das builds 123/128/131/132.

**Correção nascida no aceite (guest, chave falsa contra o Google
real):** o Google responde **400 com `API_KEY_INVALID`** no corpo para
chave inexistente/malformada — e a classificação caía no genérico
`nuvem-erro` ("devolveu um erro"). O `chamar_nuvem` agora lê o corpo do
400 e classifica `nuvem-chave` quando o marcador está lá (sem marcador,
segue o genérico). Provado: (a) nesta VM, stub local devolvendo o 400
no formato documentado do Google → `nuvem-chave`; (b) no guest, o MESMO
teste de conexão mostrou "devolveu um erro" com o ia.py antigo e **"A
chave foi recusada pelo Gemini"** com o corrigido (provas
`b135-ia7.png` × `b135-ia8.png`); (c) suíte F1 re-executada: 0 falhas.
Foi o motivo do último re-empacotamento (manifesto final acima).

## F2 — seletor e tela da nuvem no app (apps 9.3.34) — `frentes/F2-app-seletor.md`

Um arquivo: `ia_conversa.propria` (3.123 → 3.655 linhas). Seletor
**Motor: [Local] [Nuvem]** acima de "Modelo ativo:", persistente em
`provedor-atual.txt`; padrão = Nuvem quando há chave (a escolha salva
do dono vence); sem chave, o botão lê "Nuvem (não configurada)" e tocar
mostra a explicação de uma linha. Tela da nuvem: estado, campo da chave
(**sem máscara no motor C — padrão write-only declarado na própria
tela**: a chave salva nunca é reexibida), campo do modelo (canal
criado pelo coordenador: 2ª linha `GEMINI_MODELO=` no `configurar`),
[Salvar] (conf em 600, tmp apagado), [Testar conexão], [Apagar chave].
Selo de origem **"☁ Nuvem (Gemini)"** (o glifo ☁ renderiza na fonte do
motor — foto `b135-ia10.png`); medidor com `janela=0` mostra tokens +
taxa **sem %** e sem divisão por zero; Biblioteca ganha os selos
`[resposta da IA · nuvem]` / `[resposta da IA · local]`. Auditoria de
aridade por script: 109 funções, zero divergências; parse/execução no
motor C estático até a fronteira GUI, idêntico ao baseline da build134.

## F4 — Tarefas lento dentro do OS → endpoints locais — `frentes/F4-tarefas-local.md`

**Causa raiz dos ~10 s (provada no código do bundle servido):** a
"detecção de backend" do app é só `location.hostname` →
`http://127.0.0.1:9000` fixo; ao confirmar a série, o app FAZ
`await fetchProfessorExercises` (POST :9000/api/professor/exercises,
**AbortController de 8.000 ms**) ANTES de mostrar a questão — sem nada
escutando na :9000, cada troca pagava os 8 s (+ ~2 s de chamadas sem
timeout no mesmo caminho). Não era RAM/CPU.

**Correção:** NOVO `tarefas-api.py` (stdlib, 127.0.0.1:9000) servindo
`/api/professor`, `/api/professor/exercises`, `/api/professor/status`,
`/api/professor/prefetch`, `/api/tts` e demais rotas do contrato da
Vercel, apoiado no motor da F1 (nuvem primária, local reserva); sobe
junto do darkhttpd via `tarefas.sh` (log próprio; se a API cair, o
estático continua — `estado` reporta `api=sim|nao`). A rota de
exercícios **nunca espera o modelo**: responde o cache ou `[]` e gera
em thread de fundo. O bundle servido NÃO precisou de patch (md5
idêntico). Na VM: 19 chamadas ≤ 6 ms; TTS real (MP3 LAME) em 0,67 s.

## F3 — [Ouvir] a resposta — DESENHO apenas — `frentes/F3-recon.md`

A metade TTS está provada (acima e no guest: MP3 real de 14.976 B em
0,19 s via `/api/tts`). A metade REPRODUÇÃO não existe no sistema base:
no guest, `which ffplay ffmpeg aplay` = **nada** (só chegam pelos
pacotes sob-demanda de Captura/Drivers). Sem player no pacote base, o
botão [Ouvir] fica como desenho (fluxo completo no relatório da
frente) para uma rodada própria — NÃO entrou na v31.

## Aceite no guest (a132, rig KVM, 2026-12-07 ~00:0x–01:45 JST)

Stubs no hospedeiro: repositório fixture `repo-b135` (http :8081) e
**stub Gemini** em :8099 (modos ok/429; ramo professor ecoando a
RESPOSTA CERTA). Guest alcança o hospedeiro em 10.0.2.2.

1. **OTA real 30 → 31**: `atualizar verificar` anunciou o manifesto 31;
   `atualizar` conferiu assinatura + encadeamento, baixou os dois
   componentes; boot de aplicação ancorou o 31 (`atualizar historico`:
   corrente íntegra, 5 manifestos).
2. **INCIDENTE DOS MODOS (a lição da rodada)**: a PRIMEIRA edição do
   staging (manifesto `e2ab074b…`) foi montada de árvores copiadas com
   modos achatados (tudo 0660). Aplicada no guest, a extração normalizou
   para 0640 e **todos os `/etc/local.d/*.start` perderam o +x** —
   OpenRC ignorou todos: guest subiu sem serviços, sem X, sem SSH (o
   conteúdo era byte-idêntico ao da v30; só os modos diferiam). Cura
   feita com o guest desligado (qemu-nbd) reaplicando os mapas de modos
   dos tarballs corrigidos nas árvores da RAIZ e de DADOS; o boot
   seguinte subiu completo sozinho. **Correção permanente:**
   `empacotar-v31.py` ganhou a GUARDA DE MODOS (todo `.start` = 0750 e
   todo membro comum com o modo da v30, comparando `& 0o777`) — o
   staging final passou nela, e o comparador independente confirmou
   zero diferenças só-de-modo. **Nunca publicar a edição `e2ab074b…`.**
3. **Armadilha do atualizador (registrada, não é defeito novo)**: com o
   histórico do guest ancorado na edição quebrada, servir a edição
   corrigida (mesmo número 31, outro hash) é recusado — "o campo
   anterior do manifesto novo nao e o sha256 do ultimo manifesto
   guardado" — e um 31.5 fixture apontando para a corrigida também;
   apontando para a quebrada, o encadeamento confere mas o atualizador
   responde "nenhum componente novo" (**ele pula componente com a
   MESMA VERSÃO mesmo com hash diferente**). Conclusão honesta: o
   estado final do guest é arquivo-por-arquivo o v31 corrigido
   (conteúdo+modos conferidos contra os tarballs finais nas duas
   árvores) e boota saudável; o MECANISMO do atualizador foi provado
   ponta-a-ponta com a primeira edição; o que NÃO posso afirmar é "o
   atualizador aplicou os tarballs corrigidos no guest" — impossível
   sem bump de versão, pela regra do pulo por versão.
4. **IA — cenários no app real** (fotos em `aceite/provas/`):
   seletor sem chave com a explicação de uma linha (ia2/ia3); tela da
   nuvem (ia4); salvar → conf **600** com chave+modelo e tmp apagado
   (ia6 + term6); testar com chave falsa → genérico, depois **"chave
   recusada"** com o ia.py corrigido (ia7 × ia8); conversa com
   **[Nuvem (ativo)]** por padrão e medidor sem % (ia9); resposta da
   nuvem com o **selo ☁** (ia10); Guardar → nota com `provedor: nuvem`
   + marca de origem no disco (ia11/ia12 + term15); **stub 429** →
   banner "A cota gratuita da nuvem acabou por agora (erro HTTP 429)"
   + **"Quem respondeu foi o modelo local."** + resposta local real
   ("Cidade.") com a linha-motivo no fim (ia16); **stub morto** →
   banner de rede + resposta local ("Casa.") (ia17); seletor →
   **[Local (ativo)]** persistido (ia18); **[Apagar chave]** → estado
   volta a "nenhuma chave configurada" (ia19).
5. **F4 no guest**: `tarefas.sh estado` → `rodando=sim api=sim` no
   boot real (term4); `POST :9000/api/professor` → **200 em 0,025 s**
   com `{passos, resultado_final}` (term18; com o provedor em "local",
   a mesma rota usou o motor local e estourou o teto de 25 s da API →
   500 `{error}` no formato da Vercel — degradação honesta, sem travar
   o serviço; no guest o local gera a 0,3 tok/s); `GET :9000/api/tts`
   → **200 em 0,19 s, MP3 real de 14.976 B** (term17);
   `POST :9000/api/professor/exercises` → **200 em 0,025 s**,
   `source:"empty", generating:true` — a chamada que travava 8 s
   (term19). NÃO re-medido no guest: o clique-a-clique no Firefox
   (DevTools) do §7 do relatório F4 — a evidência é no nível da API,
   que é onde o travamento morava.
6. **Desligamento limpo** pelo serial (`desligar`): serviços parados
   em ordem, "Power down", QEMU encerrou sozinho. Nunca morto à força.

### Manchas menores registradas (não bloqueiam; candidatas a v31.5)

- A linha-aviso "Configure a chave da nuvem para usar este motor."
  pode ficar visível na conversa ao voltar da tela da nuvem (some no
  próximo turno).
- O banner de rede do app embute o detalhe técnico do URLError entre
  parênteses; a frase curta dentro da resposta é limpa.
- O stub do aceite extraiu `resultado_final: 0` por uma regex de bytes
  sobre o "não" em UTF-8 — defeito do ANDAIME de teste, não do
  produto (na suíte da F4, com o stub determinístico dela, o valor
  exato 15 voltou).

## Estado ao fim

Guest a132 desligado limpo, com o conteúdo final da v31. Fixture
`repo-b135` ficou em estado de andaime (manifesto 31.5-fixture +
par-31 quebrado recriado) — o DELIVERABLE `github-ota/v31/` está
intacto e é o staging acima. Publicação da v31 + push das fontes da
build135: passos do agente principal.
