// professorRules.js — regras de série/idade/tópico do Professor Virtual.
// CommonJS puro, sem dependências: é carregado tanto pelo servidor (require)
// quanto pelo app (import via esbuild). Tipos em `professorRules.d.ts`.
//
// Papel deste módulo: dizer o que PODE e o que NÃO PODE aparecer em um
// exercício de cada série/tópico/nível, e validar com rigor qualquer
// exercício vindo do LLM antes de mostrá-lo a uma criança.

"use strict";

// ---------------------------------------------------------------------------
// Currículo / regras por tópico
// ---------------------------------------------------------------------------

/**
 * Cria a regra de um tópico.
 * flags: "v" = variáveis/álgebra, "d" = decimais, "f" = frações, "n" = negativos.
 */
function R(topic, kind, flags, numberCap, guidance, example) {
  return {
    topic: topic,
    grade: 0, // preenchido por reg()
    kind: kind,
    allowsVariables: flags.indexOf("v") >= 0,
    allowsDecimals: flags.indexOf("d") >= 0,
    allowsFractions: flags.indexOf("f") >= 0,
    allowsNegatives: flags.indexOf("n") >= 0,
    numberCap: numberCap,
    guidance: guidance,
    example: example,
  };
}

var TOPIC_RULES = {};

function reg(grade, rules) {
  for (var i = 0; i < rules.length; i++) {
    var rule = rules[i];
    rule.grade = grade;
    rule.topicIndex = i;
    TOPIC_RULES["g" + grade + "t" + i] = rule;
  }
}

reg(1, [
  R(
    "Números até 100",
    "contagem",
    "",
    [50, 100, 100],
    "Trabalhe contagem, antecessor e sucessor, comparação (maior/menor) e dezenas até 100. Só números inteiros positivos, nada de contas armadas nem de álgebra.",
    {
      prompt: "Qual número vem logo depois de 47?",
      answer: "48",
      choices: ["48", "49", "46", "57"],
      steps: ["Depois de 47 contamos mais 1: 47, 48."],
    },
  ),
  R(
    "Adição e subtração simples",
    "adicao",
    "",
    [20, 50, 100],
    "Somas e subtrações sem reagrupamento, com resultado positivo. Use histórias curtas do dia a dia (brinquedos, frutas, figurinhas).",
    {
      prompt: "Ana tinha 6 figurinhas e ganhou mais 3. Com quantas ela ficou?",
      answer: "9",
      choices: ["9", "8", "10", "7"],
      steps: ["Comece em 6 e conte mais 3: 7, 8, 9."],
    },
  ),
  R(
    "Formas geométricas básicas",
    "geometria",
    "",
    [20, 20, 20],
    "Reconhecer círculo, quadrado, triângulo e retângulo e contar lados e cantos. Nada de área, perímetro ou medidas.",
    {
      prompt: "Uma figura fechada tem 3 lados e 3 cantos. Que figura é essa?",
      answer: "Triângulo",
      choices: ["Triângulo", "Quadrado", "Círculo", "Retângulo"],
      steps: ["A figura de 3 lados e 3 cantos é o triângulo."],
    },
  ),
  R(
    "Horas em ponto",
    "horas",
    "",
    [12, 12, 24],
    "Ler horas cheias e meias horas no relógio de ponteiros. Fale do ponteiro pequeno (hora) e do grande (minutos). Nada de contas com minutos quebrados.",
    {
      prompt: "No relógio, o ponteiro pequeno está no 4 e o grande no 12. Que horas são?",
      answer: "4 horas",
      choices: ["4 horas", "12 horas", "5 horas", "3 horas"],
      steps: ["O ponteiro pequeno mostra a hora: 4 horas."],
    },
  ),
]);

reg(2, [
  R(
    "Adição e subtração com reagrupamento",
    "adicao",
    "",
    [100, 1000, 1000],
    "Somas e subtrações com o 'vai um' e o empréstimo, com dois ou três algarismos. O resultado nunca pode ser negativo.",
    {
      prompt: "Quanto é 27 + 15?",
      answer: "42",
      choices: ["42", "32", "43", "41"],
      steps: ["7 + 5 dá 12: escreva 2 e leve 1.", "2 + 1 e mais 1 dá 4, então 42."],
    },
  ),
  R(
    "Tabuada (2 a 5)",
    "multiplicacao",
    "",
    [50, 50, 100],
    "Multiplicações só com os fatores 2, 3, 4 e 5, apresentadas como soma de parcelas iguais ou grupos de objetos.",
    {
      prompt: "Quanto é 4 × 3?",
      answer: "12",
      choices: ["12", "10", "14", "9"],
      steps: ["4 × 3 é somar 4 três vezes: 4, 8, 12."],
    },
  ),
  R(
    "Comprimento e massa",
    "medidas",
    "",
    [100, 1000, 1000],
    "Comparar e somar medidas inteiras em cm, m, g e kg. Sem vírgula e sem conversão complicada de unidade.",
    {
      prompt: "Uma fita tem 45 cm e outra tem 30 cm. Juntas, quantos centímetros elas têm?",
      answer: "75 cm",
      choices: ["75 cm", "70 cm", "85 cm", "15 cm"],
      steps: ["Some as duas medidas: 45 + 30 dá 75."],
    },
  ),
  R(
    "Figuras planas",
    "geometria",
    "",
    [20, 50, 100],
    "Identificar e comparar figuras planas contando lados, cantos e lados iguais. Nada de fórmulas.",
    {
      prompt: "Uma figura plana tem 4 lados iguais e 4 cantos retos. Que figura é essa?",
      answer: "Quadrado",
      choices: ["Quadrado", "Retângulo", "Triângulo", "Círculo"],
      steps: ["O quadrado tem 4 lados iguais e 4 cantos."],
    },
  ),
]);

