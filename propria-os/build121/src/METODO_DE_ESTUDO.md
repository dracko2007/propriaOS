# Método de estudo — Estudos Shougakkou

Cada matéria segue o mesmo caminho, como numa aula de verdade:

1. **📖 Aula** — cartões curtos que *ensinam* o tópico antes de qualquer exercício: conceito → exemplos com áudio (português, inglês ou japonês) → "vamos fazer juntos" → resumo → dica do professor para fixar em casa. A aula abre sozinha na primeira vez que a criança entra num tópico e pode ser revista a qualquer momento pelo botão **📖 Aula** do mapa (ou **Rever a aula** antes de começar a fase).
2. **✏️ Exercícios** — 3 níveis por série: ⭐ Fundamentos, 🔥 Desafio, 👑 Mestre. Errou? **"Como resolver?"** mostra o passo a passo, lido em voz alta (em português; em inglês/japonês só as frases desses idiomas).
3. **⭐⭐⭐ Domínio** — 3 estrelas = ≥ 95% de acerto de primeira (2★ ≥ 85%). O nível seguinte (Matemática) abre quando **todas** as fases do nível atual têm 2★ ou mais; nas demais matérias a série é uma trilha única (Parte 1, 2, 3).
4. **🧠 Revisão espaçada** — o Treino Inteligente reapresenta o que errou e o que está "vencendo" (1, 2, 4, 7 e 15 dias).

## Novidades desta versão

- **Números** (Matemática): todo ano começa pelos números, antes das contas. No 1º ano há uma aula por número (0 a 10: algarismo, nome, quantidade, dedos, leitura em japonês e como traçar), contar objetos, dezenas, ordinais etc. Do 2º ao 6º: centenas, milhar, grandes números, arredondar, decimais, múltiplos, primos, MMC/MDC, frações, negativos, potências de 10 e romanos.
- **Tabuada**: botão **✖️ Tabuada（九九）** na tela inicial (tabela 1–10 tocável com áudio, aula e prática de cada tabuada) + fases de tabuada no mapa do 2º ao 6º ano, antes da primeira fase que mistura × e ÷.
- **Português** completo (alfabetização → crase, concordância, interpretação), **Inglês** completo (cumprimentos → present perfect, idioms, leitura) e **Kokugo** completo (hiragana/katakana, os **1.026 kanji** do 学年別漢字配当表 por série com on/kun, 敬語, 慣用句, 俳句…).
- **Estrelas e recordes antigos são preservados**: as fases passaram a usar o id do tópico (antes era a posição). Ao carregar, o progresso gravado é migrado automaticamente (`migratePhaseKey` em `src/gen.ts`).

## Rotina sugerida (criança de 6 anos)

| Tempo | O quê |
|---|---|
| 10–15 min | Matemática → **Números de 0 a 5** (aula + fase). Depois a tabuada do 2 e do 5 só para *ouvir* |
| 10 min | Kokugo → hiragana (um grupo por dia) |
| 10 min | Português → vogais e alfabeto; Inglês → cumprimentos, letras, números |
| 2 min | Treino Inteligente para revisar |

Regra de ouro do app: 2–5 min de foco por ano de idade, com pausa de 5 min.

## Como o conteúdo está organizado (para quem for editar)

- `src/core.ts` — tipos (`TopicDef`, `Lesson`, `LessonCard`), geração de questões determinística e helpers.
- `src/subjects/` — um módulo por matéria: `matematica.ts` + `numeros*.ts` + `tabuada.ts`; `portugues.ts` + `port12/34/56.ts`; `inglesCurso.ts` + `ingles*.ts`; `kokugo.ts` + `koku12/34/56.ts` + `kanji_g*.ts`.
- **Todo tópico exige `lesson`** (o TypeScript não compila sem ela) e o teste `npm test` falha se uma fase tiver menos de 6 questões, alternativas repetidas, resposta fora das alternativas ou aula com menos de 3 cartões.
- Voz: o enunciado é lido em `speakPromptLang` (padrão: idioma da matéria; no Kokugo, português). As explicações "Como resolver?" são lidas em pt-BR, salvo passo marcado com `lang`.

