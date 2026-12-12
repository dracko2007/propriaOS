# RUNBOOK-140 - Publicacao e aceite da v32.5

## Pacote (github-ota/v32.5/)

- manifesto.json sha256 e580d0c2baf6a75e38f578d39ebcade66ce56fd27cbf826722989984a42cce23
- anterior: e2ad06fad8824a766d339f0606daeae2475c750f136b23007cdf08ba038abee8 (v32)
- motor-9.18.tar.gz fef05ab8d05b8c217f3c24a2b70cfb7eb3ff09b5bc038a6875f7affa32867e6e
- shell-9.5.13.tar.gz 57b3294f5e9c436a37ede76498c6ed49f517c4c66efaf0cc0711c8c7c7ad4c46
- apps-9.3.35.tar.gz 08ff5063599526df516b7a3aa2101fffcd30bbae603ec35442d582957ad436a8
- desktop-9.4.30.tar.gz 0d6635db490ff8a0e2bd440a7a6300ddefa8264824e6514ab1511b71733bbd97
- servicos-9.4.34.tar.gz 1675b37021d3ddc2f86318919a94e82ad9fbd2a4c94fbc60308046004a4cfdff
- walk-link: manifesto-32.json/.sig (byte-exatos da v32)

## Ordem de publicacao (fluxo provado, gh_ota.py)

1. probe + get-release (release fixa ota, id 466430482)
2. manifesto-32.json e manifesto-32.json.sig
3. motor, shell, apps, desktop
4. servicos-9.4.34.tar.gz (o maior, por ultimo entre os tarballs)
5. manifesto.json e manifesto.json.sig POR ULTIMO
6. Conferir: get-release (nome e tamanho de cada asset) e
   download publico do manifesto.json sem credencial, com
   sha256 igual ao local.

## Aceite (fluxo do dono)

- Sem aceite em guest nesta rodada: publicar, o dono atualiza
  no hardware real (caminho v32 -> v32.5 pelo Atualizador) e
  os crashes viram log (pacotes em dados/.sistema/crashes/),
  que alimentam o aceite em andamento.
- Pontos de atencao no primeiro boot pos-OTA:
  - boot.log em dados/.sistema: 00-dados, 05-usuarios (guarda
    nova), 10-firewall (validacao nft -c), ecos honestos.
  - File Browser sobe como usuario filebrowser; qBittorrent
    com LocalHostAuth=true (o fluxo publicar passa a pedir a
    credencial do perfil).
  - IA local so em 127.0.0.1:8084.
  - Marca de sessao por uid: nada de /tmp/propria-sessao-fim
    global restante.
  - Configuracoes: salvar 4 redes Wi-Fi e conferir REDESOK e
    o rede.conf 0600 com as 4 redes.

## Fontes no GitHub

- Lote da rodada: build140-auditoria/ (staging dos componentes,
  empacotar-v32.5.py, build_iso.sh, NOTAS-140.md, RUNBOOK-140.md,
  provas/) + linguagem-propria atualizada (motor-c/propria.c
  9.18, Manual-Propria.md e .pdf, GUI.md).
- Nunca: chave privada, binarios fora do padrao das rodadas
  anteriores (o binario do motor viaja no tarball OTA, nao no
  git), ISOs.
