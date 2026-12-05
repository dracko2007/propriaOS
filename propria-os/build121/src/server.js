#!/usr/bin/env node
/**
 * Backend + servidor estático para "Tarefas de Matemática" (Estudos Shougakkou)
 *
 * Um único processo Node cobre tudo:
 *   - porta 8931: serve o app (allowlist de arquivos) + API na mesma origem
 *   - porta 9000: API (compatibilidade com API_BASE já embutido no bundle)
 *
 * Persistência: SQLite3 em data/app.db (performance + ACID compliance)
 * Fallback: JSON files para compatibilidade (legado)
 *
 * Regras de segurança adotadas:
 *   - o servidor estático NUNCA sai da allowlist, logo .env, src/, data/ e as
 *     páginas de manutenção não são acessíveis por HTTP;
 *   - ids de aluno são validados contra /^[a-zA-Z0-9_-]{1,64}$/ antes de virar
 *     caminho de arquivo (impede path traversal);
 *   - CORS restrito às origens locais do próprio app;
 *   - proxies de IA/TTS têm rate limit e o texto do cliente é sanitizado.
 */

const http = require('http');
const fs = require('fs');
const path = require('path');
const url = require('url');
const crypto = require('crypto');

// Carrega .env (se existir) sem dependências externas — permite manter a chave
// fora do código-fonte e não precisar passá-la manualmente toda vez.
function loadDotEnv() {
  const envPath = path.join(__dirname, '.env');
  if (!fs.existsSync(envPath)) return;
  for (const line of fs.readFileSync(envPath, 'utf8').split('\n')) {
    const m = line.match(/^\s*([\w.-]+)\s*=\s*(.*)\s*$/);
    if (m && !process.env[m[1]]) process.env[m[1]] = m[2].replace(/^["']|["']$/g, '');
  }
}
loadDotEnv();

// Chave da API Gemini: SEMPRE via variável de ambiente/.env, nunca no código-fonte
// nem enviada ao navegador. Defina em um arquivo .env: GEMINI_API_KEY=xxxx
const GEMINI_API_KEY = process.env.GEMINI_API_KEY || '';
const GEMINI_MODEL = 'gemini-3.6-flash';
const OLLAMA_URL = process.env.OLLAMA_URL || 'http://127.0.0.1:11434';
const OLLAMA_MODEL = process.env.OLLAMA_MODEL || 'phi4-mini:3.8b-q4_K_M';

const DB_DIR = path.join(__dirname, 'data');
const STUDENTS_FILE = path.join(DB_DIR, 'students.json');
const PROGRESS_DIR = path.join(DB_DIR, 'progress');
const TTS_CACHE_DIR = path.join(DB_DIR, 'tts');

const API_PORT = Number(process.env.PORT || 9000);
const WEB_PORT = Number(process.env.WEB_PORT || 8931);

const MAX_BODY = 4 * 1024 * 1024; // 4MB: progresso de anos de estudo cabe folgado
const ID_RE = /^[a-zA-Z0-9_-]{1,64}$/;

for (const dir of [DB_DIR, PROGRESS_DIR, TTS_CACHE_DIR]) {
  if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
}

console.log(`📂 Data directory: ${DB_DIR}`);

// ============================================================================
// LIMPEZA AUTOMÁTICA DE CACHE TTS
// ============================================================================

const TTS_CACHE_MAX_AGE_DAYS = 30; // arquivos com >30 dias são deletados
const TTS_CLEANUP_INTERVAL_MS = 3600000; // roda a cada 1 hora

function cleanupTtsCache() {
  if (!fs.existsSync(TTS_CACHE_DIR)) return;
  const now = Date.now();
  const maxAgeMs = TTS_CACHE_MAX_AGE_DAYS * 24 * 60 * 60 * 1000;
  let deleted = 0, errors = 0;

  try {
    const files = fs.readdirSync(TTS_CACHE_DIR);
    for (const file of files) {
      const path = `${TTS_CACHE_DIR}/${file}`;
      try {
        const stat = fs.statSync(path);
        if (now - stat.mtimeMs > maxAgeMs) {
          fs.unlinkSync(path);
          deleted++;
        }
      } catch (e) {
        errors++;
      }
    }
    if (deleted > 0 || errors > 0) {
      console.log(`🧹 TTS Cache: ${deleted} deletados, ${errors} erros`);
    }
  } catch (e) {
    console.error('❌ Erro ao limpar TTS cache:', e.message);
  }
}

// Executa limpeza ao iniciar
cleanupTtsCache();
// Agenda limpeza periódica
setInterval(cleanupTtsCache, TTS_CLEANUP_INTERVAL_MS);

// ============================================================================
// HELPERS
// ============================================================================

// Sistema de Mutex para evitar race conditions em múltiplas escritas simultâneas
const fileLocks = new Map(); // filePath → fila de callbacks
const fileLocksActive = new Set(); // filePath → lock ativo

function acquireLock(file) {
  if (fileLocksActive.has(file)) return false;
  fileLocksActive.add(file);
  return true;
}

function releaseLock(file) {
  fileLocksActive.delete(file);
}

async function withFileLock(file, callback) {
  while (!acquireLock(file)) {
    await new Promise(resolve => setTimeout(resolve, 10)); // retry com backoff
  }
  try {
    return await callback();
  } finally {
    releaseLock(file);
  }
}

/** Grava sem risco de truncar o arquivo bom: escreve .tmp, guarda .bak, renomeia. */
function atomicWriteJson(file, data, pretty) {
  const tmp = `${file}.tmp`;
  const payload = pretty ? JSON.stringify(data, null, 2) : JSON.stringify(data);
  fs.writeFileSync(tmp, payload, 'utf8');
  if (fs.existsSync(file)) {
    try { fs.copyFileSync(file, `${file}.bak`); } catch (e) { /* backup é best-effort */ }
  }
  fs.renameSync(tmp, file); // rename no mesmo filesystem é atômico
}

function sendJson(res, status, obj) {
  const body = JSON.stringify(obj);
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8' });
  res.end(body);
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
  ));
}

/** Lê o body como UTF-8 respeitando fronteiras multibyte e com teto de tamanho. */
function readBody(req, res, cb) {
  let body = '';
  let tooBig = false;
  req.setEncoding('utf8'); // usa StringDecoder: não parte 国語 nem "Mãe" ao meio
  req.on('data', (chunk) => {
    if (tooBig) return;
    body += chunk;
    if (body.length > MAX_BODY) {
      tooBig = true;
      sendJson(res, 413, { error: 'Body acima do limite de 4MB' });
      req.destroy();
    }
  });
  req.on('end', () => { if (!tooBig) cb(body); });
  req.on('error', () => { if (!tooBig) { tooBig = true; try { sendJson(res, 400, { error: 'Erro de leitura' }); } catch (e) {} } });
}

/** Rate limit em memória por chave, janela deslizante. */
const rateHits = new Map();
function rateLimit(key, limit, windowMs) {
  const now = Date.now();
  const hits = (rateHits.get(key) || []).filter((t) => now - t < windowMs);
  if (hits.length >= limit) { rateHits.set(key, hits); return false; }
  hits.push(now);
  rateHits.set(key, hits);
  return true;
}
setInterval(() => {
  const now = Date.now();
  for (const [k, v] of rateHits) {
    const alive = v.filter((t) => now - t < 3600_000);
    if (alive.length) rateHits.set(k, alive); else rateHits.delete(k);
  }
}, 600_000).unref();

// ============================================================================
// PERSISTÊNCIA (arquivos JSON, escrita atômica)
// ============================================================================

const DEFAULT_STUDENTS = {
  profiles: [
    { id: 'naoto', name: 'Naoto', color: '#e64980', age: 8 },
    { id: 'eliza', name: 'Eliza', color: '#f59f00', age: 7 },
    { id: 'admin', name: 'Pai&Mãe', admin: true, color: '#1971c2' },
  ],
  activeId: 'naoto',
  goals: { naoto: 150, eliza: 150 },
  autoGoals: { naoto: true, eliza: true },
};

/** @returns {{ registry: object, fromDisk: boolean, corrupt: boolean }} */
function readStudents() {
  try {
    if (fs.existsSync(STUDENTS_FILE)) {
      const parsed = JSON.parse(fs.readFileSync(STUDENTS_FILE, 'utf8'));
      if (parsed && Array.isArray(parsed.profiles)) return { registry: parsed, fromDisk: true, corrupt: false };
      console.error('❌ students.json sem campo profiles válido');
      return { registry: structuredClone(DEFAULT_STUDENTS), fromDisk: false, corrupt: true };
    }
  } catch (e) {
    console.error('❌ Erro ao ler students.json:', e.message);
    return { registry: structuredClone(DEFAULT_STUDENTS), fromDisk: false, corrupt: true };
  }
  return { registry: structuredClone(DEFAULT_STUDENTS), fromDisk: false, corrupt: false };
}

function profileCount() {
  const { registry } = readStudents();
  return Array.isArray(registry.profiles) ? registry.profiles.length : 0;
}

function saveStudents(data) {
  const file_key = STUDENTS_FILE;

  // Inicializa fila se não existir
  if (!fileLocks.has(file_key)) {
    fileLocks.set(file_key, { queue: [], writing: false });
  }

  const lock = fileLocks.get(file_key);
  lock.queue.push({ data });

  // Processa fila se não estiver escrevendo
  if (!lock.writing) {
    processStudentsQueue(file_key);
  }
}