## Currículo completo


### 🔢 Matemática (算数)

**1º ano**
- ⭐ Nível 1: Números de 0 a 5; Números de 6 a 10; Contar objetos até 10; Antes, depois e entre (0 a 20); Números de 11 a 20; Maior, menor ou igual; Contar de 10 em 10 até 100; Números até 100: dezenas e unidades; De 2 em 2, de 5 em 5, par e ímpar; Ordinais: 1º ao 10º; Nível 1：+ e −（1 dígito）; Nível 2：+ e − grandes（1 dígito）; Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（2 dígitos）; Nível 5：tudo junto，máximo
- 🔥 Nível 2: Números de 0 a 5; Números de 6 a 10; Contar objetos até 10; Antes, depois e entre (0 a 20); Números de 11 a 20; Maior, menor ou igual; Contar de 10 em 10 até 100; Números até 100: dezenas e unidades; De 2 em 2, de 5 em 5, par e ímpar; Ordinais: 1º ao 10º; Nível 1：+ e −（1 dígito）; Nível 2：+ e − grandes（1 dígito）; Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（2 dígitos）; Nível 5：tudo junto，máximo
- 👑 Nível 3: Números de 0 a 5; Números de 6 a 10; Contar objetos até 10; Antes, depois e entre (0 a 20); Números de 11 a 20; Maior, menor ou igual; Contar de 10 em 10 até 100; Números até 100: dezenas e unidades; De 2 em 2, de 5 em 5, par e ímpar; Ordinais: 1º ao 10º; Nível 1：+ e −（1 dígito）; Nível 2：+ e − grandes（1 dígito）; Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（2 dígitos）; Nível 5：tudo junto，máximo

**2º ano**
- ⭐ Nível 1: Centenas, dezenas e unidades (até 1.000); Números por extenso (até 1.000); Comparar e ordenar (até 1.000); Sequências e reta numérica; Nível 1：+ e −（2 dígitos）; Nível 2：+ e − grandes（5 dígitos）; Tabuada do 2; Tabuada do 5; Tabuada do 10; Tabuada do 3; Tabuada do 4; Tabuada do 6; Tabuada do 7; Tabuada do 8; Tabuada do 9; Tabuada do 1; Tabuada misturada (1 a 10); Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（6 dígitos）; Nível 5：tudo junto，máximo
- 🔥 Nível 2: Centenas, dezenas e unidades (até 1.000); Números por extenso (até 1.000); Comparar e ordenar (até 1.000); Sequências e reta numérica; Nível 1：+ e −（2 dígitos）; Nível 2：+ e − grandes（5 dígitos）; Tabuada do 2; Tabuada do 5; Tabuada do 10; Tabuada do 3; Tabuada do 4; Tabuada do 6; Tabuada do 7; Tabuada do 8; Tabuada do 9; Tabuada do 1; Tabuada misturada (1 a 10); Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（6 dígitos）; Nível 5：tudo junto，máximo
- 👑 Nível 3: Centenas, dezenas e unidades (até 1.000); Números por extenso (até 1.000); Comparar e ordenar (até 1.000); Sequências e reta numérica; Nível 1：+ e −（2 dígitos）; Nível 2：+ e − grandes（5 dígitos）; Tabuada do 2; Tabuada do 5; Tabuada do 10; Tabuada do 3; Tabuada do 4; Tabuada do 6; Tabuada do 7; Tabuada do 8; Tabuada do 9; Tabuada do 1; Tabuada misturada (1 a 10); Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（6 dígitos）; Nível 5：tudo junto，máximo