reg(3, [
  R(
    "Multiplicação e divisão",
    "multiplicacao",
    "",
    [100, 500, 1000],
    "Multiplicação até a tabuada do 10 e divisão exata (sem resto). Use o sinal ÷ para dividir, nunca a barra.",
    {
      prompt: "Quanto é 24 ÷ 6?",
      answer: "4",
      choices: ["4", "6", "3", "8"],
      steps: ["Procure o número que multiplicado por 6 dá 24.", "Como 6 × 4 dá 24, o resultado é 4."],
    },
  ),
  R(
    "Frações simples",
    "fracao",
    "f",
    [12, 20, 50],
    "Frações de denominador pequeno (2, 3, 4, 5, 6, 8) ligadas a partes de uma pizza, barra ou bolo. Escreva a fração como 3/4.",
    {
      prompt: "Uma pizza foi dividida em 4 partes iguais e João comeu 3. Que fração da pizza ele comeu?",
      answer: "3/4",
      choices: ["3/4", "1/4", "4/3", "2/4"],
      steps: ["Em cima vai o que foi comido e embaixo o total de partes.", "Então a fração é 3/4."],
    },
  ),
  R(
    "Perímetro",
    "medidas",
    "",
    [100, 500, 1000],
    "Perímetro de quadrados, retângulos e triângulos somando os lados, sempre com medidas inteiras em cm ou m.",
    {
      prompt: "Um quadrado tem lados de 7 cm. Qual é o perímetro dele?",
      answer: "28 cm",
      choices: ["28 cm", "14 cm", "21 cm", "35 cm"],
      steps: ["Perímetro é a soma dos 4 lados.", "7 × 4 dá 28, então 28 cm."],
    },
  ),
  R(
    "Calendário e horas",
    "calendario",
    "",
    [60, 365, 365],
    "Dias da semana, meses, dias do mês e leitura de horas com minutos de 5 em 5. Pode citar o ano em datas.",
    {
      prompt: "Em 2026, o mês de março começa num domingo. Quantos dias tem o mês de março?",
      answer: "31 dias",
      choices: ["31 dias", "30 dias", "28 dias", "29 dias"],
      steps: ["Março é um dos meses de 31 dias."],
    },
  ),
]);

reg(4, [
  R(
    "Multiplicação e divisão com números grandes",
    "multiplicacao",
    "",
    [1000, 10000, 100000],
    "Multiplicação de três algarismos por um e divisão com dois algarismos no divisor. Mostre a conta por partes.",
    {
      prompt: "Quanto é 123 × 4?",
      answer: "492",
      choices: ["492", "482", "412", "496"],
      steps: ["4 × 3 dá 12, 4 × 20 dá 80 e 4 × 100 dá 400.", "400 + 80 + 12 dá 492."],
    },
  ),
  R(
    "Frações e decimais",
    "fracao_decimal",
    "df",
    [100, 1000, 1000],
    "Converter frações simples em decimais e comparar os dois. Use vírgula nos decimais, como 0,75.",
    {
      prompt: "Escreva a fração 3/4 na forma decimal.",
      answer: "0,75",
      choices: ["0,75", "0,34", "7,5", "0,45"],
      steps: ["Divida 3 por 4.", "O resultado é 0,75."],
    },
  ),
  R(
    "Ângulos",
    "geometria",
    "",
    [360, 360, 360],
    "Reconhecer e medir ângulos reto, agudo e obtuso, sempre em graus inteiros com o símbolo °.",
    {
      prompt: "Um ângulo reto mede 90°. Quanto mede a metade de um ângulo reto?",
      answer: "45°",
      choices: ["45°", "30°", "60°", "90°"],
      steps: ["A metade de 90° é 45°."],
    },
  ),
  R(
    "Área de figuras",
    "medidas",
    "",
    [100, 1000, 10000],
    "Área de quadrados e retângulos multiplicando base por altura, com medidas inteiras e resposta em cm² ou m².",
    {
      prompt: "Um retângulo tem 8 cm de base e 5 cm de altura. Qual é a área dele?",
      answer: "40 cm²",
      choices: ["40 cm²", "13 cm²", "26 cm²", "45 cm²"],
      steps: ["Multiplique a base pela altura.", "8 × 5 dá 40, então 40 cm²."],
    },
  ),
]);

reg(5, [
  R(
    "Operações com decimais",
    "decimal",
    "d",
    [100, 1000, 10000],
    "Somar, subtrair e multiplicar decimais com até duas casas, alinhando a vírgula. Resultados sempre positivos.",
    {
      prompt: "Quanto é 2,5 + 1,75?",
      answer: "4,25",
      choices: ["4,25", "3,25", "4,15", "4,35"],
      steps: ["Alinhe as vírgulas e complete com zero: 2,50 e 1,75.", "Somando, dá 4,25."],
    },
  ),
  R(
    "Frações (soma, subtração, multiplicação, divisão)",
    "fracao",
    "f",
    [50, 100, 500],
    "Operações com frações de denominadores pequenos, iguais ou fáceis de igualar. Escreva as frações como 3/4.",
    {
      prompt: "Quanto é 1/4 + 2/4?",
      answer: "3/4",
      choices: ["3/4", "2/8", "3/8", "1/2"],
      steps: ["Os denominadores já são iguais, então some só os numeradores.", "1 mais 2 dá 3, então 3/4."],
    },
  ),
  R(
    "Volume",
    "medidas",
    "d",
    [1000, 10000, 100000],
    "Volume de blocos retangulares multiplicando as três medidas, e capacidade em mL e L. Resposta com unidade.",
    {
      prompt: "Uma caixa tem arestas de 3 cm, 4 cm e 5 cm. Qual é o volume dela?",
      answer: "60 cm³",
      choices: ["60 cm³", "12 cm³", "20 cm³", "45 cm³"],
      steps: ["Multiplique as três medidas.", "3 × 4 × 5 dá 60, então 60 cm³."],
    },
  ),
  R(
    "Porcentagem básica",
    "porcentagem",
    "d",
    [1000, 10000, 100000],
    "Porcentagens fáceis (10%, 20%, 25%, 50%) de números redondos, ligadas a descontos e partes de um total.",
    {
      prompt: "Quanto é 10% de 250?",
      answer: "25",
      choices: ["25", "20", "35", "50"],
      steps: ["Tirar 10% é dividir por 10.", "250 ÷ 10 dá 25."],
    },
  ),
]);

