# build103 — shell 9.5.2 (comando `wifi`) + manifesto OTA v9

## O que mudou
- Componente **shell 9.5.1 → 9.5.2**: novo comando `wifi` no shell
  (`wifi` / `wifi status` / `wifi listar` / `wifi conectar <rede>`),
  listado no `ajuda`. Sem `sistema()` — só `executar_cmd`.
  - `wifi status`: lê o estado do `rede.sh` (tipo|ssid|detalhe) e
    mostra "Rede: cabo (IP ...)" / "Rede: Wi-Fi <ssid> (IP ...)" /
    "Rede: sem conexao" (com dica quando há rede salva).
  - `wifi listar`: `rede.sh escanear` e lista os SSIDs.
  - `wifi conectar <rede>`: pede a senha com eco desligado (mesmo
    padrão de `usuarios adicionar`), grava arquivo temporário 0600
    com ssid=/senha= (apagado pelo rede.sh; o shell também dá
    `rm -f` depois), conecta via rede.sh e, SÓ em caso de sucesso,
    grava `dados/.config/rede.conf` (0600) para reconectar no boot.
    Em caso de falha, a rede salva anterior é mantida. A senha
    nunca aparece em log nem na tela.
  - Boot-apply no shell: a imagem 9.1 NÃO tem o starter
    `04-rede.start` (ele só existe na 9.1.1), então o shell, ao
    subir, aplica a rede salva em segundo plano (uma vez por boot,
    trava em /tmp/rede-boot.lock, log em
    dados/.sistema/rede-boot.log) — SÓ quando o starter não existe
    (guarda `test -f /etc/local.d/04-rede.start`) e há wifi_ssid
    no rede.conf. Com cabo ligado, o rede.sh prefere o cabo.
- **rede.sh** (do instalador 9.1.1, build101) passa a vir no
  componente shell, em `opt/propria/sistema/rede.sh`, com uma
  correção: `esc()` escapa `\` e `"` no SSID e na senha ao gerar
  o wpa_supplicant.conf (antes, senha com `"` quebrava o arquivo).
- **Fecho wpa_supplicant** no componente shell (mesmo conjunto
  provado na 9.1.1, extraído do apkovl101): usr/sbin/
  wpa_supplicant, wpa_cli, wpa_passphrase + usr/lib/libnl-3,
  libnl-genl-3, libpcsclite (+ symlinks). A imagem 9.1 NÃO tem
  esses binários — sem eles o `wifi` não funcionaria num sistema
  instalado da 9.1.
- Fonte: `build102/componentes/shell/` (= o pacote 9.5.1 publicado,
  conferido idêntico ao tarball). **Atenção: a árvore
  `build100/componentes/shell/` estava DEFASADA na 9.5.0 (sem o
  `reiniciar`)** — a sincronização dela para 9.5.2 fica para o
  momento da publicação, junto com o manifesto v9.

## Pacote e repositório de teste (build103/repo/)
- `shell-9.5.2.tar.gz` sha256 FINAL
  `aec928b33d256f08c20ca35c18a7e07457048a9d010e58e5d43f54f46a1b7222`
- Manifesto v9 (teste) FINAL: sha256
  `489993ee492493f9165ab07afd817ccd13f03c86c00dbe41284c44dfe36e4535`,
  `anterior` = sha256 do v8 publicado
  (`aa36358b4c45e1e3232eb51e3ac4179d0b938878dc80f81760251cf91a72052e`
  — conferido), assinatura Ed25519 verificada com a chave pública.
- `manifesto-v8.json` (cópia do v8) está na raiz do build103,
  fora do repo de teste.
- O pacote/manifestos passaram por 3 versões durante o aceite
  (7ddb2a5d… → 8020adc3… → aec928b3…) por causa das duas correções
  no `escanear` do rede.sh (abaixo); só a última foi publicada.

## Correções no `escanear` (achado do aceite — `wifi listar` a frio)
- Rodada 1: listar a frio 0/11 — janela fixa (1 s + 5 s) curta
  demais sob carga TCG.
- Correção 1: poll de prontidão do supplicant (até ~10 s) e de
  resultados (até ~15 s). Rodada 2: 1/2 a frio.