**3º ano**
- ⭐ Nível 1: A unidade de milhar (até 9.999); Valor posicional dos algarismos; Arredondar dezenas e centenas; Comparar e ordenar (até 9.999); Nível 1：+ e −（3 dígitos）; Nível 2：+ e − grandes（5 dígitos）; Revisão da tabuada; Divisão pela tabuada; Fatos difíceis da tabuada; Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（6 dígitos）; Nível 5：tudo junto，máximo
- 🔥 Nível 2: A unidade de milhar (até 9.999); Valor posicional dos algarismos; Arredondar dezenas e centenas; Comparar e ordenar (até 9.999); Nível 1：+ e −（3 dígitos）; Nível 2：+ e − grandes（5 dígitos）; Revisão da tabuada; Divisão pela tabuada; Fatos difíceis da tabuada; Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（6 dígitos）; Nível 5：tudo junto，máximo
- 👑 Nível 3: A unidade de milhar (até 9.999); Valor posicional dos algarismos; Arredondar dezenas e centenas; Comparar e ordenar (até 9.999); Nível 1：+ e −（3 dígitos）; Nível 2：+ e − grandes（5 dígitos）; Revisão da tabuada; Divisão pela tabuada; Fatos difíceis da tabuada; Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（6 dígitos）; Nível 5：tudo junto，máximo

**4º ano**
- ⭐ Nível 1: Grandes números: classes e leitura; Arredondar números grandes; Décimos e centésimos; Nível 1：+ e −（4 dígitos）; Nível 2：+ e − grandes（5 dígitos）; Tabuada do 11 e do 12; × e ÷ por 10, 100 e 1.000; Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（6 dígitos）; Nível 5：tudo junto，máximo
- 🔥 Nível 2: Grandes números: classes e leitura; Arredondar números grandes; Décimos e centésimos; Nível 1：+ e −（4 dígitos）; Nível 2：+ e − grandes（5 dígitos）; Tabuada do 11 e do 12; × e ÷ por 10, 100 e 1.000; Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（6 dígitos）; Nível 5：tudo junto，máximo
- 👑 Nível 3: Grandes números: classes e leitura; Arredondar números grandes; Décimos e centésimos; Nível 1：+ e −（4 dígitos）; Nível 2：+ e − grandes（5 dígitos）; Tabuada do 11 e do 12; × e ÷ por 10, 100 e 1.000; Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（6 dígitos）; Nível 5：tudo junto，máximo

**5º ano**
- ⭐ Nível 1: Múltiplos e divisores; Números primos e compostos; MMC e MDC; Comparar e ordenar decimais; Nível 1：+ e −（5 dígitos）; Nível 2：+ e − grandes（5 dígitos）; Quadrados perfeitos (1² a 12²); Tabuada relâmpago (× e ÷ até 12); Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（6 dígitos）; Nível 5：tudo junto，máximo
- 🔥 Nível 2: Múltiplos e divisores; Números primos e compostos; MMC e MDC; Comparar e ordenar decimais; Nível 1：+ e −（5 dígitos）; Nível 2：+ e − grandes（5 dígitos）; Quadrados perfeitos (1² a 12²); Tabuada relâmpago (× e ÷ até 12); Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（6 dígitos）; Nível 5：tudo junto，máximo
- 👑 Nível 3: Múltiplos e divisores; Números primos e compostos; MMC e MDC; Comparar e ordenar decimais; Nível 1：+ e −（5 dígitos）; Nível 2：+ e − grandes（5 dígitos）; Quadrados perfeitos (1² a 12²); Tabuada relâmpago (× e ÷ até 12); Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（6 dígitos）; Nível 5：tudo junto，máximo