reg(6, [
  R(
    "Razão e proporção",
    "proporcao",
    "df",
    [100, 1000, 10000],
    "Razão entre duas quantidades e regra de três simples com números inteiros, em receitas, mapas e velocidade.",
    {
      prompt: "Numa receita, para cada 2 xícaras de farinha usa-se 1 de açúcar. Para 6 xícaras de farinha, quantas de açúcar?",
      answer: "3",
      choices: ["3", "2", "4", "6"],
      steps: ["6 dividido por 2 dá 3, ou seja, a receita foi triplicada.", "Então use 1 × 3, que dá 3 xícaras."],
    },
  ),
  R(
    "Porcentagem",
    "porcentagem",
    "d",
    [1000, 10000, 100000],
    "Descontos, acréscimos e porcentagem de um valor em reais. Pode usar decimais com duas casas.",
    {
      prompt: "Uma camiseta de 80 reais teve 25% de desconto. Qual é o valor do desconto?",
      answer: "20 reais",
      choices: ["20 reais", "25 reais", "15 reais", "60 reais"],
      steps: ["25% é a quarta parte do valor.", "80 ÷ 4 dá 20, então 20 reais."],
    },
  ),
  R(
    "Área do círculo",
    "geometria",
    "d",
    [1000, 10000, 100000],
    "Área e comprimento do círculo usando π aproximado por 3 ou 3,14, com raio inteiro pequeno.",
    {
      prompt: "Um círculo tem raio de 5 cm. Usando π igual a 3, qual é a área aproximada?",
      answer: "75 cm²",
      choices: ["75 cm²", "30 cm²", "78 cm²", "25 cm²"],
      steps: ["A área do círculo é π vezes o raio vezes o raio.", "3 × 5 × 5 dá 75, então 75 cm²."],
    },
  ),
  R(
    "Introdução à álgebra",
    "algebra",
    "v",
    [100, 1000, 10000],
    "Primeiras equações com uma incógnita simples, do tipo x + a = b ou a × x = b, sempre com solução inteira positiva.",
    {
      prompt: "Se x + 4 = 9, qual é o valor de x?",
      answer: "5",
      choices: ["5", "4", "13", "6"],
      steps: ["Tire 4 dos dois lados da igualdade.", "Sobra x igual a 5."],
    },
  ),
]);

reg(7, [
  R(
    "Números inteiros e racionais",
    "inteiros",
    "dfn",
    [100, 1000, 10000],
    "Operações com números positivos e negativos e com racionais em forma de fração ou decimal. Explique a regra de sinais.",
    {
      prompt: "Quanto é (-7) + 12?",
      answer: "5",
      choices: ["5", "-5", "19", "-19"],
      steps: ["Subtraia os módulos: 12 menos 7 dá 5.", "O sinal é o do número de maior módulo, que é positivo."],
    },
  ),
  R(
    "Expressões algébricas",
    "algebra",
    "vdfn",
    [100, 1000, 10000],
    "Reduzir termos semelhantes, usar propriedade distributiva e calcular o valor numérico de expressões com x e y.",
    {
      prompt: "Simplifique a expressão 3x + 2x.",
      answer: "5x",
      choices: ["5x", "6x", "5", "2x"],
      steps: ["Some os coeficientes dos termos semelhantes: 3 mais 2 dá 5.", "O resultado é 5x."],
    },
  ),
  R(
    "Equações do 1º grau",
    "equacao",
    "vdfn",
    [100, 1000, 10000],
    "Equações do primeiro grau com uma incógnita, resolvidas passo a passo isolando x. Solução inteira ou fracionária simples.",
    {
      prompt: "Resolva a equação 2x + 9 = 11. Qual é o valor de x?",
      answer: "1",
      choices: ["1", "2", "10", "20"],
      steps: ["Tire 9 dos dois lados: sobra 2x igual a 2.", "Divida os dois lados por 2: x igual a 1."],
    },
  ),
  R(
    "Proporcionalidade e gráficos",
    "proporcao",
    "vdfn",
    [1000, 10000, 100000],
    "Grandezas diretamente e inversamente proporcionais, constante de proporcionalidade e leitura de gráficos e tabelas.",
    {
      prompt: "Duas grandezas são diretamente proporcionais. Quando a primeira vale 3, a segunda vale 12. Quanto vale a segunda quando a primeira vale 5?",
      answer: "20",
      choices: ["20", "15", "25", "17"],
      steps: ["A constante é 12 dividido por 3, que dá 4.", "Multiplique 5 por 4, o que dá 20."],
    },
  ),
]);