function processStudentsQueue(file_key) {
  const lock = fileLocks.get(file_key);
  if (!lock || lock.queue.length === 0) {
    lock.writing = false;
    return;
  }

  lock.writing = true;
  const { data } = lock.queue.shift();

  try {
    atomicWriteJson(file_key, data, true);
    console.log('✅ Perfis salvos:', data.profiles.length);
  } catch (e) {
    console.error(`❌ Erro ao salvar perfis:`, e.message);
  }

  // Processa próximo na fila
  setImmediate(() => processStudentsQueue(file_key));
}

function defaultProgress() {
  return {
    xp: 0, stars: {}, bestTime: {}, mastery: {},
    day: {
      key: new Date().toISOString().split('T')[0],
      xpToday: 0, frozen: false, blockedPhone: false,
      errorsToday: 0, minutesToday: 0, goalMet: false, ytLeft: 0,
    },
    history: {}, historyStats: {}, log: [], srs: {},
  };
}

const PROGRESS_KEYS = ['xp', 'stars', 'bestTime', 'mastery', 'day', 'history', 'historyStats', 'log', 'srs'];

/** @returns {{ progress: object, existed: boolean, corrupt: boolean }} */
function readProgress(studentId) {
  const file = path.join(PROGRESS_DIR, `${studentId}.json`);
  try {
    if (fs.existsSync(file)) {
      const parsed = JSON.parse(fs.readFileSync(file, 'utf8'));
      if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
        return { progress: parsed, existed: true, corrupt: false };
      }
      return { progress: defaultProgress(), existed: true, corrupt: true };
    }
  } catch (e) {
    console.error(`❌ Progresso de ${studentId} ilegível:`, e.message);
    return { progress: defaultProgress(), existed: true, corrupt: true };
  }
  return { progress: defaultProgress(), existed: false, corrupt: false };
}

function saveProgress(studentId, data) {
  const file = path.join(PROGRESS_DIR, `${studentId}.json`);
  const file_key = file;

  // Inicializa fila se não existir
  if (!fileLocks.has(file_key)) {
    fileLocks.set(file_key, { queue: [], writing: false });
  }

  const lock = fileLocks.get(file_key);
  lock.queue.push({ data });

  // Processa fila se não estiver escrevendo
  if (!lock.writing) {
    processProgressQueue(file_key);
  }
}

function processProgressQueue(file_key) {
  const lock = fileLocks.get(file_key);
  if (!lock || lock.queue.length === 0) {
    lock.writing = false;
    return;
  }

  lock.writing = true;
  const { data } = lock.queue.shift();

  try {
    atomicWriteJson(file_key, data, false);
    const studentId = path.basename(file_key, '.json');
    console.log(`✅ Progresso de ${studentId} salvo (xp=${data.xp ?? '?'})`);
  } catch (e) {
    console.error(`❌ Erro ao salvar progresso:`, e.message);
  }

  // Processa próximo na fila
  setImmediate(() => processProgressQueue(file_key));
}

/** Um documento de progresso plausível precisa parecer progresso, não `{}`. */
function validateProgress(doc) {
  if (!doc || typeof doc !== 'object' || Array.isArray(doc)) return 'progresso deve ser um objeto';
  if (!PROGRESS_KEYS.some((k) => k in doc)) return 'progresso sem nenhum campo conhecido (xp, stars, srs, ...)';
  if ('xp' in doc && (typeof doc.xp !== 'number' || !Number.isFinite(doc.xp) || doc.xp < 0)) return 'xp inválido';
  return null;
}

/** Detecta sobrescrita que apagaria estudo real (bug de cliente, aba zumbi). */
function looksLikeWipe(oldDoc, newDoc) {
  const oldXp = Number(oldDoc?.xp) || 0;
  const oldLog = Array.isArray(oldDoc?.log) ? oldDoc.log.length : 0;
  const newXp = Number(newDoc?.xp) || 0;
  const newLog = Array.isArray(newDoc?.log) ? newDoc.log.length : 0;
  const oldStars = Object.keys(oldDoc?.stars || {}).length;
  const newStars = Object.keys(newDoc?.stars || {}).length;
  if (oldXp === 0 && oldLog === 0 && oldStars === 0) return false; // nada a perder
  return newXp < oldXp && newLog < oldLog && newStars < oldStars;
}

// ============================================================================
// SERVIDOR ESTÁTICO (allowlist — nada fora desta lista é acessível)
// ============================================================================

const STATIC_FILES = new Map([
  ['/', ['index.html', 'text/html; charset=utf-8']],
  ['/index.html', ['index.html', 'text/html; charset=utf-8']],
  ['/app.js', ['app.js', 'text/javascript; charset=utf-8']],
  ['/styles.css', ['styles.css', 'text/css; charset=utf-8']],
  ['/sw.js', ['sw.js', 'text/javascript; charset=utf-8']],
  ['/manifest.json', ['manifest.json', 'application/manifest+json; charset=utf-8']],
  ['/icon.svg', ['icon.svg', 'image/svg+xml']],
  ['/icon-192.png', ['icon-192.png', 'image/png']],
  ['/icon-512.png', ['icon-512.png', 'image/png']],
  ['/icon-maskable-512.png', ['icon-maskable-512.png', 'image/png']],
  ['/robots.txt', ['robots.txt', 'text/plain; charset=utf-8']],
  ['/mario-world.html', ['mario-world.html', 'text/html; charset=utf-8']],
  ['/three.module.min.js', ['three.module.min.js', 'text/javascript; charset=utf-8']],
  ['/favicon.ico', ['icon.svg', 'image/svg+xml']],
  // Whisper no navegador (microfone no Firefox): bundle + wasm do ONNX Runtime, como em dist-site/
  ['/whisper.js', ['whisper.js', 'text/javascript; charset=utf-8']],
  ['/ort/ort-wasm-simd-threaded.mjs', ['node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.mjs', 'text/javascript; charset=utf-8']],
  ['/ort/ort-wasm-simd-threaded.wasm', ['node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.wasm', 'application/wasm']],
]);

function serveStatic(req, res, pathname) {
  const entry = STATIC_FILES.get(pathname);
  if (!entry) return false;
  const [name, mime] = entry;
  const file = path.join(__dirname, name);
  if (!fs.existsSync(file)) {
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Arquivo não encontrado');
    return true;
  }
  const stat = fs.statSync(file);
  const etag = `"${stat.size}-${stat.mtimeMs}"`;
  if (req.headers['if-none-match'] === etag) {
    res.writeHead(304, { ETag: etag });
    res.end();
    return true;
  }
  // Sempre revalida: o app precisa poder atualizar sem o usuário limpar cache.
  res.writeHead(200, {
    'Content-Type': mime,
    'Content-Length': stat.size,
    'Cache-Control': 'no-cache',
    ETag: etag,
    'X-Content-Type-Options': 'nosniff',
  });
  if (req.method === 'HEAD') { res.end(); return true; }
  fs.createReadStream(file).pipe(res);
  return true;
}

// ============================================================================
// API
// ============================================================================

const ALLOWED_ORIGINS = new Set([
  `http://127.0.0.1:${WEB_PORT}`, `http://localhost:${WEB_PORT}`,
  `http://127.0.0.1:${API_PORT}`, `http://localhost:${API_PORT}`,
]);

function applyCors(req, res) {
  const origin = req.headers.origin;
  if (origin && ALLOWED_ORIGINS.has(origin)) {
    res.setHeader('Access-Control-Allow-Origin', origin);
    res.setHeader('Vary', 'Origin');
  }
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type, X-Allow-Reset');
}

/** Bloqueia escrita vinda de página de terceiros (o navegador sempre manda Origin em POST cross-site). */
function originAllowedForWrite(req) {
  const origin = req.headers.origin;
  if (!origin) return true; // curl/scripts locais do próprio usuário
  return ALLOWED_ORIGINS.has(origin);
}

// ============================================================================
// PROFESSOR VIRTUAL — cache local + fábrica de exercícios em background
// ============================================================================
// Esta máquina gera ~4 tokens/s: um exercício do phi-4 leva 35-50s. Por isso
// nenhuma requisição HTTP espera o Ollama — a rota entrega o que já está no
// cache (validado) e a fábrica repõe em segundo plano, um exercício por vez.

const PROFESSOR_CACHE_FILE = path.join(DB_DIR, 'professor_cache.json');
const CACHE_TARGET_PER_KEY = 16;  // a partir daqui a chave está "cheia" (a sessão de avaliação tem 20 questões)
const CACHE_MAX_PER_KEY = 24;     // teto duro por chave (descarta os mais antigos)
const OLLAMA_KEEP_ALIVE = '30m';  // manter o modelo na RAM: carregar a frio custa ~45s
// Medido: lote de 3 questões = ~40s de prefill + ~60s de geração, e ~45s a mais
// se o modelo tiver saído da RAM. 180s abortava o lote no meio; 420s cobre o
// pior caso — é geração em segundo plano, nenhum aluno espera por ela.
const OLLAMA_GEN_TIMEOUT_MS = 420_000;
const OLLAMA_NUM_THREAD = Math.max(1, require('os').cpus().length - 1); // deixa um núcleo para o navegador do aluno
const OLLAMA_RETRY_MS = 60_000;
const CACHE_FLUSH_MS = 5_000;
const MAX_GEN_ATTEMPTS = 3;       // 1 tentativa + 2 correções
const GEN_BATCH = 3;             // questões por chamada: o prefill de 40s é pago uma vez só
const GEN_NUM_PREDICT = 750;     // teto de tokens para as 3 questões em JSON
const KEY_FAIL_LIMIT = 2;         // 2 rodadas sem exercício novo → tópico descansa
const KEY_COOLDOWN_MS = 30 * 60_000;

