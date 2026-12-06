# F3 — sondagem do caminho de áudio (coordenador, antes do guest)

Pergunta: existe player de áudio utilizável no OS para o [Ouvir] da IA,
sem inchar a rodada?

Achados nas árvores (build135/comp-servicos):
- O caminho de som do OS é **ALSA puro** (`amixer`/`asound.conf` tratados
  pelo `drivers.sh`; a bandeja usa `amixer get Master`). Sem PulseAudio
  como caminho de reprodução de apps (há `libpulse` só como dependência
  do pacote do ffmpeg).
- **ffmpeg 6.1.2** (que inclui `ffplay`) viaja no componente servicos em
  `opt/propria/pacotes-captura/` (~120 apks), mas é instalado **sob
  demanda** por `opt/propria/sistema/captura.sh habilitar` (é o pacote
  do gravador de tela). NÃO é garantido num sistema recém-instalado.
- `alsa-utils` (aplay — só WAV) está em `pacotes-drivers/`, também sob
  demanda. `mpg123` só tem as libs (no pacote do ffmpeg), sem binário
  próprio em nenhum pacote.

Conclusão da sondagem: o [Ouvir] é viável SEM pacote novo se usar o
`ffplay` do pacote de captura, com o estado honesto "sem reprodutor"
quando ele ainda não foi instalado (a ativação da Captura de tela o
instala pelo caminho sancionado do próprio OS). A prova final é no
guest: (1) ffplay presente? (2) toca um MP3 no dispositivo ALSA
emulado sem erro? Se as duas provarem, o [Ouvir] entra como patch
cirúrgico sobre o app entregue pela F2 (botão + fluxo `ia.py ouvir`:
sintetiza via `sintetizar_fala` → `resposta-voz.mp3` → ffplay). Se não
provar, fica o desenho e a frente vira separada, como o escopo permite.