reg(8, [
  R(
    "Sistemas de equações do 1º grau",
    "sistema",
    "vdfn",
    [100, 1000, 10000],
    "Sistemas de duas equações com duas incógnitas, resolvidos por substituição ou adição, com solução inteira.",
    {
      prompt: "No sistema formado por x + y = 10 e x - y = 4, qual é o valor de x?",
      answer: "7",
      choices: ["7", "3", "6", "5"],
      steps: ["Somando as duas equações some o y e sobra 2x igual a 14.", "Divida por 2: x igual a 7."],
    },
  ),
  R(
    "Funções do 1º grau",
    "funcao",
    "vdfn",
    [100, 1000, 10000],
    "Função afim: calcular imagens, achar a raiz e reconhecer coeficiente angular e linear.",
    {
      prompt: "Na função f(x) = 2x + 3, qual é o valor de f(4)?",
      answer: "11",
      choices: ["11", "9", "14", "8"],
      steps: ["Troque x por 4: fica 2 × 4 mais 3.", "8 mais 3 dá 11."],
    },
  ),
  R(
    "Congruência de triângulos",
    "geometria",
    "dn",
    [180, 1000, 10000],
    "Casos de congruência e propriedade de que lados e ângulos correspondentes são iguais. Sem álgebra.",
    {
      prompt: "Dois triângulos são congruentes. Um lado de um deles mede 8 cm. Quanto mede o lado correspondente do outro?",
      answer: "8 cm",
      choices: ["8 cm", "4 cm", "16 cm", "10 cm"],
      steps: ["Em figuras congruentes os lados correspondentes têm a mesma medida.", "Logo o lado mede 8 cm."],
    },
  ),
  R(
    "Probabilidade básica",
    "probabilidade",
    "dfn",
    [100, 1000, 10000],
    "Probabilidade de eventos simples com dados, moedas e sorteios, escrita como fração ou porcentagem.",
    {
      prompt: "Ao lançar um dado de 6 faces, qual é a probabilidade de sair o número 3?",
      answer: "1/6",
      choices: ["1/6", "1/5", "1/3", "1/2"],
      steps: ["Há 1 caso favorável entre 6 casos possíveis.", "A probabilidade é 1/6."],
    },
  ),
]);

reg(9, [
  R(
    "Equações do 2º grau",
    "equacao_2grau",
    "vdfn",
    [100, 1000, 10000],
    "Equações do segundo grau resolvidas por fatoração ou por Bhaskara, com raízes inteiras sempre que possível.",
    {
      prompt: "Resolva a equação x² - 5x + 6 = 0. Qual é a maior raiz?",
      answer: "3",
      choices: ["3", "2", "6", "5"],
      steps: ["Procure dois números cuja soma é 5 e o produto é 6: são 2 e 3.", "As raízes são 2 e 3, e a maior é 3."],
    },
  ),
  R(
    "Funções quadráticas (y=ax²)",
    "funcao",
    "vdfn",
    [1000, 10000, 100000],
    "Função quadrática do tipo y igual a a vezes x ao quadrado: calcular pontos, reconhecer concavidade e o vértice na origem.",
    {
      prompt: "Na função y = 2x², qual é o valor de y quando x vale 3?",
      answer: "18",
      choices: ["18", "12", "36", "9"],
      steps: ["Primeiro eleve ao quadrado: 3 ao quadrado dá 9.", "Depois multiplique por 2, o que dá 18."],
    },
  ),
  R(
    "Teorema de Pitágoras",
    "geometria",
    "dnv",
    [1000, 10000, 100000],
    "Aplicar o teorema de Pitágoras em triângulos retângulos, de preferência com ternos pitagóricos (3, 4, 5 ou 6, 8, 10).",
    {
      prompt: "Um triângulo retângulo tem catetos de 3 cm e 4 cm. Quanto mede a hipotenusa?",
      answer: "5 cm",
      choices: ["5 cm", "7 cm", "6 cm", "12 cm"],
      steps: ["Some os quadrados dos catetos: 9 mais 16 dá 25.", "A raiz de 25 é 5, então √25 dá 5 cm."],
    },
  ),
  R(
    "Semelhança de figuras",
    "geometria",
    "dfn",
    [1000, 10000, 100000],
    "Figuras semelhantes, razão de semelhança e lados proporcionais. Pode usar decimais com uma casa.",
    {
      prompt: "Dois triângulos são semelhantes com razão 2. Se um lado do menor mede 5 cm, quanto mede o lado correspondente do maior?",
      answer: "10 cm",
      choices: ["10 cm", "7 cm", "15 cm", "2,5 cm"],
      steps: ["Multiplique a medida do menor pela razão de semelhança.", "5 × 2 dá 10, então 10 cm."],
    },
  ),
]);

reg(10, [
  R(
    "Funções quadráticas avançadas",
    "funcao",
    "vdfn",
    [1000, 10000, 100000],
    "Vértice, valor máximo ou mínimo, raízes e estudo do sinal da função quadrática completa.",
    {
      prompt: "Qual é o valor mínimo da função y = x² - 4x + 7?",
      answer: "3",
      choices: ["3", "4", "7", "2"],
      steps: ["O vértice acontece em x igual a 2.", "Substituindo, 4 menos 8 mais 7 dá 3."],
    },
  ),
  R(
    "Números complexos básicos",
    "complexos",
    "vdfn",
    [1000, 10000, 100000],
    "Unidade imaginária, forma algébrica, soma, subtração e multiplicação simples de números complexos.",
    {
      prompt: "Some os números complexos (3 + 2i) e (1 + 5i).",
      answer: "4 + 7i",
      choices: ["4 + 7i", "4 + 10i", "3 + 7i", "2 + 3i"],
      steps: ["Some as partes reais: 3 mais 1 dá 4.", "Some as partes imaginárias: 2 mais 5 dá 7."],
    },
  ),
  R(
    "Trigonometria (razões)",
    "trigonometria",
    "vdfn",
    [1000, 10000, 100000],
    "Seno, cosseno e tangente no triângulo retângulo e ângulos notáveis de 30°, 45° e 60°.",
    {
      prompt: "Num triângulo retângulo, o cateto oposto mede 3 cm e a hipotenusa mede 5 cm. Qual é o seno desse ângulo?",
      answer: "3/5",
      choices: ["3/5", "4/5", "5/3", "3/4"],
      steps: ["O seno é o cateto oposto dividido pela hipotenusa.", "Logo o seno vale 3/5."],
    },
  ),
  R(
    "Sequências (PA e PG)",
    "sequencia",
    "vdfn",
    [10000, 100000, 1000000],
    "Progressões aritméticas e geométricas: achar a razão, o próximo termo, o termo geral e somas curtas.",
    {
      prompt: "Na progressão aritmética 3, 7, 11, 15, qual é o próximo termo?",
      answer: "19",
      choices: ["19", "18", "20", "23"],
      steps: ["A razão da progressão é 4.", "15 mais 4 dá 19."],
    },
  ),
]);