/** Regras de série/tópico compartilhadas com o app. Ausentes → sem validação por série. */
let rules = null;
try {
  rules = require('./src/professorRules.js');
} catch (e) {
  console.warn(`⚠️  src/professorRules.js indisponível — Professor Virtual sem validação por série (${String(e.message).split('\n')[0]})`);
}

const GRADE_LABELS = {
  1: '1º ano do Shougakkou', 2: '2º ano do Shougakkou', 3: '3º ano do Shougakkou',
  4: '4º ano do Shougakkou', 5: '5º ano do Shougakkou', 6: '6º ano do Shougakkou',
  7: '1º ano do Chuugakkou', 8: '2º ano do Chuugakkou', 9: '3º ano do Chuugakkou',
  10: '1º ano do Colegial', 11: '2º ano do Colegial', 12: '3º ano do Colegial',
};
const LEVEL_LABELS = ['', 'fundamentos (mais fácil)', 'desafio (médio)', 'mestre (mais difícil)'];
/** Teto numérico de emergência (só quando professorRules.js não carregou). */
const FALLBACK_CAPS = { 1: 20, 2: 100, 3: 1000, 4: 10000, 5: 10000, 6: 1000 };
const FORMAT_EXAMPLE = {
  prompt: 'Qual número vem depois de 13?',
  answer: '14',
  choices: ['12', '13', '14', '15'],
  steps: ['Depois de 13 vem 14, é só contar mais um.'],
};

const professor = {
  cache: new Map(),   // chave → [{ prompt, answer, choices, steps, ts }]
  topics: new Map(),  // `g{grade}t{topicIndex}` → nome do tópico enviado pelo app
  queue: new Set(),   // chaves pendentes de reposição
  fails: new Map(),   // chave → gerações seguidas que não renderam exercício novo
  cooldown: new Map(),// chave → timestamp até quando ela fica de fora da fila
  generating: false,
  warming: false,
  modelReady: false,
  modelInstalled: null,
  lastError: null,
  tokPerSec: null,
  downUntil: 0,       // Ollama inacessível: não tentar antes disso
  flushTimer: null,
  pumpTimer: null,
  warmTimer: null,
};

function levelBucket(level) {
  const b = Math.round(Number(level) || 1);
  return b < 1 ? 1 : b > 3 ? 3 : b;
}

function professorKey(grade, topicIndex, level) {
  return `g${grade}t${topicIndex}L${levelBucket(level)}`;
}

function parseProfessorKey(key) {
  const m = /^g(\d{1,2})t(\d)L(\d)$/.exec(key);
  if (!m) return null;
  const grade = Number(m[1]);
  const topicIndex = Number(m[2]);
  const bucket = Number(m[3]);
  if (grade < 1 || grade > 12 || topicIndex > 3 || bucket < 1 || bucket > 3) return null;
  return { grade, topicIndex, bucket };
}

function normalizePrompt(s) {
  return String(s).toLowerCase().replace(/\s+/g, ' ').trim();
}

function professorAge(grade) {
  if (rules && typeof rules.typicalAgeFor === 'function') {
    try {
      const a = Math.round(Number(rules.typicalAgeFor(grade)));
      if (Number.isFinite(a) && a >= 3 && a <= 25) return a;
    } catch (e) { /* regras são best-effort */ }
  }
  return grade + 6; // 1º ano do Shougakkou ≈ 7 anos
}

function clampLevelForAge(level, age, grade) {
  if (rules && typeof rules.maxLevelForAge === 'function') {
    try {
      const max = Number(rules.maxLevelForAge(age, grade));
      if (Number.isFinite(max) && max >= 1 && max <= 3 && level > max) return max;
    } catch (e) { /* regras são best-effort */ }
  }
  return level;
}

/** Só entra no cache o que tem forma utilizável pelo app (o botão compara texto com answer). */
function isWellFormedExercise(ex) {
  if (!ex || typeof ex.prompt !== 'string') return false;
  const prompt = ex.prompt.trim();
  if (prompt.length < 8 || prompt.length > 240 || !/\d/.test(prompt)) return false;
  if (typeof ex.answer !== 'string' || !ex.answer.trim()) return false;
  if (!Array.isArray(ex.choices) || ex.choices.length < 4 || ex.choices.length > 5) return false;
  if (!ex.choices.every((c) => typeof c === 'string' && c.trim())) return false;
  if (new Set(ex.choices).size !== ex.choices.length) return false;
  if (!ex.choices.includes(ex.answer)) return false;
  if (!Array.isArray(ex.steps) || ex.steps.length < 1 || ex.steps.length > 3) return false;
  return ex.steps.every((s) => typeof s === 'string' && s.trim());
}

function validateForGrade(ex, grade, topicIndex, level) {
  if (!rules || typeof rules.validateExercise !== 'function') return { ok: true };
  try {
    const verdict = rules.validateExercise(ex, grade, topicIndex, level);
    if (!verdict) return { ok: false, reason: 'reprovado pelas regras da série' };
    return { ok: verdict.ok === true, reason: verdict.reason };
  } catch (e) {
    return { ok: false, reason: `erro nas regras da série: ${e.message}` };
  }
}

function cacheItems(key) {
  let items = professor.cache.get(key);
  if (!items) { items = []; professor.cache.set(key, items); }
  return items;
}

function cachedCount(key) {
  if (key) {
    const items = professor.cache.get(key);
    return items ? items.length : 0;
  }
  let n = 0;
  for (const items of professor.cache.values()) n += items.length;
  return n;
}

function loadProfessorCache() {
  let raw;
  try { raw = fs.readFileSync(PROFESSOR_CACHE_FILE, 'utf8'); } catch (e) { return; }
  let data;
  try { data = JSON.parse(raw); } catch (e) {
    console.warn('⚠️  professor_cache.json corrompido — recomeçando com cache vazio');
    return;
  }
  if (!data || typeof data !== 'object' || Array.isArray(data)) return;
  let dropped = 0;
  for (const key of Object.keys(data)) {
    const list = data[key];
    const meta = parseProfessorKey(key);
    if (!meta || !Array.isArray(list)) continue;
    const kept = [];
    const molds = new Map(); // esqueleto → quantas já entraram
    for (const it of list) {
      if (kept.length >= CACHE_MAX_PER_KEY) break;
      if (!isWellFormedExercise(it)) { dropped++; continue; }
      // Regras endurecidas depois da gravação (enunciado vago, conta errada,
      // resultado já declarado) devem limpar o cache antigo, não sobreviver nele.
      if (!validateForGrade(it, meta.grade, meta.topicIndex, meta.bucket).ok) { dropped++; continue; }
      const skeleton = promptSkeleton(it.prompt);
      const seen = molds.get(skeleton) || 0;
      if (seen >= SKELETON_LIMIT) { dropped++; continue; } // clones só com o número trocado
      molds.set(skeleton, seen + 1);
      kept.push({ prompt: it.prompt, answer: it.answer, choices: it.choices, steps: it.steps, ts: Number(it.ts) || 0 });
    }
    if (kept.length) professor.cache.set(key, kept);
  }
  if (dropped) {
    console.log(`🧹 Professor Virtual: ${dropped} exercício(s) do cache descartados pelas regras atuais`);
    scheduleCacheFlush(); // grava já: o arquivo não deve guardar o que as regras rejeitam
  }
}

function scheduleCacheFlush() {
  if (professor.flushTimer) return;
  professor.flushTimer = setTimeout(() => {
    professor.flushTimer = null;
    const out = {};
    for (const [key, items] of professor.cache) if (items.length) out[key] = items;
    try { atomicWriteJson(PROFESSOR_CACHE_FILE, out); }
    catch (e) { console.warn('⚠️  não consegui gravar professor_cache.json:', e.message); }
  }, CACHE_FLUSH_MS);
  professor.flushTimer.unref();
}

/** Enunciado sem números: "vem depois de 35" e "vem depois de 25" têm o mesmo esqueleto. */
// 5 de 16: barra o cache virar dezesseis clones do few-shot, mas ainda deixa a
// fábrica encher tópicos cuja pergunta natural é sempre a mesma ("Quanto é a × b?").
const SKELETON_LIMIT = 5;
function promptSkeleton(s) {
  return normalizePrompt(s).replace(/\d+([.,]\d+)?/g, '#');
}

/** @returns {boolean} false se for repetido (prompt igual, ou molde já saturado). */
function addToCache(key, ex) {
  const items = cacheItems(key);
  const norm = normalizePrompt(ex.prompt);
  const skeleton = promptSkeleton(ex.prompt);
  let sameSkeleton = 0;
  for (const it of items) {
    if (normalizePrompt(it.prompt) === norm) return false;
    if (promptSkeleton(it.prompt) === skeleton && ++sameSkeleton >= SKELETON_LIMIT) return false;
  }
  items.push({ prompt: ex.prompt, answer: ex.answer, choices: ex.choices, steps: ex.steps, ts: Date.now() });
  while (items.length > CACHE_MAX_PER_KEY) items.shift();
  scheduleCacheFlush();
  return true;
}

