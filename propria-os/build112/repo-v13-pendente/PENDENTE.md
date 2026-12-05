# PENDENTE — renumeração OTA (decisão de 2026-12-03)

Aviso da conversa principal (2026-12-03 09:29 JST): a UI que o
dono criou (app Atualizador + ícones) será publicada como
**manifesto v12** por uma build114 separada (anterior = hash
da v11, `d88666f90f…`).

Consequência: o conjunto desta pasta (motor 9.7, shell 9.5.9,
desktop 9.4.3, apps 9.3.6, serviços 9.4.9) **não é mais a
v12 — passa a ser a v13**, encadeada a partir do hash da v12
quando ela for publicada.

Estado intencional desta pasta:

- Os 5 tarballs estão finais e NÃO mudam.
- `manifesto-RASCUNHO.json` (+ `.sig`) é o manifesto que foi
  preparado como v12 (versao 12, anterior = hash da v11,
  sha256 do arquivo
  `031ff094f671470f0562b1e909c36ff9877ba651f311861f298211e5504b19bd`).
  Fica guardado como rascunho/histórico — **número e campo
  "anterior" NÃO estão finalizados**.
- Quando a conversa principal passar o hash da v12 publicada:
  gerar `manifesto.json` com `versao: 13` e
  `anterior: <hash da v12>`, assinar com a chave privada do
  workspace, verificar a assinatura com a chave pública e só
  então o conjunto fica pronto — a publicação continua
  esperando a palavra do dono (regra do congelamento).

Os manifestos em `../repo-teste/` (v13/v14, g13–g16) foram
cadeias LOCAIS de teste do aceite em guest, ancoradas no
rascunho; nunca foram entregáveis nem publicados.
