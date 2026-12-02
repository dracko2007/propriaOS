# Propria — linguagem e sistema operacional

Projeto completo do **Propria OS** e da **linguagem Propria**: código-fonte,
documentação, notas de build e relatórios, publicados para auditoria e
versionamento.

## Estrutura

- **`linguagem-propria/`** — a linguagem: interpretador (Python), motor nativo
  em C (`motor-c/`), compilador Propria→C (`compilador.py`, `compilado/`),
  motor auto-hospedado (`motor.propria`), módulos, exemplos, testes,
  `Manual-Propria.md`, `ESPECIFICACAO.md`, `ROADMAP.md`, `GUI.md`,
  `NUCLEO-IA.md`.
- **`propria-os/`** — o sistema operacional: overlay-fonte (`overlay/`),
  documentação do sistema de atualizações (`SISTEMA-OTA.md`) e as árvores de
  todas as builds (`build87/` … `build106/`) com scripts de montagem,
  componentes versionados, instalador, desktop e apps em `.propria`, drivers
  de teste e as NOTAS de cada build.

## O que NÃO está neste repositório

- **A chave privada de assinatura das atualizações OTA — nunca.** Só a chave
  pública de verificação está aqui (`propria-os/assinatura/chave-publica.pem`).
- **Binários e artefatos**: imagens ISO/.img, pacotes `.apk`/`.tar.gz`,
  binários compilados, PDF, imagens/screenshots e logs de execução de VM. O
  conhecimento desses testes está resumido nas NOTAS de cada build.
- **Payloads de pacotes de terceiros não modificados** (dados do X11, base
  MIME, Qt6, biblioteca padrão do Python, ALSA, fontes, temas padrão): são
  idênticos aos dos pacotes Alpine 3.21 e ficaram fora para o repositório
  conter o projeto. O estado exato da ISO 9.1.2 está coberto, arquivo a
  arquivo, pelo `MANIFESTO.sha256` do pacote de auditoria
  `propria-os-9.1.2-fontes.tar.gz` (sha256
  `ca2b59acf4f1ec6f5d1accb5441c32009b497c9fe25794b345c63a65a3b9d920`).

## Versões de referência

- Propria OS **9.1.2** (ISO entregue; componentes: motor 9.5, shell 9.5.3,
  desktop 9.3.0, apps 9.3.2, serviços 9.4.1) — fontes em `build103/`,
  `build104/` e `build105/`.
- Rodada seguinte em `build106/` (motor 9.6, desktop 9.4.0, apps 9.3.3,
  shell 9.5.4, serviços 9.4.2).