reg(11, [
  R(
    "Funções exponenciais e logarítmicas",
    "exponencial",
    "vdfn",
    [10000, 100000, 1000000],
    "Equações exponenciais simples e logaritmos em bases 2, 3 e 10, com resultado inteiro.",
    {
      prompt: "Qual é o valor do logaritmo de 8 na base 2?",
      answer: "3",
      choices: ["3", "2", "4", "8"],
      steps: ["Procure o expoente que leva 2 até 8.", "Como 2 elevado a 3 dá 8, o logaritmo é 3."],
    },
  ),
  R(
    "Lei dos senos e cossenos",
    "trigonometria",
    "vdfn",
    [1000, 10000, 100000],
    "Aplicar a lei dos senos e a lei dos cossenos em triângulos quaisquer, com ângulos notáveis.",
    {
      prompt: "Num triângulo, dois lados medem 5 cm e 8 cm e o ângulo entre eles é 60°. Qual é o quadrado do terceiro lado?",
      answer: "49",
      choices: ["49", "89", "129", "39"],
      steps: ["Os quadrados dos lados somam 25 mais 64, que dá 89.", "Tirando 2 × 5 × 8 × 0,5, que dá 40, sobra 49."],
    },
  ),
  R(
    "Vetores",
    "vetores",
    "vdfn",
    [1000, 10000, 100000],
    "Vetores no plano: soma, subtração, multiplicação por escalar e módulo, usando coordenadas inteiras.",
    {
      prompt: "Some os vetores de coordenadas (3, 4) e (1, 2). Qual é o vetor resultante?",
      answer: "(4, 6)",
      choices: ["(4, 6)", "(3, 8)", "(2, 2)", "(4, 8)"],
      steps: ["Some coordenada a coordenada.", "3 mais 1 dá 4 e 4 mais 2 dá 6."],
    },
  ),
  R(
    "Estatística",
    "estatistica",
    "vdfn",
    [10000, 100000, 1000000],
    "Média, mediana, moda e leitura de tabelas e gráficos, com conjuntos pequenos de dados.",
    {
      prompt: "Qual é a média aritmética dos números 4, 6, 8 e 10?",
      answer: "7",
      choices: ["7", "6", "8", "9"],
      steps: ["Some os quatro valores: o total é 28.", "Divida 28 por 4, o que dá 7."],
    },
  ),
]);

reg(12, [
  R(
    "Limites e derivadas",
    "calculo",
    "vdfn",
    [10000, 100000, 1000000],
    "Limites simples e derivadas de polinômios pela regra do tombo. Mostre a regra aplicada termo a termo.",
    {
      prompt: "Qual é a derivada da função f(x) = x² + 3x?",
      answer: "2x + 3",
      choices: ["2x + 3", "x + 3", "2x", "3x + 2"],
      steps: ["A derivada de x² é 2x.", "A derivada de 3x é 3, então fica 2x + 3."],
    },
  ),
  R(
    "Integrais simples",
    "calculo",
    "vdfn",
    [10000, 100000, 1000000],
    "Integrais indefinidas de polinômios e integrais definidas fáceis. Não esqueça a constante C nas indefinidas.",
    {
      prompt: "Qual é a integral indefinida de 2x em relação a x?",
      answer: "x² + C",
      choices: ["x² + C", "2x² + C", "x + C", "2 + C"],
      steps: ["Aumente o expoente em 1 e divida pelo novo expoente.", "Assim 2x vira x², mais a constante C."],
    },
  ),
  R(
    "Números complexos avançados",
    "complexos",
    "vdfn",
    [10000, 100000, 1000000],
    "Módulo, conjugado, divisão e forma trigonométrica dos números complexos.",
    {
      prompt: "Qual é o módulo do número complexo 3 + 4i?",
      answer: "5",
      choices: ["5", "7", "4", "25"],
      steps: ["O módulo é a raiz da soma dos quadrados: 9 mais 16 dá 25.", "E √25 dá 5."],
    },
  ),
  R(
    "Probabilidade e combinatória",
    "combinatoria",
    "vdfn",
    [10000, 100000, 1000000],
    "Princípio multiplicativo, permutações, combinações e probabilidade em espaços finitos.",
    {
      prompt: "De quantas maneiras diferentes 4 pessoas podem formar uma fila?",
      answer: "24",
      choices: ["24", "12", "16", "4"],
      steps: ["Multiplique as escolhas: 4 × 3 × 2 × 1.", "O resultado é 24."],
    },
  ),
]);

// ---------------------------------------------------------------------------
// Idade, nível e caps
// ---------------------------------------------------------------------------

var MIN_LEVEL = 1;
var MAX_LEVEL = 3;

function clampGrade(grade) {
  var g = Math.round(Number(grade));
  if (!isFinite(g)) return 1;
  return g < 1 ? 1 : g > 12 ? 12 : g;
}

function clampTopic(topicIndex) {
  var t = Math.round(Number(topicIndex));
  if (!isFinite(t)) return 0;
  return t < 0 ? 0 : t > 3 ? 3 : t;
}

function clampLevel(level) {
  var lv = Number(level);
  if (!isFinite(lv)) return MIN_LEVEL;
  return lv < MIN_LEVEL ? MIN_LEVEL : lv > MAX_LEVEL ? MAX_LEVEL : lv;
}

/** índice 0/1/2 do bucket de nível (1.0-1.49 / 1.5-2.49 / 2.5-3.0) */
function bucketIndex(level) {
  return Math.round(clampLevel(level)) - 1;
}