/** Tira do cache (para não repetir exercício) e devolve no formato do app. */
function takeFromCache(key, count) {
  const items = professor.cache.get(key);
  if (!items || !items.length) return [];
  const taken = items.splice(0, count);
  scheduleCacheFlush();
  return taken.map((it) => ({ prompt: it.prompt, answer: it.answer, choices: it.choices, steps: it.steps }));
}

// ---- prompt do phi-4 -------------------------------------------------------
// Estrutura medida contra o Ollama desta máquina: papel + tópico entre aspas +
// bloco "REGRAS OBRIGATÓRIAS" com proibições em MAIÚSCULAS + few-shot JSON de
// uma linha. Sem isso o modelo chegou a devolver exercício FÍSICO.

function professorDescriptor(grade, topicIndex, level) {
  let d = null;
  if (rules && typeof rules.describeTopic === 'function') {
    try { d = rules.describeTopic(grade, topicIndex, level); } catch (e) { d = null; }
  }
  if (!d || typeof d !== 'object') d = {};

  const flag = (v, fallback) => (typeof v === 'boolean' ? v : fallback);
  const allowsVariables = flag(d.allowsVariables, grade >= 6);
  const allowsFractions = flag(d.allowsFractions, grade >= 3);
  const allowsDecimals = flag(d.allowsDecimals, grade >= 4);
  const allowsNegatives = flag(d.allowsNegatives, grade >= 7);

  let cap = Number(d.numberCapForLevel);
  if (!Number.isFinite(cap)) cap = Number(d.numberMax);
  if (!Number.isFinite(cap) && rules && typeof rules.numberCapFor === 'function') {
    try { cap = Number(rules.numberCapFor(grade, level)); } catch (e) { cap = NaN; }
  }
  // Sem as regras carregadas ainda vale limitar a magnitude: phi-4 sem teto inventa números enormes.
  if (!Number.isFinite(cap)) cap = FALLBACK_CAPS[grade] || NaN;

  // numberRange das regras vem como faixa crua ("de 1 a 50"); o texto da regra é montado aqui.
  let range = String(d.numberRange || '').trim();
  if (!range && Number.isFinite(cap) && cap > 0) range = allowsNegatives ? `de -${cap} a ${cap}` : `de 1 a ${cap}`;
  const numbersRule = range ? `${allowsDecimals ? 'números' : 'números inteiros'} ${range}` : '';

  return {
    topic: String(d.topic || professor.topics.get(`g${grade}t${topicIndex}`) || 'matemática').slice(0, 120),
    gradeLabel: String(d.gradeLabel || GRADE_LABELS[grade] || `${grade}º ano`),
    // `guidance` é a dica curta do tópico; `promptGuidance` já repete faixa, proibições e exemplo — evitamos duplicar.
    guidance: String(d.guidance || d.promptGuidance || '').trim(),
    numbersRule,
    allowsVariables,
    allowsFractions,
    allowsDecimals,
    allowsNegatives,
    extraForbid: Array.isArray(d.forbid) ? d.forbid.filter((x) => typeof x === 'string' && x.trim()) : [],
    example: d.example && typeof d.example === 'object' ? d.example : null,
  };
}

function buildProfessorPrompt(grade, topicIndex, level, age, correction, recentPrompts, batch) {
  const d = professorDescriptor(grade, topicIndex, level);
  // As regras da série já trazem as proibições redigidas; só geramos a lista
  // genérica quando professorRules.js não está disponível.
  let forbidLines = d.extraForbid.map((f) => `- ${/^(n[ãa]o|proibido)\b/i.test(f.trim()) ? f.trim() : `PROIBIDO ${f.trim()}`}.`);
  if (!forbidLines.length) {
    const banned = [];
    if (!d.allowsVariables) banned.push('incógnita', 'letra x', 'equação', 'álgebra');
    if (!d.allowsFractions) banned.push('fração');
    if (!d.allowsDecimals) banned.push('número decimal');
    if (!d.allowsNegatives) banned.push('número negativo');
    if (banned.length) forbidLines = [`- PROIBIDO usar ${banned.join(', ')}.`];
  }

  const lines = [
    `Você é professor de matemática do ${d.gradeLabel} (escola japonesa). O aluno tem ${age} anos.`,
    batch > 1
      ? `Crie ${batch} questões DIFERENTES de matemática escolar sobre o tópico: "${d.topic}".`
      : `Crie UMA questão de matemática escolar sobre o tópico: "${d.topic}".`,
    `Nível pedido: ${LEVEL_LABELS[levelBucket(level)]}.`,
    'REGRAS OBRIGATÓRIAS:',
  ];
  if (d.numbersRule) lines.push(`- Use somente ${d.numbersRule}.`);
  for (const line of forbidLines) lines.push(line);
  lines.push('- PROIBIDO propor atividade física, esporte, alongamento ou brincadeira corporal: é uma questão de MATEMÁTICA escrita.');
  if (d.guidance) lines.push(`- ${d.guidance}`);
  lines.push('- O enunciado é uma pergunta curta em português do Brasil, com no máximo 120 caracteres.');
  lines.push('- A resposta deve ser exata e aparecer idêntica entre as alternativas.');
  lines.push('- São 4 alternativas diferentes entre si, todas no mesmo formato da resposta.');
  lines.push('- De 1 a 3 passos curtos em "steps", ensinando como se resolve.');
  if (batch > 1) lines.push(`- As ${batch} questões têm tipos de pergunta DIFERENTES entre si (não troque só os números).`);
  lines.push('EXEMPLO do formato exato (siga a estrutura, mas crie outra questão, com outros números E outro tipo de pergunta):');
  lines.push(JSON.stringify(batch > 1 ? { exercises: [d.example || FORMAT_EXAMPLE] } : (d.example || FORMAT_EXAMPLE)));
  // phi-4 clona o few-shot: sem esta lista o cache enche de "qual número vem
  // depois de N" só trocando o N, e a IA não acrescenta nada ao banco local.
  if (recentPrompts && recentPrompts.length) {
    lines.push('JÁ USADOS (não repita nem troque só o número destes enunciados):');
    for (const p of recentPrompts) lines.push(`- ${p}`);
  }
  if (correction) lines.push(`ATENÇÃO: a questão anterior foi rejeitada: ${correction}. Corrija isso agora.`);
  lines.push(batch > 1
    ? `Responda SOMENTE com o JSON {"exercises":[...]} com as ${batch} questões, sem texto fora do JSON.`
    : 'Responda SOMENTE com o JSON, sem texto fora do JSON.');
  return lines.join('\n');
}

function coerceExercise(raw) {
  if (!raw || typeof raw !== 'object') return null;
  const text = (v) => (
    typeof v === 'string' ? v.trim()
      : typeof v === 'number' && Number.isFinite(v) ? String(v)
        : ''
  );
  const choicesSrc = Array.isArray(raw.choices) ? raw.choices
    : Array.isArray(raw.alternativas) ? raw.alternativas
      : Array.isArray(raw.options) ? raw.options : [];
  const stepsSrc = Array.isArray(raw.steps) ? raw.steps
    : Array.isArray(raw.passos) ? raw.passos
      : typeof raw.steps === 'string' ? [raw.steps] : [];
  return {
    prompt: text(raw.prompt !== undefined ? raw.prompt : raw.enunciado),
    answer: text(raw.answer !== undefined ? raw.answer : raw.resposta),
    choices: choicesSrc.map(text).filter(Boolean),
    steps: stepsSrc.map(text).filter(Boolean).slice(0, 3),
  };
}

/** @returns {Array} exercícios saneados do JSON do modelo (1 objeto ou lista). */
function extractExercises(responseText) {
  const s = String(responseText || '');
  let data = null;
  try { data = JSON.parse(s); } catch (e) {
    const i = s.indexOf('{');
    const j = s.lastIndexOf('}');
    if (i < 0 || j <= i) return [];
    try { data = JSON.parse(s.slice(i, j + 1)); } catch (e2) { return []; }
  }
  let list = null;
  if (Array.isArray(data)) list = data;
  else if (data && Array.isArray(data.exercises)) list = data.exercises;
  else if (data && Array.isArray(data.exercicios)) list = data.exercicios;
  else list = [data];
  const out = [];
  for (const item of list) {
    const ex = coerceExercise(item);
    if (ex) out.push(ex);
  }
  return out;
}

// ---- chamadas ao Ollama ----------------------------------------------------

