# Propria OS — Sistema de Atualização OTA (desde a 9.0)

A 9.0 é a última versão instalada por imagem. Daqui em diante, as
mudanças chegam como **componentes** pequenos, baixados pelo comando
`atualizar` no shell do Propria OS e aplicados no boot seguinte, com
rollback automático se algo quebrar.

## Componentes

O sistema é dividido em componentes versionados. Cada componente é uma
árvore de arquivos com caminhos relativos à raiz do sistema
(ex.: `opt/propria/sistema/propria_os.propria`,
`etc/local.d/20-torrent.start`) e um `versao.txt`.

| Componente | Conteúdo |
|---|---|
| `motor` | propria-c, propria, propria.py, motor.propria |
| `shell` | sistema/propria_os.propria e os scripts de senha |
| `desktop` | apps/desktop_sessao.propria, desktop_gui.propria, xinitrc, configuração do IceWM |
| `servicos` | starters `etc/local.d/05…90`, smb.conf, vsftpd.conf, minidlna.conf |
| `apps` | apps/cliente_torrent.propria, gerenciador.propria, torrent.propria |

Cópias no sistema:

- **Imagem** (base, nunca muda sem nova imagem):
  `/opt/propria/componentes/<nome>/`
- **Disco de dados** (ativos, vencem a imagem):
  `/opt/propria/dados/.sistema/componentes/<nome>/`

### Como o sombreamento funciona (um mecanismo só)

No boot, depois de montar o disco de dados (`00-dados`):

1. `01-atualizar.start` — aplica pendentes / rollback (abaixo).
2. `02-componentes.start` — copia cada componente ativo do disco de
   dados **sobre** os caminhos da imagem.
3. `03-expandir.start` — expansão do disco de dados (abaixo).

Como isso roda antes de todos os serviços (05+), do console e do
desktop, todos os componentes são resolvidos pelo mesmo caminho:
quem lê o arquivo depois do boot enxerga a versão do disco de dados,
se houver, senão a da imagem. Não é preciso semear nada no primeiro
boot — sem componentes no disco, o sistema é exatamente o da imagem.

O núcleo OTA (`01/02/03`, `sistema/ota/*.py` e a chave pública) **não**
é um componente: fica só na imagem, para um componente quebrado nunca
matar o mecanismo de recuperação.

## O comando `atualizar`

No shell do Propria OS, digite `atualizar`. Ele:

1. Lê o repositório de `/opt/propria/dados/.config/atualizar.conf`:
   ```
   repositorio=https://exemplo.com/propria-ota
   ```
   (aceita URL http/https, caminho local ou `file://...`).
2. Baixa `manifesto.json` e `manifesto.json.sig` e **verifica a
   assinatura Ed25519** com a chave pública embutida na imagem
   (`/opt/propria/sistema/chave-publica.pem`, via
   `openssl pkeyutl -verify -rawin`). Assinatura inválida = aborta,
   nada é gravado.
3. Compara a versão de cada componente do manifesto com a instalada
   (disco de dados, senão imagem) e baixa **só os que mudaram**,
   conferindo o `sha256` de cada pacote.
4. Grava os pacotes e o plano em
   `/opt/propria/dados/.sistema/pendentes/` e avisa: *"baixado; será
   aplicado no próximo boot"*.
5. Trata a seção `drivers` do manifesto (abaixo) na hora.

### Formato do manifesto

```json
{
  "versao": 1,
  "componentes": {
    "shell": {"versao": "9.1", "arquivo": "shell-9.1.tar.gz", "sha256": "..."}
  },
  "drivers": [
    {"pacotes": ["linux-firmware-none"], "pci": ["8086:100e"], "usb": []}
  ]
}
```

Cada pacote de componente é um `.tar.gz` com a árvore do componente
(caminhos relativos à raiz) e o `versao.txt` — o mesmo formato dos
componentes da imagem.

Assinar um manifesto (no computador de quem publica, com a chave
privada do projeto, que **nunca** vai para a imagem):

```
openssl pkeyutl -sign -inkey chave-privada.pem -rawin \
  -in manifesto.json -out manifesto.json.sig
```

## Aplicação no boot e rollback

- Havendo `pendentes/pendentes.json`, o aplicador faz backup da versão
  ativa de cada componente para
  `/opt/propria/dados/.sistema/anteriores/<nome>/` (uma geração),
  extrai o pacote novo para `.sistema/componentes/<nome>/`, limpa os
  pendentes e marca `aguardando-boot-ok` com `boots-falhos = 1`.
- O shell Propria, ao subir e responder, marca **boot-ok**: zera
  `boots-falhos` e apaga a marca. Um shell com erro de sintaxe nunca
  roda, logo nunca marca.
- Se um boot chegar com a marca ainda presente, o contador sobe; com
  **2 boots sem boot-ok**, o aplicador faz **rollback**: restaura
  `anteriores/` para os componentes ativos, limpa contador, marca e
  pendentes — e o mesmo boot já sobe com a versão boa, porque o
  sombreamento (02) roda depois do aplicador (01).
- Todo o histórico fica em `/opt/propria/dados/.sistema/ota.log`.

## Drivers e firmware

Na seção `drivers` do manifesto, cada entrada lista pacotes apk e ids
`pci`/`usb` no formato `VVVV:DDDD`. O `atualizar` lê os ids da máquina
(`lspci -nn` e `lsusb`); se algum id casar, instala os pacotes com
`apk add` na hora. É assim que firmware de hardware novo chega sem
nova imagem.

## Expansão automática do disco de dados

No primeiro boot, se a partição `PROPRIA_DADOS` for a última do disco
e houver espaço livre atrás dela, o `03-expandir` estica a partição no
GPT (movendo o GPT de backup para o fim real do disco e atualizando a
entrada híbrida do MBR) e roda `resize2fs`. É idempotente: se a
partição já alcança o fim do disco, nada muda. Qualquer dúvida ou
erro = não mexe e registra no `ota.log`. É o que permite a imagem
combinada continuar com 2 GiB e usar o pendrive/HDD inteiro.

## Arquivos do sistema OTA (no disco de dados)

```
.sistema/
  componentes/<nome>/   componentes ativos (vencem a imagem)
  anteriores/<nome>/    backup da última troca (rollback)
  pendentes/            pacotes baixados aguardando o próximo boot
  ota.log               histórico de aplicações, rollbacks e expansão
  boots-falhos          contador interno do rollback
  aguardando-boot-ok    marca interna do rollback
.config/
  atualizar.conf        repositorio=<url ou caminho>
```
