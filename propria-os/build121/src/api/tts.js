// /api/tts — proxy do Google Translate TTS para o site publicado (o navegador não pode chamá-lo direto: CORS).
// Mesmo contrato do server.js: ?lang=pt-BR&text=... → audio/mpeg.
export default async function handler(req, res) {
  const text = String(req.query.text || "").slice(0, 1500).trim();
  const lang = String(req.query.lang || "en-US").split("-")[0].replace(/[^a-zA-Z]/g, "") || "en";
  if (!text) return res.status(400).json({ error: "text vazio" });

  // o Google aceita ~200 caracteres por chamada: quebra no espaço e concatena os MP3
  const chunks = [];
  let rest = text;
  while (rest.length) {
    if (rest.length <= 200) { chunks.push(rest); break; }
    let cut = rest.lastIndexOf(" ", 200);
    if (cut <= 0) cut = 200;
    chunks.push(rest.slice(0, cut));
    rest = rest.slice(cut).trim();
  }
  try {
    const buffers = [];
    for (const chunk of chunks) {
      const r = await fetch(
        `https://translate.google.com/translate_tts?ie=UTF-8&q=${encodeURIComponent(chunk)}&tl=${encodeURIComponent(lang)}&client=tw-ob`,
        { headers: { "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36" } },
      );
      if (!r.ok) throw new Error(`translate_tts respondeu ${r.status}`);
      buffers.push(Buffer.from(await r.arrayBuffer()));
    }
    res.setHeader("Content-Type", "audio/mpeg");
    res.setHeader("Cache-Control", "public, s-maxage=31536000, max-age=31536000, immutable");
    res.status(200).send(Buffer.concat(buffers));
  } catch (e) {
    res.status(502).json({ error: e.message });
  }
}