**6º ano**
- ⭐ Nível 1: Frações: equivalentes, simplificar, comparar; Números negativos; Potências de 10; Algarismos romanos; Nível 1：+ e −（5 dígitos）; Nível 2：+ e − grandes（6 dígitos）; Múltiplos e divisores pela tabuada; Cálculo mental com a tabuada; Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（7 dígitos）; Nível 5：tudo junto，máximo
- 🔥 Nível 2: Frações: equivalentes, simplificar, comparar; Números negativos; Potências de 10; Algarismos romanos; Nível 1：+ e −（5 dígitos）; Nível 2：+ e − grandes（6 dígitos）; Múltiplos e divisores pela tabuada; Cálculo mental com a tabuada; Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（7 dígitos）; Nível 5：tudo junto，máximo
- 👑 Nível 3: Frações: equivalentes, simplificar, comparar; Números negativos; Potências de 10; Algarismos romanos; Nível 1：+ e −（5 dígitos）; Nível 2：+ e − grandes（6 dígitos）; Múltiplos e divisores pela tabuada; Cálculo mental com a tabuada; Nível 3：+ − × ÷ misturados; Nível 4：contas grandes mistas（7 dígitos）; Nível 5：tudo junto，máximo


### 🈁 Kokugo (国語)

**1º ano**
- ⭐ Nível 1: Hiragana：あ〜し (1-12); Hiragana：す〜の (13-24); Hiragana：は〜め (25-35); Hiragana：も〜ん (36-46); Palavras simples em hiragana
- 🔥 Nível 2: Hiragana com dakuten (が〜ぽ); Sons combinados (きゃ〜りょ); っ pequeno e vogais longas; Cumprimentos diários (あいさつ); Palavras do dia a dia; Kanji do 1º ano 一右雨円王… (1–20); Kanji do 1º ano 五口校左三… (21–40)
- 👑 Nível 3: Partículas: は, を, へ, に, で, と, の; Kanji do 1º ano 人水正生青… (41–60); Kanji do 1º ano 町天田土二… (61–80); Desafio de leitura do 1º ano

**2º ano**
- ⭐ Nível 1: Katakana：ア〜シ (1-12); Katakana：ス〜ノ (13-24); Katakana：ハ〜メ (25-35); Katakana：モ〜ン (36-46); Palavras em katakana (パン, テレビ)
- 🔥 Nível 2: Katakana: ー e ッ; Contagem: 1つ, 2人, 1本; Palavras opostas (反対の言葉); Kanji do 2º ano 引羽雲園遠… (1–20); Kanji do 2º ano 丸岩顔汽記… (21–40); Kanji do 2º ano 古午後語工… (41–60); Kanji do 2º ano 作算止市矢… (61–80)
- 👑 Nível 3: Kanji do 2º ano 場色食心新… (81–100); Kanji do 2º ano 太体台地池… (101–120); Kanji do 2º ano 東答頭同道… (121–140); Kanji do 2º ano 歩母方北毎… (141–160); Frases: は, を, です・ます; Desafio de katakana e contagem

**3º ano**
- ⭐ Nível 1: Kanji do 3º ano 悪安暗医委… (1–20); Kanji do 3º ano 開階寒感漢… (21–40); Kanji do 3º ano 銀区苦具君… (41–60); Kanji do 3º ano 仕死使始指… (61–80); ローマ字 (japonês em letras)
- 🔥 Nível 2: Kanji do 3º ano 拾終習集住… (81–100); Kanji do 3º ano 真深進世整… (101–120); Kanji do 3º ano 炭短談着注… (121–140); Kanji do 3º ano 湯登等動童… (141–160); こそあど言葉 (これ, それ, あれ, どれ)
- 👑 Nível 3: Kanji do 3º ano 氷表秒病品… (161–180); Kanji do 3º ano 由油有遊予… (181–200); 音読み e 訓読み; Leitura: こうえんで・あさの じゅんび