- Correção 2: re-emissão do `scan` quando a janela volta vazia
  (até 3 tentativas de ~10 s). Rodada 3: **3/3 a frio** (25 s,
  12 s, 11 s) — aceite do listar fechado. O primeiro scan após o
  supplicant subir pode se perder na inicialização; a re-emissão
  cobre o caso. Tempos de scan a frio de até ~25 s são normais
  neste ambiente; em hardware real tende a ser mais rápido.

## PUBLICAÇÃO (manifesto v9 em build100/repo/)
- `shell-9.5.1.tar.gz` removido; `shell-9.5.2.tar.gz` +
  `manifesto.json` (v9, sha 489993ee…) + `manifesto.json.sig`
  copiados de build103/repo. Verificado no destino: versao 9,
  anterior = aa36358b… (v8), shell sha = aec928b3… (confere com
  o pacote), assinatura verificada com a chave pública.
- Árvore canônica `build100/componentes/shell/` sincronizada com
  a 9.5.2 (estava defasada na 9.5.0, sem o `reiniciar` — a base
  deste trabalho foi `build102/componentes/shell/`, idêntica ao
  pacote 9.5.1 publicado). `diff -r` limpo.
- A cópia em `linguagem-propria/sistema/propria_os.propria`
  continua defasada (muito mais antiga que a 9.5.1) e NÃO foi
  tocada — não empacotar dela.

## Provas no host
- `propria_os.propria` roda no motor Python E no motor C do host
  (o mesmo que roda o shell em produção): `ajuda` lista wifi;
  `wifi status`/`wifi listar` respondem o caminho "sem suporte"
  (sem wpa_supplicant no host); `wifi conectar` sem argumento
  mostra o uso; `sair` encerra. (`/tmp/smoke103`, descartável.)
- `sh -n rede.sh` OK.

## Aceite em VM (a fazer — ver briefing do agente de aceite)
- Atualizar v8→v9 baixa SÓ o shell; `ajuda` lista wifi; `wifi
  status`/`listar`/`conectar` contra AP simulado (hwsim, mesmo
  padrão do aceite Wi-Fi do instalador); senha ausente dos logs;
  rede.conf 0600; persistência pós-reboot via boot-apply do shell;
  regressão desligar/reiniciar.

## Verificação final independente (2026-12-01, contra os artefatos PUBLICADOS)
- Manifesto v9 publicado re-verificado: sha256
  `489993ee492493f9165ab07afd817ccd13f03c86c00dbe41284c44dfe36e4535`,
  `anterior` = sha256 do v8 (`aa36358b…`, conferido contra a cópia
  `manifesto-v8.json`), assinatura Ed25519 **verificada** com a
  chave pública (`openssl pkeyutl -verify` → "Signature Verified
  Successfully"). Pacote `shell-9.5.2.tar.gz` = `aec928b3…` nos
  dois repositórios e no manifesto. `diff -r` entre o tarball e a
  árvore canônica `build100/componentes/shell/` limpo.
- Smoke no host (motor Python, layout staged): `ajuda` lista wifi;
  sem suporte, `wifi status`/`listar` respondem o caminho
  "Wi-Fi indisponivel… Rode 'atualizar'…"; `wifi conectar` sem
  argumento mostra o uso; `sair` encerra.
- **Fase 2b FINAL (persistência sem cabo, artefatos finais):
  20/20** (`logs/aceite103-fase2b-final.log`,
  `testar_fase2b_final.py`, transcript
  `logs/transcript-fase2b-final.txt`). A fase2b anterior (13/13)
  correra contra uma iteração anterior do manifesto; esta rodada
  fecha a lacuna. Boot `-nic none`: `wifi status` mostra
  "Rede: Wi-Fi RedeTeste (IP 192.168.77.10)" SEM conectar
  manual (boot-apply); `rede` mostra só wlan0 com 192.168.77.10
  e NENHUM eth0; `wifi listar` mostra RedeTeste; `desligar`
  encerra a VM de verdade; senha ausente do transcript; disco:
  shell 9.5.2, manifestos 8+9, índice com sha-v8 e sha-v9-final,
  9.json com o pacote final, rede.conf 0600 com
  wifi_ssid=RedeTeste, `.wifi-conectar.tmp` removido, senha
  ausente de ota/rede-boot/ap-boot.log, rede-boot.log registra
  "Wi-Fi (RedeTeste): 192.168.77.10".
- Aceite em VM contra os artefatos finais, somado:
  fase1 18/18 + fase2 32/32 (relistar2) + fase2b-final 20/20.