/** Idade típica japonesa: 1º ano do Shougakkou tem 7 anos. */
function typicalAgeFor(grade) {
  return clampGrade(grade) + 6;
}

/** Trava de nível pela idade real do aluno (data de nascimento no perfil). */
function maxLevelForAge(age, grade) {
  var typical = typicalAgeFor(grade);
  var a = Number(age);
  if (!isFinite(a) || a <= 0) a = typical;
  var d = Math.floor(a) - typical;
  var level = d <= -2 ? 1 : d === -1 ? 1.5 : d === 0 ? 2.5 : 3;
  return clampLevel(level);
}

/** Maior cap da série no bucket pedido — guarda grossa quando o tópico é desconhecido. */
function numberCapFor(grade, level) {
  var g = clampGrade(grade);
  var i = bucketIndex(level);
  var cap = 0;
  for (var t = 0; t < 4; t++) {
    var c = TOPIC_RULES["g" + g + "t" + t].numberCap[i];
    if (c > cap) cap = c;
  }
  return cap;
}

function ruleFor(grade, topicIndex) {
  return TOPIC_RULES["g" + clampGrade(grade) + "t" + clampTopic(topicIndex)];
}

function gradeLabelFor(grade) {
  var g = clampGrade(grade);
  if (g <= 6) return g + "º ano do Shougakkou";
  if (g <= 9) return g - 6 + "º ano do Chuugakkou";
  return g - 9 + "º ano do Colegial";
}

function tierNameFor(level) {
  var lv = clampLevel(level);
  return lv < 1.5 ? "fundamentos" : lv < 2.5 ? "desafio" : "mestre";
}

// ---------------------------------------------------------------------------
// Validação
// ---------------------------------------------------------------------------

// Texto-lixo / meta / recusa do modelo.
var JUNK_TERMS = [
  "exercício offline",
  "exercicio offline",
  "professor local",
  "indisponível",
  "indisponivel",
  "como assistente",
  "as an ai",
  "instruções:",
  "instrucoes:",
  "desculpe",
  "não posso",
  "nao posso",
  "<script",
];

// Lista curta e conservadora: só o que não aparece em português.
var ENGLISH_TERMS = [" the ", " you should", "exercise for", "please ", " and the "];

// Pergunta sem resposta única: múltipla escolha exige valor exato.
var VAGUE_TERMS = [
  "mais próximo",
  "mais proximo",
  "aproximadamente",
  "cerca de",
  "por volta de",
  "quase ",
  "mais ou menos",
  "algum número",
  "qualquer número",
];

// Conta com o resultado já declarado no enunciado: "5 × 4 é 20", "12 ÷ 4 = 3".
var RE_STATED_RESULT = /\d\s*[+\-−×x*÷:/]\s*\d+(?:[.,]\d+)?\s*(?:=|é|eh|equivale a|resulta em|d[áa])\s*\d/i;