**4º ano**
- ⭐ Nível 1: Kanji do 4º ano 愛案以衣位… (1–20); Kanji do 4º ano 械害街各覚… (21–40); Kanji do 4º ano 泣給挙漁共… (41–60); Kanji do 4º ano 健験固功好… (61–80); 部首 (radicais dos kanji)
- 🔥 Nível 2: Kanji do 4º ano 産散残氏司… (81–100); Kanji do 4º ano 唱焼照城縄… (101–120); Kanji do 4º ano 然争倉巣束… (121–140); Kanji do 4º ano 典伝徒努灯… (141–160); 慣用句 (expressões); Verbos do dia a dia (食べる, 飲む, 行く)
- 👑 Nível 3: Kanji do 4º ano 票標不夫付… (161–180); Kanji do 4º ano 未民無約勇… (181–202); 送りがな; Leitura: 花を そだてよう・図書館

**5º ano**
- ⭐ Nível 1: Kanji do 5º ano 圧囲移因永… (1–20); Kanji do 5º ano 解格確額刊… (21–40); Kanji do 5º ano 許境均禁句… (41–60); Kanji do 5º ano 航鉱構興講… (61–80); 敬語 (linguagem respeitosa)
- 🔥 Nível 2: Kanji do 5º ano 士支史志枝… (81–100); Kanji do 5º ano 招証象賞条… (101–120); Kanji do 5º ano 設絶祖素総… (121–140); Kanji do 5º ano 停提程適統… (141–160); 同音異義語 e 同訓異字; Onomatopeias (ドキドキ, ワクワク)
- 👑 Nível 3: Kanji do 5º ano 非費備評貧… (161–180); Kanji do 5º ano 暴脈務夢迷… (181–193); 故事成語 (矛盾, 蛇足…); Leitura: おじいさんの にわ・雨の 日

**6º ano**
- ⭐ Nível 1: Kanji do 6º ano 胃異遺域宇… (1–20); Kanji do 6º ano 危机揮貴疑… (21–40); Kanji do 6º ano 憲源厳己呼… (41–60); Kanji do 6º ano 策冊蚕至私… (61–80); 四字熟語 (十人十色, 一石二鳥…)
- 🔥 Nível 2: Kanji do 6º ano 縦縮熟純処… (81–100); Kanji do 6º ano 誠舌宣専泉… (101–120); Kanji do 6º ano 宅担探誕段… (121–140); Kanji do 6º ano 糖届難乳認… (141–160); ことわざ (provérbios); 俳句 e 季語
- 👑 Nível 3: Kanji do 6º ano 並陛閉片補… (161–180); Kanji do 6º ano 幼欲翌乱卵… (181–191); Desafio geral de Kokugo; Leitura: 北海道の 旅・ボランティア


### 🇧🇷 Português (ポルトガル語)

**1º ano**
- ⭐ Nível 1: As vogais (A E I O U); O alfabeto; Letras maiúsculas e minúsculas
- 🔥 Nível 2: Com que letra começa? Com que letra termina?; Sílabas: BA BE BI BO BU; Rimas
- 👑 Nível 3: Juntar sílabas para formar palavras; Ler frases e entender

**2º ano**
- ⭐ Nível 1: Sílabas: separar e classificar; Ordem alfabética; Dígrafos: CH, LH, NH, RR, SS, QU, GU
- 🔥 Nível 2: M antes de P e B; Substantivo comum e próprio; Masculino, feminino, singular e plural
- 👑 Nível 3: A frase: maiúscula, ponto e sinais; Leitura de textos curtos

**3º ano**
- ⭐ Nível 1: Ortografia: complete a palavra; Pontuação; Sinônimos e antônimos
- 🔥 Nível 2: Adjetivos; Artigos; Aumentativo e diminutivo
- 👑 Nível 3: Tipos de frase; Leitura e interpretação

**4º ano**
- ⭐ Nível 1: Plural das palavras; Verbos: passado, presente e futuro; Pronomes pessoais
- 🔥 Nível 2: Concordância: as palavras combinam; Sílaba tônica
- 👑 Nível 3: Tipos de texto; Leitura e interpretação

**5º ano**
- ⭐ Nível 1: Sinônimos no contexto; Acentuação; Classes de palavras (1ª parte)
- 🔥 Nível 2: Sujeito e predicado; Por que, porque, por quê, porquê; Mal e mau, mas e mais, há e a
- 👑 Nível 3: Verbos: conjugações e tempos; Leitura, interpretação e inferência