async function ollamaGenerate(prompt, numPredict) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), OLLAMA_GEN_TIMEOUT_MS);
  try {
    const r = await fetch(`${OLLAMA_URL}/api/generate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        model: OLLAMA_MODEL,
        prompt,
        format: 'json',
        stream: false,
        keep_alive: OLLAMA_KEEP_ALIVE,
        options: {
          temperature: 0.55,
          top_p: 0.9,
          num_predict: numPredict,
          num_ctx: 2048,
          num_thread: OLLAMA_NUM_THREAD,
        },
      }),
      signal: controller.signal,
    });
    if (!r.ok) throw new Error(`Ollama respondeu ${r.status}`);
    const data = await r.json();
    if (data && data.eval_count > 0 && data.eval_duration > 0) {
      professor.tokPerSec = Math.round((data.eval_count / (data.eval_duration / 1e9)) * 10) / 10;
    }
    return String((data && data.response) || '');
  } finally {
    clearTimeout(timer);
  }
}

async function checkModelInstalled() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 5_000);
  try {
    const r = await fetch(`${OLLAMA_URL}/api/tags`, { signal: controller.signal });
    if (!r.ok) throw new Error(`Ollama respondeu ${r.status} em /api/tags`);
    const data = await r.json();
    const names = Array.isArray(data && data.models)
      ? data.models.map((m) => String((m && (m.name || m.model)) || ''))
      : [];
    const withTag = OLLAMA_MODEL.includes(':') ? OLLAMA_MODEL : `${OLLAMA_MODEL}:latest`;
    professor.modelInstalled = names.some((n) => n === OLLAMA_MODEL || n === withTag);
    if (!professor.modelInstalled) {
      professor.lastError = `modelo ${OLLAMA_MODEL} não está instalado (rode: ollama pull ${OLLAMA_MODEL})`;
    }
    return professor.modelInstalled;
  } finally {
    clearTimeout(timer);
  }
}

function scheduleWarmUp() {
  if (professor.warmTimer) return;
  professor.warmTimer = setTimeout(() => { professor.warmTimer = null; warmUpModel(); }, OLLAMA_RETRY_MS);
  professor.warmTimer.unref();
}

/** Carga a frio custa ~45s nesta máquina: fazemos uma vez, no boot, em background. */
async function warmUpModel() {
  if (professor.warming || professor.modelReady) return;
  professor.warming = true;
  try {
    const installed = professor.modelInstalled === true ? true : await checkModelInstalled();
    if (!installed) throw new Error(`modelo ${OLLAMA_MODEL} não está instalado`);
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), OLLAMA_GEN_TIMEOUT_MS);
    try {
      const r = await fetch(`${OLLAMA_URL}/api/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          model: OLLAMA_MODEL,
          prompt: '2+2',
          stream: false,
          keep_alive: OLLAMA_KEEP_ALIVE,
          options: { num_predict: 1, num_thread: OLLAMA_NUM_THREAD },
        }),
        signal: controller.signal,
      });
      if (!r.ok) throw new Error(`Ollama respondeu ${r.status}`);
      await r.json();
    } finally {
      clearTimeout(timer);
    }
    professor.modelReady = true;
    professor.downUntil = 0;
    professor.lastError = null;
  } catch (e) {
    professor.modelReady = false;
    if (professor.modelInstalled === false) {
      professor.lastError = `modelo ${OLLAMA_MODEL} não está instalado (rode: ollama pull ${OLLAMA_MODEL})`;
    } else if (e && e.name === 'AbortError') {
      professor.lastError = 'o modelo não terminou de carregar a tempo';
    } else {
      professor.lastError = `Ollama indisponível: ${(e && e.message) || e}`;
    }
    scheduleWarmUp();
  } finally {
    professor.warming = false;
    pumpFactory();
  }
}

// ---- fábrica em background (single-flight: o CPU só aguenta uma inferência) -

function enqueueKey(key) {
  if (!parseProfessorKey(key)) return;
  if (cachedCount(key) >= CACHE_MAX_PER_KEY) return;
  professor.queue.add(key);
  pumpFactory();
}

function prewarmNextBucket(key) {
  const meta = parseProfessorKey(key);
  if (!meta || meta.bucket >= 3) return;
  const next = `g${meta.grade}t${meta.topicIndex}L${meta.bucket + 1}`;
  if (cachedCount(next) >= CACHE_TARGET_PER_KEY) return;
  professor.queue.add(next); // o aluno pode subir de nível a qualquer momento
}

function schedulePump(ms) {
  if (professor.pumpTimer) return;
  professor.pumpTimer = setTimeout(() => { professor.pumpTimer = null; pumpFactory(); }, Math.max(50, ms));
  professor.pumpTimer.unref();
}

function pumpFactory() {
  if (professor.generating || professor.warming || !professor.queue.size) return;
  const wait = professor.downUntil - Date.now();
  if (wait > 0) { schedulePump(wait); return; }

  const now = Date.now();
  let key = null;
  let soonest = 0;
  for (const k of Array.from(professor.queue)) {
    if (cachedCount(k) >= CACHE_TARGET_PER_KEY) {
      professor.queue.delete(k);
      professor.fails.delete(k);
      prewarmNextBucket(k);
      continue;
    }
    // Tópico onde a IA só repete o mesmo molde: descansa antes de gastar mais
    // 3 minutos de CPU nele (o banco local já cobre o aluno nesse meio-tempo).
    const cooldown = professor.cooldown.get(k) || 0;
    if (cooldown > now) {
      if (!soonest || cooldown < soonest) soonest = cooldown;
      continue;
    }
    key = k;
    break;
  }
  if (!key) {
    if (soonest) schedulePump(soonest - now);
    else if (professor.queue.size) schedulePump(50);
    return;
  }

  professor.generating = true;
  const before = cachedCount(key);
  generateForKey(key).catch((e) => {
    // Conexão caiu ou estourou o tempo: parar a fila e voltar em 60s, sem loop apertado.
    professor.lastError = e && e.name === 'AbortError'
      ? `a IA passou de ${Math.round(OLLAMA_GEN_TIMEOUT_MS / 1000)}s gerando e foi interrompida`
      : `Ollama indisponível: ${(e && e.message) || e}`;
    professor.modelReady = false;
    professor.downUntil = Date.now() + OLLAMA_RETRY_MS;
    scheduleWarmUp();
  }).then(() => {
    professor.generating = false;
    if (cachedCount(key) > before) {
      professor.fails.delete(key);
    } else {
      const fails = (professor.fails.get(key) || 0) + 1;
      professor.fails.set(key, fails);
      if (fails >= KEY_FAIL_LIMIT) {
        professor.cooldown.set(key, Date.now() + KEY_COOLDOWN_MS);
        professor.fails.delete(key);
      }
    }
    if (cachedCount(key) >= CACHE_TARGET_PER_KEY) {
      professor.queue.delete(key);
      prewarmNextBucket(key);
    }
    const pause = professor.downUntil - Date.now();
    schedulePump(pause > 0 ? pause : 250);
  });
}

/**
 * Gera um LOTE por chamada. Medido nesta máquina: processar o prompt custa ~40 s
 * fixos (244 tokens a ~6 tok/s de prefill) e cada questão sai por ~20 s de
 * geração. Pedir 3 de uma vez derruba o custo de ~70 s para ~34 s por exercício,
 * que é o que enche o cache rápido o bastante para uma sessão de 20 questões.
 */
async function generateForKey(key) {
  const meta = parseProfessorKey(key);
  if (!meta) { professor.queue.delete(key); return; }
  const level = meta.bucket;
  const age = professorAge(meta.grade);
  let correction = '';

  for (let attempt = 1; attempt <= MAX_GEN_ATTEMPTS; attempt++) {
    const recent = (professor.cache.get(key) || []).slice(-4).map((it) => it.prompt);
    const prompt = buildProfessorPrompt(meta.grade, meta.topicIndex, level, age, correction, recent, GEN_BATCH);
    const raw = await ollamaGenerate(prompt, GEN_NUM_PREDICT);
    professor.modelReady = true; // respondeu: o modelo está de pé
    const candidates = extractExercises(raw);
    if (!candidates.length) {
      correction = 'o JSON veio fora do formato (precisa de {"exercises":[...]} com enunciado, resposta exata, 4 alternativas diferentes contendo a resposta e de 1 a 3 passos)';
      continue;
    }

    let added = 0;
    for (const ex of candidates) {
      if (!isWellFormedExercise(ex)) {
        correction = 'uma das questões veio fora do formato (enunciado com número, resposta entre as alternativas, 1 a 3 passos)';
        continue;
      }
      const verdict = validateForGrade(ex, meta.grade, meta.topicIndex, level);
      if (!verdict.ok) {
        correction = verdict.reason || 'uma das questões não combina com a série pedida';
        continue;
      }
      if (addToCache(key, ex)) added++;
      else correction = 'essa questão já existe no caderno, crie outras diferentes';
    }
    if (added > 0) {
      professor.lastError = null;
      return;
    }
  }
  professor.lastError = `a IA errou ${MAX_GEN_ATTEMPTS} vezes seguidas: ${correction}`;
}

function startProfessorFactory() {
  loadProfessorCache();
  const cached = cachedCount(null);
  checkModelInstalled().then(
    (installed) => (installed
      ? `${OLLAMA_MODEL} instalado`
      : `${OLLAMA_MODEL} NÃO instalado (rode: ollama pull ${OLLAMA_MODEL})`),
    (e) => {
      professor.lastError = `Ollama indisponível: ${(e && e.message) || e}`;
      return `${OLLAMA_MODEL} — Ollama offline`;
    },
  ).then((status) => {
    console.log(`🧠 Professor Virtual: ${status} · ${cached} exercícios em cache`);
    warmUpModel(); // carga a frio em background; o aluno nunca espera por ela
  });
}

/** Só aceita o Host do próprio computador: impede DNS rebinding (site de fora falando com a API local). */
const ALLOWED_HOSTS = new Set(['127.0.0.1', 'localhost']);