// Uma letra solta grudada num operador ("2x + 9", "y = 3").
var RE_VAR_OP_G = /(^|[^a-zà-ú])([a-z])\s*[+\-*/=]/gi;
// Variável de verdade ("2x + 9", "y = 3") — e não unidade depois de número ("1 L = 1000 mL", "3 m = 300 cm").
var RE_VAR_OP = {
  test: function (text) {
    RE_VAR_OP_G.lastIndex = 0;
    var m;
    while ((m = RE_VAR_OP_G.exec(text)) !== null) {
      var before = text.slice(0, m.index + m[1].length);
      if (/\d\s+$/.test(before)) continue; // número, espaço, letra: unidade de medida
      return true;
    }
    return false;
  },
};
var RE_EQ_VAR = /=\s*[a-z](\s|$)/i;
// Potência de variável: "x²" sim, "cm²" não (letra colada em outra letra é unidade).
var RE_POWER = /(^|[^a-zà-ú])[xyzabn]\s*[²³]/i;
var RE_CARET = /[a-z0-9)]\s*\^/i;
var RE_FUNC = /\b[a-z]\s*\(\s*[a-z]\s*\)/i;
var RE_LOG = /\b(log|ln)\b/i;
var RE_LIM = /\blim\b/i;
var RE_DERIV = /d\s*\/\s*d[a-z]|∂|f\s*'/i;
var RE_INTEGRAL = /∫/;
var RE_SQRT = /√/;
var RE_TRIG = /\b(sen|sin|cos|tg|tan|cotg|sec|cossec)\s*[(\d]/i;

var RE_FRACTION = /\d\s*\/\s*\d/;
var RE_DECIMAL = /\d[.,]\d/;
var RE_NUMBER = /\d+(?:[.,]\d+)?/g;
var RE_THOUSANDS = /^\d{1,3}(?:\.\d{3})+$/;

function bad(reason) {
  return { ok: false, reason: reason };
}

function containsAny(lowerText, terms) {
  for (var i = 0; i < terms.length; i++) {
    if (lowerText.indexOf(terms[i]) >= 0) return terms[i];
  }
  return null;
}

/**
 * Detecta número negativo de verdade, sem confundir com subtração:
 * "9 - 4" é conta, "= -5" e "de -3 graus" são negativos.
 */
function hasNegativeNumber(text) {
  for (var i = 0; i < text.length; i++) {
    var ch = text.charAt(i);
    if (ch !== "-" && ch !== "−") continue;
    var j = i + 1;
    while (j < text.length && text.charAt(j) === " ") j++;
    var next = text.charAt(j);
    if (j >= text.length || next < "0" || next > "9") continue;
    var k = i - 1;
    while (k >= 0 && text.charAt(k) === " ") k--;
    if (k < 0) return true;
    var prev = text.charAt(k);
    if (prev >= "0" && prev <= "9") continue; // subtração
    if (prev === ")" || prev === "%" || prev === "°" || prev === "²" || prev === "³") continue;
    return true;
  }
  return false;
}

/** Números do texto, com o valor absoluto já resolvido. Anos são pulados em calendário. */
function overCap(text, cap, allowYears) {
  RE_NUMBER.lastIndex = 0;
  var m;
  while ((m = RE_NUMBER.exec(text)) !== null) {
    var token = m[0];
    var value;
    if (RE_THOUSANDS.test(token)) value = Number(token.split(".").join(""));
    else value = Number(token.replace(",", "."));
    if (!isFinite(value)) continue;
    if (allowYears && token.length === 4 && token.indexOf(",") < 0 && token.indexOf(".") < 0 && value >= 1900 && value <= 2200) {
      continue;
    }
    if (value > cap) return value;
  }
  return null;
}

function validateExercise(ex, grade, topicIndex, level) {
  if (!ex || typeof ex !== "object") return bad("exercício ausente");

  var prompt = typeof ex.prompt === "string" ? ex.prompt.trim() : "";
  if (!prompt) return bad("enunciado vazio");

  var answer = typeof ex.answer === "string" ? ex.answer.trim() : "";
  if (!answer) return bad("resposta vazia");

  if (!Array.isArray(ex.choices)) return bad("alternativas ausentes");
  if (ex.choices.length < 4 || ex.choices.length > 5) return bad("precisa de 4 ou 5 alternativas");
  var choices = [];
  for (var i = 0; i < ex.choices.length; i++) {
    var c = ex.choices[i];
    if (typeof c !== "string" || !c.trim()) return bad("alternativa vazia");
    var trimmed = c.trim();
    if (choices.indexOf(trimmed) >= 0) return bad("alternativas repetidas");
    choices.push(trimmed);
  }
  if (choices.indexOf(answer) < 0) return bad("a resposta não está entre as alternativas");

  if (!Array.isArray(ex.steps) || ex.steps.length < 1 || ex.steps.length > 3) {
    return bad("precisa de 1 a 3 passos de explicação");
  }
  var steps = [];
  for (var s = 0; s < ex.steps.length; s++) {
    var st = ex.steps[s];
    if (typeof st !== "string" || !st.trim()) return bad("passo de explicação vazio");
    steps.push(st.trim());
  }

  if (prompt.length < 8) return bad("enunciado curto demais");
  if (prompt.length > 240) return bad("enunciado longo demais");
  if (!/\d/.test(prompt)) return bad("enunciado sem nenhum número");

  // A IA local gera pergunta vaga ("qual ângulo agudo mais próximo de 90°?"):
  // exercício de múltipla escolha precisa de UMA resposta exata.
  var vague = containsAny(prompt.toLowerCase(), VAGUE_TERMS);
  if (vague) return bad('enunciado vago ("' + vague.trim() + '"): a resposta precisa ser exata');

  // "Quantas vezes 5 × 4 é 20?": o enunciado já mostra o resultado da conta que
  // ele pergunta — não avalia nada. Tópicos algébricos ficam de fora: ali
  // mostrar "2x + 5 = 17" é o exercício.
  if (!ruleFor(grade, topicIndex).allowsVariables && RE_STATED_RESULT.test(prompt)) {
    return bad("o enunciado já mostra o resultado da conta");
  }

  var body = prompt + " ⟂ " + answer + " ⟂ " + choices.join(" ⟂ ") + " ⟂ " + steps.join(" ⟂ ");
  var lower = body.toLowerCase();

  var junk = containsAny(lower, JUNK_TERMS);
  if (junk) return bad('texto inválido: contém "' + junk + '"');

  var english = containsAny(lower, ENGLISH_TERMS);
  if (english) return bad("texto em inglês: precisa ser em português do Brasil");

  var g = clampGrade(grade);
  var t = clampTopic(topicIndex);
  var rule = TOPIC_RULES["g" + g + "t" + t];

  if (!rule.allowsVariables) {
    var allowSqrt = g > 9 || (g === 9 && t >= 2);
    var allowTrig = g > 10 || (g === 10 && t >= 2);
    if (
      RE_VAR_OP.test(body) ||
      RE_EQ_VAR.test(body) ||
      RE_POWER.test(body) ||
      RE_CARET.test(body) ||
      RE_FUNC.test(body) ||
      RE_LOG.test(body) ||
      RE_LIM.test(body) ||
      RE_DERIV.test(body) ||
      RE_INTEGRAL.test(body) ||
      (!allowSqrt && RE_SQRT.test(body)) ||
      (!allowTrig && RE_TRIG.test(body))
    ) {
      return bad("usa variável ou álgebra, proibido em " + rule.topic + " (" + gradeLabelFor(g) + ")");
    }
  }

  if (!rule.allowsFractions && RE_FRACTION.test(body)) {
    return bad("usa fração, proibido em " + rule.topic);
  }

  if (!rule.allowsDecimals && RE_DECIMAL.test(body)) {
    return bad("usa número decimal, proibido em " + rule.topic);
  }

  if (!rule.allowsNegatives && hasNegativeNumber(prompt + " " + answer + " " + choices.join(" "))) {
    return bad("usa número negativo, proibido em " + rule.topic);
  }

  var cap = rule.numberCap[bucketIndex(level)];
  if (rule.kind === "horas") cap = Math.max(cap, 59); // minutos do relógio (5:30, 10 minutos)
  var allowYears = rule.kind === "calendario";
  var big = overCap(prompt, cap, allowYears);
  if (big === null) big = overCap(answer, cap, allowYears);
  if (big !== null) {
    return bad("número " + big + " acima do limite de " + cap + " para este nível");
  }

  var wrong = arithmeticMismatch(prompt, answer);
  if (wrong !== null) {
    return bad("conta errada: " + wrong);
  }

  return { ok: true };
}

// Conta simples no enunciado ("Quanto é 3 × 7?", "12 ÷ 4", "25% de 80"): a IA
// local erra a resposta com frequência e nada mais no pipeline pegaria isso.
var RE_SIMPLE_OP = /(\d+(?:[.,]\d+)?)\s*([+\-−×x*÷:/])\s*(\d+(?:[.,]\d+)?)/;
var RE_PERCENT_OF = /(\d+(?:[.,]\d+)?)\s*%\s*de\s*(\d+(?:[.,]\d+)?)/i;

function toNumber(text) {
  var n = Number(String(text).replace(/\./g, "").replace(",", "."));
  return isFinite(n) ? n : null;
}

/** @returns {string|null} descrição do erro, ou null quando não há conta verificável. */
function arithmeticMismatch(prompt, answer) {
  var given = toNumber(String(answer).replace(/[^\d.,-]/g, ""));
  if (given === null) return null;

  var pct = RE_PERCENT_OF.exec(prompt);
  if (pct) {
    var part = toNumber(pct[1]);
    var whole = toNumber(pct[2]);
    if (part === null || whole === null) return null;
    var expectedPct = (part / 100) * whole;
    return Math.abs(expectedPct - given) < 0.005
      ? null
      : pct[1] + "% de " + pct[2] + " = " + expectedPct + ", não " + answer;
  }

  // Enunciado com mais de uma conta (problemas de duas etapas) não é verificável aqui.
  var ops = prompt.match(/\d+(?:[.,]\d+)?\s*[+\-−×x*÷:/]\s*\d+(?:[.,]\d+)?/g);
  if (!ops || ops.length !== 1) return null;

  var m = RE_SIMPLE_OP.exec(prompt);
  if (!m) return null;

  // "3 + 4i", "2 + 3x": o operando tem letra colada — é expressão simbólica,
  // não conta aritmética; verificar daria falso positivo.
  var after = prompt.charAt(m.index + m[0].length);
  var before = m.index > 0 ? prompt.charAt(m.index - 1) : "";
  if (/[a-zà-ú²³°%]/i.test(after) || /[a-zà-ú]/i.test(before)) return null;

  var a = toNumber(m[1]);
  var b = toNumber(m[3]);
  if (a === null || b === null) return null;

  var op = m[2];
  var expected;
  if (op === "+") expected = a + b;
  else if (op === "-" || op === "−") expected = a - b;
  else if (op === "×" || op === "x" || op === "*") expected = a * b;
  else if (op === "÷" || op === ":" || op === "/") {
    if (b === 0) return null;
    expected = a / b;
    // Divisão com resto tem duas respostas legítimas (quociente e resto).
    if (Math.abs(expected - Math.round(expected)) > 0.005) return null;
  } else return null;

  return Math.abs(expected - given) < 0.005
    ? null
    : m[0] + " = " + expected + ", não " + answer;
}

// ---------------------------------------------------------------------------
// Descrição do tópico (few-shot do phi-4)
// ---------------------------------------------------------------------------

function forbiddenListFor(rule) {
  var forbid = [];
  if (!rule.allowsVariables) {
    forbid.push("NÃO use incógnita (x, y), equação, potência, raiz, função, logaritmo, derivada nem integral");
  }
  if (!rule.allowsDecimals) forbid.push("NÃO use números decimais (com vírgula)");
  if (!rule.allowsFractions) forbid.push("NÃO use frações do tipo 3/4");
  if (!rule.allowsNegatives) forbid.push("NÃO use números negativos: o resultado é sempre positivo");
  forbid.push("NÃO escreva nada em inglês nem fale de você mesmo: só o exercício");
  return forbid;
}

function describeTopic(grade, topicIndex, level) {
  var g = clampGrade(grade);
  var t = clampTopic(topicIndex);
  var lv = clampLevel(level === undefined || level === null ? 1 : level);
  var key = "g" + g + "t" + t;
  var rule = TOPIC_RULES[key];
  var cap = rule.numberCap[bucketIndex(lv)];
  var age = typicalAgeFor(g);
  var label = gradeLabelFor(g);
  var tier = tierNameFor(lv);
  var numberRange = rule.allowsNegatives ? "de -" + cap + " a " + cap : "de 1 a " + cap;
  var forbid = forbiddenListFor(rule);

  var promptGuidance =
    "Crie exercícios de matemática sobre " +
    rule.topic +
    " para alunos do " +
    label +
    " (cerca de " +
    age +
    " anos), no nível " +
    tier +
    ". " +
    rule.guidance +
    " Use apenas números " +
    numberRange +
    ". " +
    forbid.join(". ") +
    ". Escreva tudo em português do Brasil, com enunciado curto, 4 alternativas diferentes (uma delas igual à resposta) e 1 a 3 passos de explicação. " +
    "Copie exatamente este formato e este grau de dificuldade: " +
    JSON.stringify(rule.example);

  return {
    topic: rule.topic,
    grade: rule.grade,
    topicIndex: t,
    kind: rule.kind,
    allowsVariables: rule.allowsVariables,
    allowsDecimals: rule.allowsDecimals,
    allowsFractions: rule.allowsFractions,
    allowsNegatives: rule.allowsNegatives,
    numberCap: rule.numberCap,
    guidance: rule.guidance,
    example: rule.example,
    key: key,
    typicalAge: age,
    gradeLabel: label,
    level: lv,
    tier: Math.round(lv),
    tierName: tier,
    numberCapForLevel: cap,
    numberMax: cap,
    numberRange: numberRange,
    forbid: forbid,
    promptGuidance: promptGuidance,
  };
}

module.exports = {
  TOPIC_RULES: TOPIC_RULES,
  typicalAgeFor: typicalAgeFor,
  maxLevelForAge: maxLevelForAge,
  numberCapFor: numberCapFor,
  validateExercise: validateExercise,
  describeTopic: describeTopic,
};