**6º ano**
- ⭐ Nível 1: Classes de palavras (as dez); Prefixos e antônimos; Figuras de linguagem
- 🔥 Nível 2: Crase; Concordância verbal; Conectivos e coesão
- 👑 Nível 3: Oração, período e sujeito; Leitura, intenção do autor e inferência


### 🇺🇸 Inglês (英語)

**1º ano**
- ⭐ Nível 1: Greetings: Hello! (Cumprimentos); The Alphabet (O alfabeto); Numbers 1–20 (Números); Colors (Cores); Animals (Animais)
- 🔥 Nível 2: Family (Família); My Body (O corpo); School Things and Toys (Escola e brinquedos); What's this? It's a… (O que é isto?)
- 👑 Nível 3: Mini conversations (Mini conversas); 1st Grade Review (Revisão do 1º ano)

**2º ano**
- ⭐ Nível 1: Food and Drinks (Comidas e bebidas); Clothes (Roupas); Weather (O tempo)
- 🔥 Nível 2: Verb to be: am, is, are (Ser e estar); I like… / I don't like… (Gostar); Numbers 13–100 (Números); Days and Months (Dias e meses)
- 👑 Nível 3: Reading: short texts (Leitura); 2nd Grade Review (Revisão do 2º ano)

**3º ano**
- ⭐ Nível 1: Have / Has (Ter); Can / Can't (Saber, conseguir); There is / There are (Há)
- 🔥 Nível 2: Where is it? in, on, under… (Lugares); Plurals (Plurais); This, That, These, Those (Este, aquele…)
- 👑 Nível 3: What time is it? (Que horas são?); My Day (Minha rotina); Reading: my day and my room (Leitura)

**4º ano**
- ⭐ Nível 1: Simple Present (Presente simples); Always, Never… (Frequência); Wh- Questions (Perguntas)
- 🔥 Nível 2: Do / Does (Perguntas e negativas); Present Continuous (Agora); Hobbies and Sports (Hobbies)
- 👑 Nível 3: My, His, Her… and 's (Possessivos); Places in Town (A cidade); Reading: Mia and my town (Leitura)

**5º ano**
- ⭐ Nível 1: Past Simple: -ed verbs (Passado regular); Irregular Verbs (Verbos irregulares); Was / Were (Passado do be)
- 🔥 Nível 2: Did / Didn't (Perguntas no passado); Will and Going to (Futuro); Comparatives and Superlatives (Comparar)
- 👑 Nível 3: Some, Any, Much, Many (Quantidades); Directions (Direções); Reading: past and future (Leitura)

**6º ano**
- ⭐ Nível 1: Present Perfect (Já fez, nunca fez); Should, Must, Have to, Can, May (Modais); If… will… (Primeira condicional)
- 🔥 Nível 2: Phrasal Verbs (Verbos com palavrinha); Word Order (Ordem das palavras); In, On, At: time (Preposições de tempo)
- 👑 Nível 3: Idioms (Expressões); Reading: Kenji and the cookies (Leitura); 6th Grade Review (Revisão do 6º ano)

## Avisos honestos

- Cada fase sorteia a sessão (15 a 25 questões em Matemática, 20 nas demais) de um banco de 2× o tamanho; as fases com banco pequeno repetem mais rápido. Dá para ampliá-los sem mexer em código de tela: basta acrescentar linhas nos arquivos de `src/subjects/`.
- Os 1.026 kanji foram conferidos contra o KANJIDIC2/JMdict (série, leituras on/kun e palavras de exemplo): sem divergências.
- Nas dicas de leitura do Kokugo o rōmaji é Hepburn (shi, chi, tsu); a escola japonesa ensina kunrei-shiki (si, ti, tu) no 3º ano — a aula de ローマ字 explica a diferença.