function handleRequest(req, res) {
  const hostName = String(req.headers.host || '').replace(/:\d+$/, '').toLowerCase();
  if (!ALLOWED_HOSTS.has(hostName)) {
    res.writeHead(403, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Host não permitido');
    return;
  }
  const parsedUrl = url.parse(req.url, true);
  const pathname = parsedUrl.pathname;
  const query = parsedUrl.query;
  const ip = req.socket.remoteAddress || 'local';

  applyCors(req, res);

  if (req.method === 'OPTIONS') {
    res.writeHead(204);
    res.end();
    return;
  }

  // ---- estático (só na allowlist) --------------------------------------
  if ((req.method === 'GET' || req.method === 'HEAD') && !pathname.startsWith('/api/')) {
    if (serveStatic(req, res, pathname)) return;
    if (pathname === '/status') return sendStatusPage(res);
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Não encontrado');
    return;
  }

  // ---- health ----------------------------------------------------------
  if (pathname === '/api/health') {
    if (req.method === 'HEAD') { res.writeHead(200); res.end(); return; }
    return sendJson(res, 200, { ok: true, profiles: profileCount(), uptime: Math.round(process.uptime()) });
  }

  // ---- perfis ----------------------------------------------------------
  if (req.method === 'GET' && pathname === '/api/students') {
    const { registry, fromDisk, corrupt } = readStudents();
    if (corrupt) return sendJson(res, 500, { error: 'students.json corrompido — restaure students.json.bak' });
    if (!fromDisk) return sendJson(res, 404, { error: 'Nenhum perfil salvo no servidor ainda' });
    return sendJson(res, 200, registry);
  }

  if (req.method === 'POST' && pathname === '/api/students') {
    if (!originAllowedForWrite(req)) return sendJson(res, 403, { error: 'Origem não autorizada' });
    return readBody(req, res, (body) => {
      let registry;
      try { registry = JSON.parse(body); } catch (e) { return sendJson(res, 400, { error: 'JSON inválido' }); }
      if (!registry || !Array.isArray(registry.profiles) || registry.profiles.length === 0) {
        return sendJson(res, 400, { error: 'Registro precisa de profiles[] não vazio' });
      }
      if (!registry.profiles.every((p) => p && typeof p.id === 'string' && ID_RE.test(p.id) && typeof p.name === 'string')) {
        return sendJson(res, 400, { error: 'Cada perfil precisa de id alfanumérico e name' });
      }
      try {
        saveStudents(registry);
        sendJson(res, 200, { ok: true, message: 'Perfis salvos' });
      } catch (e) {
        console.error('❌ Falha ao gravar students.json:', e.message);
        sendJson(res, 500, { error: `Falha ao gravar: ${e.message}` });
      }
    });
  }

  // ---- progresso -------------------------------------------------------
  if (pathname.startsWith('/api/progress/')) {
    const studentId = decodeURIComponent(pathname.slice('/api/progress/'.length));
    if (!ID_RE.test(studentId)) {
      return sendJson(res, 400, { error: 'id de aluno inválido (use letras, números, - ou _)' });
    }

    if (req.method === 'GET') {
      const { progress, existed, corrupt } = readProgress(studentId);
      if (corrupt) return sendJson(res, 500, { error: 'progresso corrompido no servidor', recover: `${studentId}.json.bak` });
      if (!existed) return sendJson(res, 404, { error: 'sem progresso salvo para este aluno' });
      return sendJson(res, 200, progress);
    }

    if (req.method === 'POST') {
      if (!originAllowedForWrite(req)) return sendJson(res, 403, { error: 'Origem não autorizada' });
      return readBody(req, res, (body) => {
        let incoming;
        try { incoming = JSON.parse(body); } catch (e) { return sendJson(res, 400, { error: 'JSON inválido' }); }
        const invalid = validateProgress(incoming);
        if (invalid) return sendJson(res, 400, { error: invalid });

        const { progress: current, existed, corrupt } = readProgress(studentId);
        const allowReset = req.headers['x-allow-reset'] === '1';

        if (existed && !corrupt && !allowReset) {
          const curUpdated = Number(current.updatedAt) || 0;
          const newUpdated = Number(incoming.updatedAt) || 0;
          if (curUpdated && newUpdated && newUpdated < curUpdated) {
            return sendJson(res, 409, { error: 'versão mais antiga que a do servidor', serverUpdatedAt: curUpdated });
          }
          if (looksLikeWipe(current, incoming)) {
            console.warn(`⚠️  Recusado wipe de ${studentId} (xp ${current.xp} → ${incoming.xp})`);
            return sendJson(res, 409, {
              error: 'gravação recusada: apagaria progresso existente. Reenvie com o header X-Allow-Reset: 1 se for intencional.',
              serverXp: current.xp,
            });
          }
        }
        try {
          saveProgress(studentId, incoming);
          sendJson(res, 200, { ok: true, message: `Progresso de ${studentId} salvo` });
        } catch (e) {
          console.error(`❌ Falha ao gravar progresso de ${studentId}:`, e.message);
          sendJson(res, 500, { error: `Falha ao gravar: ${e.message}` });
        }
      });
    }
  }

  // ---- proxy de IA (tutor de inglês) -----------------------------------
  if (req.method === 'POST' && pathname === '/api/chat') {
    if (!originAllowedForWrite(req)) return sendJson(res, 403, { error: 'Origem não autorizada' });
    if (!rateLimit(`chat:${ip}`, 20, 60_000) || !rateLimit(`chat-day:${ip}`, 400, 86_400_000)) {
      return sendJson(res, 429, { error: 'Muitas mensagens em pouco tempo. Espere um pouquinho.' });
    }
    return readBody(req, res, async (body) => {
      try {
        if (!GEMINI_API_KEY) {
          return sendJson(res, 503, { error: 'GEMINI_API_KEY não configurada no servidor.' });
        }
        let parsed;
        try { parsed = JSON.parse(body); } catch (e) { return sendJson(res, 400, { error: 'JSON inválido' }); }
        // Sanitiza o que vai para dentro do system prompt: sem quebra de linha,
        // sem aspas, tamanho limitado — impede reescrita das regras do tutor.
        const topic = String(parsed.topic || 'free talk').replace(/["'`\n\r{}]/g, ' ').slice(0, 60).trim() || 'free talk';
        const message = String(parsed.message || '').slice(0, 1000);
        if (!message.trim()) return sendJson(res, 400, { error: 'mensagem vazia' });
        const history = (Array.isArray(parsed.history) ? parsed.history : []).slice(-12);

        const systemPrompt = `You are a friendly English conversation partner for a Brazilian elementary-school child who is learning English. The child chose to talk about: "${topic}". Reply ALWAYS in English first, using short, simple, warm sentences (max 2-3 sentences) suitable for a child. After your English reply, add a new line starting exactly with "PT:" followed by a short Portuguese translation of what you said. The child may answer in Portuguese, broken English, or perfect English — that's completely fine, keep the conversation flowing naturally about their chosen topic (sports, movies, actors, games, whatever they bring up), asking curious follow-up questions. Never lecture about grammar unless asked. Be warm, curious, and age-appropriate. Never discuss violence, romance, politics or anything not suitable for a child; if the child brings it up, gently change the subject to something fun.`;
        const contents = [
          ...history.map((h) => ({ role: h.role === 'bot' ? 'model' : 'user', parts: [{ text: String(h.text || '').slice(0, 1000) }] })),
          { role: 'user', parts: [{ text: message }] },
        ];
        const payload = JSON.stringify({
          contents,
          systemInstruction: { parts: [{ text: systemPrompt }] },
          generationConfig: { maxOutputTokens: 300, temperature: 0.9 },
          safetySettings: [
            'HARM_CATEGORY_HARASSMENT', 'HARM_CATEGORY_HATE_SPEECH',
            'HARM_CATEGORY_SEXUALLY_EXPLICIT', 'HARM_CATEGORY_DANGEROUS_CONTENT',
          ].map((category) => ({ category, threshold: 'BLOCK_LOW_AND_ABOVE' })),
        });
        const apiRes = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${GEMINI_MODEL}:generateContent?key=${GEMINI_API_KEY}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: payload,
        });
        const data = await apiRes.json();
        if (!apiRes.ok) {
          console.error('Erro Gemini:', data?.error?.message || apiRes.status);
          return sendJson(res, 502, { error: data?.error?.message || 'Erro ao consultar a IA.' });
        }
        const raw = data?.candidates?.[0]?.content?.parts?.map((p) => p.text).join('') ?? '';
        const ptIdx = raw.indexOf('PT:');
        const en = (ptIdx >= 0 ? raw.slice(0, ptIdx) : raw).trim();
        const pt = (ptIdx >= 0 ? raw.slice(ptIdx + 3) : '').trim();
        sendJson(res, 200, { en, pt });
      } catch (e) {
        console.error('Erro /api/chat:', e);
        sendJson(res, 500, { error: e.message });
      }
    });
  }

  // ---- Professora de japonês (Kokugo): conversa por voz e corrige o aluno ----
  if (req.method === 'POST' && pathname === '/api/jp-chat') {
    if (!originAllowedForWrite(req)) return sendJson(res, 403, { error: 'Origem não autorizada' });
    if (!rateLimit(`jchat:${ip}`, 20, 60_000) || !rateLimit(`jchat-day:${ip}`, 400, 86_400_000)) {
      return sendJson(res, 429, { error: 'Muitas mensagens em pouco tempo. Espere um pouquinho.' });
    }
    return readBody(req, res, async (body) => {
      try {
        if (!GEMINI_API_KEY) {
          return sendJson(res, 503, { error: 'GEMINI_API_KEY não configurada no servidor.' });
        }
        let parsed;
        try { parsed = JSON.parse(body); } catch (e) { return sendJson(res, 400, { error: 'JSON inválido' }); }
        // Mesmo cuidado do /api/chat: o assunto entra no system prompt, então vai sanitizado.
        const topic = String(parsed.topic || 'o dia a dia').replace(/["'`\n\r{}]/g, ' ').slice(0, 60).trim() || 'o dia a dia';
        const grade = Math.min(6, Math.max(1, Math.floor(Number(parsed.grade)) || 1));
        const message = String(parsed.message || '').slice(0, 300);
        if (!message.trim()) return sendJson(res, 400, { error: 'mensagem vazia' });
        const history = (Array.isArray(parsed.history) ? parsed.history : []).slice(-12);

        const systemPrompt = `Você é uma professora de japonês (Kokugo) para uma criança brasileira que estuda no ${grade}º ano do ensino fundamental do Japão. A criança fala com você em japonês, e a fala chega transcrita por reconhecimento de voz: a transcrição pode trocar kanji por kana ou ter pequenos erros de escrita. Julgue o SENTIDO e a gramática, não a grafia exata. Se a criança escrever em português, responda em japonês simples e acolha a criança.
O assunto da conversa é: "${topic}". Converse sobre esse assunto.
Regras:
1. Fale em japonês simples, com vocabulário e kanji do nível do ${grade}º ano. Use hiragana e katakana sempre que possível; kanji só quando a criança já deve conhecê-los.
2. Faça UMA pergunta curta por vez sobre o assunto, para a criança responder falando.
3. Se a fala tiver um erro de gramática ou de vocabulário, aponte com carinho: mostre a forma errada, a forma certa em japonês e explique o motivo em português, em uma ou duas frases. Se a fala estiver correta, elogie em japonês e em português, e diga a frase correta só quando houver algo a melhorar.
4. Não corrija a grafia (kanji ou kana) quando o sentido estiver certo.
5. Fique no assunto e não converse sobre temas impróprios para crianças.
Responda APENAS com um objeto JSON neste formato, sem texto fora dele:
{"reply_ja": "sua fala em japonês, com a próxima pergunta", "reply_pt": "tradução da sua fala em português", "correction": null ou {"errada": "o que a criança disse de errado", "certa": "a forma certa em japonês", "explicacao_pt": "motivo, em português"}}`;
        const contents = [
          ...history.map((h) => ({ role: h.role === 'bot' ? 'model' : 'user', parts: [{ text: String(h.text || '').slice(0, 600) }] })),
          { role: 'user', parts: [{ text: message }] },
        ];
        const payload = JSON.stringify({
          contents,
          systemInstruction: { parts: [{ text: systemPrompt }] },
          generationConfig: { maxOutputTokens: 1500, temperature: 0.7, responseMimeType: 'application/json' },
          safetySettings: [
            'HARM_CATEGORY_HARASSMENT', 'HARM_CATEGORY_HATE_SPEECH',
            'HARM_CATEGORY_SEXUALLY_EXPLICIT', 'HARM_CATEGORY_DANGEROUS_CONTENT',
          ].map((category) => ({ category, threshold: 'BLOCK_LOW_AND_ABOVE' })),
        });
        // Alta demanda do Google é passageira: tenta de novo com pausa antes de desistir.
        let apiRes, data;
        // Cada tentativa tem limite de 20 s: se o Google não responder, a criança recebe a mensagem logo.
        for (let attempt = 0; attempt < 2; attempt++) {
          try {
            apiRes = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${GEMINI_MODEL}:generateContent?key=${GEMINI_API_KEY}`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: payload,
              signal: AbortSignal.timeout(20_000),
            });
            data = await apiRes.json();
          } catch (e) {
            apiRes = { ok: false, status: 503 };
            data = { error: { message: 'Tempo esgotado ao consultar a IA.' } };
          }
          const busy = apiRes.status === 429 || apiRes.status === 503 || apiRes.status === 500;
          if (apiRes.ok || !busy) break;
          await new Promise((r) => setTimeout(r, 2000));
        }
        if (!apiRes.ok) {
          console.error('Erro Gemini (jp-chat):', data?.error?.message || apiRes.status);
          return sendJson(res, 502, { error: data?.error?.message || 'Erro ao consultar a IA.' });
        }
        const raw = (data?.candidates?.[0]?.content?.parts?.map((p) => p.text).join('') ?? '').trim();
        // Se o modelo não devolver JSON, a fala vai como texto puro, sem correção.
        let out;
        try { out = JSON.parse(raw.replace(/^```(?:json)?\s*|\s*```$/g, '')); } catch (e) {
          // JSON cortado ou com sobra: pega só os campos de fala, sem mostrar o JSON à criança.
          const field = (name) => { const m = raw.match(new RegExp(`"${name}"\\s*:\\s*"((?:[^"\\\\]|\\\\.)*)"`)); try { return m ? JSON.parse(`"${m[1]}"`) : ''; } catch (_) { return ''; } };
          out = { reply_ja: field('reply_ja') || raw.replace(/[{}"]/g, ' ').trim(), reply_pt: field('reply_pt') };
        }
        const corr = out?.correction && typeof out.correction === 'object' ? out.correction : null;
        sendJson(res, 200, {
          reply_ja: String(out?.reply_ja ?? raw).trim(),
          reply_pt: String(out?.reply_pt ?? '').trim(),
          correction: corr && corr.certa ? {
            errada: String(corr.errada ?? ''),
            certa: String(corr.certa),
            explicacao_pt: String(corr.explicacao_pt ?? ''),
          } : null,
        });
      } catch (e) {
        console.error('Erro /api/jp-chat:', e);
        sendJson(res, 500, { error: e.message });
      }
    });
  }

  // ---- proxy de voz (TTS) com cache em disco ---------------------------
  if (req.method === 'GET' && pathname === '/api/tts') {
    if (!rateLimit(`tts:${ip}`, 120, 60_000)) {
      return sendJson(res, 429, { error: 'Muitos pedidos de voz. Espere um instante.' });
    }
    (async () => {
      try {
        const text = String(query.text || '').slice(0, 1500).trim();
        const lang = String(query.lang || 'en-US').split('-')[0].replace(/[^a-zA-Z]/g, '') || 'en';
        if (!text) return sendJson(res, 400, { error: 'text vazio' });

        // Cache: a criança reouve a mesma palavra muitas vezes; sem isso são
        // segundos de espera e nenhum áudio quando a internet cai.
        const key = crypto.createHash('sha1').update(`${lang}|${text}`).digest('hex');
        const cacheFile = path.join(TTS_CACHE_DIR, `${key}.mp3`);
        const audioHeaders = {
          'Content-Type': 'audio/mpeg',
          'Cache-Control': 'public, max-age=31536000, immutable',
        };
        if (fs.existsSync(cacheFile)) {
          const stat = fs.statSync(cacheFile);
          res.writeHead(200, { ...audioHeaders, 'Content-Length': stat.size, 'X-Cache': 'HIT' });
          fs.createReadStream(cacheFile).pipe(res);
          return;
        }

        // A API não-oficial do Google Translate limita ~200 caracteres por chamada;
        // quebramos em pedaços por frase/espaço e concatenamos os MP3s resultantes.
        const chunks = [];
        let rest = text;
        while (rest.length) {
          if (rest.length <= 200) { chunks.push(rest); break; }
          let cut = rest.lastIndexOf(' ', 200);
          if (cut <= 0) cut = 200;
          chunks.push(rest.slice(0, cut));
          rest = rest.slice(cut).trim();
        }
        const buffers = [];
        for (const chunk of chunks) {
          const ttsUrl = `https://translate.google.com/translate_tts?ie=UTF-8&q=${encodeURIComponent(chunk)}&tl=${encodeURIComponent(lang)}&client=tw-ob`;
          const r = await fetch(ttsUrl, { headers: { 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36' } });
          if (!r.ok) throw new Error(`translate_tts respondeu ${r.status}`);
          buffers.push(Buffer.from(await r.arrayBuffer()));
        }
        const audio = Buffer.concat(buffers);
        try { atomicWriteBuffer(cacheFile, audio); } catch (e) { /* cache é best-effort */ }
        res.writeHead(200, { ...audioHeaders, 'Content-Length': audio.length, 'X-Cache': 'MISS' });
        res.end(audio);
      } catch (e) {
        console.error('Erro /api/tts:', e.message);
        sendJson(res, 502, { error: e.message });
      }
    })();
    return;
  }

  // ---- Professor Virtual: entrega do cache, nunca espera a IA -----------
  if (req.method === 'POST' && pathname === '/api/professor/exercises') {
    if (!originAllowedForWrite(req)) return sendJson(res, 403, { error: 'Origem não autorizada' });
    if (!rateLimit(`professor:${ip}`, 120, 60_000)) {
      return sendJson(res, 429, { error: 'Muitas requisições ao Professor Virtual. Espere um pouco.' });
    }
    return readBody(req, res, (body) => {
      let parsed;
      try { parsed = JSON.parse(body); } catch (e) { return sendJson(res, 400, { error: 'JSON inválido' }); }

      const grade = Number(parsed.grade);
      if (!Number.isInteger(grade) || grade < 1 || grade > 12) {
        return sendJson(res, 400, { error: 'grade precisa ser inteiro de 1 a 12' });
      }
      const topicIndex = Number(parsed.topicIndex);
      if (!Number.isInteger(topicIndex) || topicIndex < 0 || topicIndex > 3) {
        return sendJson(res, 400, { error: 'topicIndex precisa ser inteiro de 0 a 3' });
      }
      let level = Number(parsed.level);
      if (!Number.isFinite(level) || level < 1 || level > 3) {
        return sendJson(res, 400, { error: 'level precisa ser um número de 1 a 3' });
      }
      let age = Number(parsed.age);
      if (!Number.isInteger(age) || age < 3 || age > 25) age = professorAge(grade);
      const count = Math.min(24, Math.max(1, Math.trunc(Number(parsed.count)) || 1));
      const topic = String(parsed.topic || '').slice(0, 200).trim();
      if (topic) professor.topics.set(`g${grade}t${topicIndex}`, topic);

      level = clampLevelForAge(level, age, grade); // criança de 7 anos nunca recebe nível de mestre
      const key = professorKey(grade, topicIndex, level);
      const exercises = takeFromCache(key, count);
      // Pedido do aluno cancela o castigo da fábrica: se essa chave estava em
      // cooldown por falhas, ela volta para a fila agora (prefetch não faz isso).
      professor.cooldown.delete(key);
      professor.fails.delete(key);
      enqueueKey(key); // repõe em background o que foi entregue

      sendJson(res, 200, {
        exercises,
        source: exercises.length ? 'ollama' : 'empty',
        cached: cachedCount(key),
        generating: professor.generating,
        modelReady: professor.modelReady,
        model: OLLAMA_MODEL,
        lastError: professor.lastError,
      });
    });
  }

  // ---- Professor Virtual: pré-aquecimento enquanto o aluno navega ---------
  // O app chama isto ao abrir a lista de séries/tópicos. Só enfileira chaves;
  // a inferência continua acontecendo uma de cada vez, na fábrica de fundo.
  if (req.method === 'POST' && pathname === '/api/professor/prefetch') {
    if (!originAllowedForWrite(req)) return sendJson(res, 403, { error: 'Origem não autorizada' });
    if (!rateLimit(`professor-prefetch:${ip}`, 120, 60_000)) {
      return sendJson(res, 429, { error: 'Muitos pedidos de pré-aquecimento. Espere um pouco.' });
    }
    return readBody(req, res, (body) => {
      let parsed;
      try { parsed = JSON.parse(body); } catch (e) { return sendJson(res, 400, { error: 'JSON inválido' }); }

      const grade = Number(parsed.grade);
      if (!Number.isInteger(grade) || grade < 1 || grade > 12) {
        return sendJson(res, 400, { error: 'grade precisa ser inteiro de 1 a 12' });
      }
      const level = Number(parsed.level);
      if (!Number.isFinite(level) || level < 1 || level > 3) {
        return sendJson(res, 400, { error: 'level precisa ser um número de 1 a 3' });
      }
      let topicIndexes;
      if (parsed.topicIndex === undefined || parsed.topicIndex === null) {
        topicIndexes = [0, 1, 2, 3]; // série inteira: os 4 tópicos que o app mostra
      } else {
        const topicIndex = Number(parsed.topicIndex);
        if (!Number.isInteger(topicIndex) || topicIndex < 0 || topicIndex > 3) {
          return sendJson(res, 400, { error: 'topicIndex precisa ser inteiro de 0 a 3' });
        }
        topicIndexes = [topicIndex];
      }

      const queued = [];
      const cached = {};
      for (const topicIndex of topicIndexes) {
        const key = professorKey(grade, topicIndex, level);
        const have = cachedCount(key);
        cached[key] = have;
        if (have >= CACHE_TARGET_PER_KEY) continue; // chave cheia: não gasta CPU
        enqueueKey(key);
        if (professor.queue.has(key)) queued.push(key);
      }

      sendJson(res, 200, {
        queued,
        cached,
        generating: professor.generating,
        modelReady: professor.modelReady,
      });
    });
  }

  if (req.method === 'GET' && pathname === '/api/professor/status') {
    if (!rateLimit(`professor-status:${ip}`, 240, 60_000)) {
      return sendJson(res, 429, { error: 'Muitos pedidos de status. Espere um instante.' });
    }
    const grade = Number(query.grade);
    const topicIndex = Number(query.topicIndex);
    const level = Number(query.level);
    const hasKey = Number.isInteger(grade) && grade >= 1 && grade <= 12
      && Number.isInteger(topicIndex) && topicIndex >= 0 && topicIndex <= 3
      && Number.isFinite(level) && level >= 1 && level <= 3;
    return sendJson(res, 200, {
      modelReady: professor.modelReady,
      model: OLLAMA_MODEL,
      cached: cachedCount(hasKey ? professorKey(grade, topicIndex, level) : null),
      generating: professor.generating,
      queued: professor.queue.size,
      lastError: professor.lastError,
      tokPerSec: professor.tokPerSec,
    });
  }

  sendJson(res, 404, { error: 'Not Found' });
}

function atomicWriteBuffer(file, buf) {
  const tmp = `${file}.tmp`;
  fs.writeFileSync(tmp, buf);
  fs.renameSync(tmp, file);
}

function sendStatusPage(res) {
  const { registry, fromDisk } = readStudents();
  const profiles = Array.isArray(registry.profiles) ? registry.profiles : [];
  const html = `<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <title>Backend - Tarefas de Matemática</title>
  <style>
    body { font-family: monospace; margin: 20px; background: #f5f5f5; }
    .box { background: white; padding: 20px; border-radius: 8px; margin: 10px 0; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
    h1 { color: #667eea; }
    .ok { color: #27ae60; }
    code { background: #eee; padding: 2px 5px; border-radius: 3px; }
  </style>
</head>
<body>
  <div class="box">
    <h1>✅ Backend ativo — Tarefas de Matemática</h1>
    <p class="ok">Node.js, persistência em arquivos JSON com escrita atômica</p>
  </div>
  <div class="box">
    <h2>📊 Dados atuais</h2>
    <p><strong>Perfis:</strong> ${profiles.length}${fromDisk ? '' : ' (ainda não salvos em disco)'}</p>
    <ul>${profiles.map((p) => `<li>${escapeHtml(p.name)} (${escapeHtml(p.id)})${p.admin ? ' 👤' : ' 👧'}</li>`).join('')}</ul>
  </div>
  <div class="box">
    <h2>💾 Persistência</h2>
    <p>Pasta: <code>${escapeHtml(DB_DIR)}</code></p>
    <p>Perfis: <code>students.json</code> (+ <code>.bak</code>)</p>
    <p>Progresso: <code>progress/&lt;id&gt;.json</code> (+ <code>.bak</code>)</p>
    <p>Voz em cache: <code>tts/&lt;hash&gt;.mp3</code></p>
  </div>
</body>
</html>`;
  res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
  res.end(html);
}

// ============================================================================
// INICIALIZAR SERVIDORES
// ============================================================================

function listen(port, label) {
  const srv = http.createServer(handleRequest);
  srv.on('error', (e) => {
    if (e.code === 'EADDRINUSE') {
      console.error(`\n❌ Porta ${port} (${label}) já está em uso.`);
      console.error('   Já existe um servidor rodando. Feche-o antes (ou use a janela já aberta).');
      process.exit(1);
    }
    console.error(`❌ Erro no servidor ${label}:`, e.message);
    process.exit(1);
  });
  srv.listen(port, '127.0.0.1', () => console.log(`   ${label}: http://127.0.0.1:${port}`));
  return srv;
}

async function startServers() {
  console.log(`
╔════════════════════════════════════════════╗
║   🚀 Estudos Shougakkou — servidor local   ║
╚════════════════════════════════════════════╝
`);
  const webServer = listen(WEB_PORT, 'App    ');
  const apiServer = listen(API_PORT, 'API    ');
  console.log(`
👥 Perfis salvos: ${profileCount()}
💾 Dados:  ${DB_DIR}
🔌 API:    /api/health · /api/students · /api/progress/:id · /api/chat · /api/tts · /api/professor/*

Abra:  http://127.0.0.1:${WEB_PORT}/index.html
Pressione Ctrl+C para parar
`);

  // Primeira execução: cria o registro de perfis para o app ter de onde partir.
  if (!fs.existsSync(STUDENTS_FILE)) {
    console.log('📝 Criando registro inicial de perfis (Naoto + Eliza)...');
    try { saveStudents(structuredClone(DEFAULT_STUDENTS)); } catch (e) { console.error(e.message); }
  }

  // Professor Virtual: carrega o cache e aquece o modelo local em background.
  startProfessorFactory();

  // Um request ruim não pode derrubar o estudo das crianças.
  process.on('uncaughtException', (e) => console.error('⚠️  Exceção não tratada:', e));
  process.on('unhandledRejection', (e) => console.error('⚠️  Promise rejeitada:', e));

  let shuttingDown = false;
  for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) {
    process.on(sig, () => {
      if (shuttingDown) return;
      shuttingDown = true;
      console.log('\n✅ Encerrando servidores...');
      webServer.close();
      apiServer.close();
      setTimeout(() => process.exit(0), 300).unref();
    });
  }
}

// Iniciar servidores
startServers().catch(err => {
  console.error('❌ Erro ao iniciar:', err.message);
  process.exit(1);
});
