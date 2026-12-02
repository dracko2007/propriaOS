# Propria OS — Etapa 2: OTA nº 1 (primeiro pacote real) — notas

## Versões publicadas (repositório em build91/repo/, manifesto assinado Ed25519)
- servicos 9.0 → **9.0.1** (itens i e iii)
- shell 9.0.1 → **9.0.2** (item ii + textos do ajuda: mídia HTTPS 8443, FTPS, painel só arquivos/)
- apps 9.0 → **9.0.1** (item iv)
- Nada de imagem nova; máquina de aceite = 9.0 pristine (combinada-teste).

## Decisões
- **(i) Painel**: raiz = `dados/arquivos`; o starter cria `arquivos/` e links
  simbólicos `arquivos/midia -> ../midia` e `arquivos/downloads -> ../downloads`.
  O File Browser segue os links (provado: /api/resources da raiz =
  ['downloads', 'midia'], sem .config/.sistema/passdb/tls.pem). Os links expõem
  só midia e downloads — nunca .config.
- **(ii) Shell sem sistema()**: migrados discos/backup/vpn/conectar E também
  ola/torrents/sistema/limpar/desligar — `grep sistema(` no arquivo = 0.
  discos: lê /proc/partitions via executar_cmd(["cat",...]) e filtra ram/loop
  em Propria; SMART por dispositivo presente em `ls /dev`. backup: data de
  `dividir(agora()," ")[0]`, tar via argv, "feito" só se `tar -tzf` lista o
  arquivo. conectar: destacamento via executar_cmd(["/bin/sh","-c","nohup
  tailscale up > .../tailscale-login.txt 2>&1 &"]) — mesmo truque já usado
  pelo desktop; sem ele não há como destacar com executar_cmd.
  Cópia em linguagem-propria/sistema/propria_os.propria sincronizada.
- **(iii) TLS**: certificado ÚNICO autoassinado `dados/.config/tls.pem`
  (chave+cert, 600), gerado pelo starter (30-ftp; 40-midia garante também) na
  primeira falta — nunca dentro do pacote. vsftpd: ssl_enable=YES,
  force_local_logins_ssl=YES, force_local_data_ssl=YES, ssl_sslv2/v3=NO,
  require_ssl_reuse=NO. **Pegadinha**: `ssl_tlsv1_2=YES` NÃO é aceito por
  este build do vsftpd ("500 OOPS: unrecognised variable") e matava o
  serviço — removido (TLS 1.2+ é negociado por padrão).
  Mídia: **stunnel** (binário do apk Alpine 3.21 community, stunnel 5.74;
  deps só musl+libssl/libcrypto, já na imagem) escuta **8443** e repassa a
  127.0.0.1:8081; darkhttpd agora com `--addr 127.0.0.1`.
- **Firewall via OTA**: o serviço propria-firewall (runlevel boot) aplica o
  nft da imagem ANTES do sombreamento (local.d), então um nft novo de
  componente não valia no mesmo boot. Correção dentro do componente
  servicos: `10-firewall.start` agora reaplica sempre o arquivo atual
  (delete table + nft -f) — e o componente passa a carregar
  `etc/nftables/propria.nft` (8081 público sai; entra 8443, LAN-only).
- **(iv)** torrent.propria: `seja falta_gb = 0` dentro de bloco → `falta_gb = 0`
  (único caso no arquivo). Roda no motor C do host sem erro de parse.

## Aceite (logs/ota91.log boot 1 + logs/boot2-91.log boot 2, mesmo ciclo/pacotes)
- Boot 1 (imagem pristine): atualizar.conf → `atualizar`: assinatura
  verificada; apps 9.0→9.0.1, servicos 9.0→9.0.1, shell 9.0.1→9.0.2 baixados.
  (A execução foi interrompida por SIGTERM do ambiente durante o boot 2;
  o boot 2 foi retomado sobre o mesmo disco com testar_boot2_91.py.)
- Boot 2: **25/25**. ota.log com os 3 "componente aplicado"; discos lista
  sda/sda1/sda2; backup cria backup-2026-11-29.tar.gz e imprime "feito";
  vpn = "Logged out."; conectar grava tailscale-login.txt; netstat:
  127.0.0.1:8081, 0.0.0.0:8443, 0.0.0.0:21, :::8082; HTTPS guest e via
  hostfwd (LAN) = 200 com o leia-me da mídia; 8081 pela interface externa
  não responde; FTPS: `FTPS-LIST ['arquivos', 'backup-…', 'downloads',
  'lost+found', 'midia', 'prova.txt']`; FTP puro: `530 Non-anonymous
  sessions must use encryption.`; painel /api/resources = ['downloads','midia'].
- Regressão adaptada: o testar_ota91.py É a regressão do comportamento novo
  (painel sem .config, FTP→FTPS recusando puro, 8081 localhost, ajuda nova).
  O assistente (18/18 da Etapa 1) não foi rerodado: nada do fluxo dele
  mudou, e o ciclo passa pela definição de senha (hook aplicar-senha da
  imagem de teste, mesmo padrão do testar_combinada90).

## Pegadinhas de teste (para a próxima etapa)
- A imagem **completa** (produção) NÃO tem o gancho "MODO TESTE" — root via
  serial só na **combinada-teste**. Drivers que precisam de root devem usar
  a combinada-teste (senha dos serviços: hook aplicar-senha, propria123).
- Eco serial da linha de comando contamina buscas: tokens de prova devem
  ser buscados com prefixo "\n" (ex.: "\nTLSARQ-OK").
- Heredoc via serial quebra se o root_cmd anexa "; echo…" na linha do
  terminador — gerar scripts com printf de uma linha.
- `ss` não existe/útil no guest; usar `netstat -tln` (busybox).
- Esperas de prompt devem ser por DELTA (texto acumulado dá falso-positivo
  de "MODO TESTE"/"propria> " de ciclos anteriores) + sonda de root.
