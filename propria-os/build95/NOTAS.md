# Propria OS — Etapa 6: Serviços de proteção (build95)

Data: 2026-11-29/30. Base: OS 9.1 (Etapa 4) + OTA cumulativo.
Tudo via OTA (componentes), nenhuma imagem nova. Motor NÃO tocado
(9.4). Trabalho em `~/workspace/propria-os/build95/`.

## Versões publicadas (repo build95/repo, cumulativo)

| componente | versão | mudança |
|---|---|---|
| motor | 9.4 | inalterado (pacote da Etapa 5) |
| shell | 9.2.0 → **9.2.1** | ajuda nova; `backup` status / `backup agora`; `discos` com SMART por disco; `eventos`; `atualizar historico`; corrente de manifestos no `atualizar`; vigilância no fim da checagem; helpers `sistema/evento.py`, `sistema/saude.py`, `sistema/seguranca.py`; `aplicar-senha.sh` registra o evento `senha-definida` |
| servicos | **9.1.0** | `sistema/backup.py` + starter `95-backup.start` (laço de 1h) + `96-eventos.start` (espelha ota.log p/ a corrente) |
| apps | 9.3 → **9.3.1** | novo `apps/saude.propria` |
| desktop | **9.2.2** | menu Iniciar ganha o item **Saúde** (ícone `saude.png` novo); resto idêntico ao 9.2.1 |

Manifesto: o campo `"versao"` passou a ser a **sequência de
publicação** (2, depois 3) e ganhou `"anterior"` = sha256 do
manifesto anterior publicado. A v2 (shell 9.2.0/apps 9.3) foi
aplicada no primeiro aceite; a **v3** (correção do formato GiB do
Saúde: shell 9.2.1/apps 9.3.1) encadeia na v2
(`anterior` = sha256 do manifesto v2; e o da v2 = sha256 do
manifesto da Etapa 5, build94). Repo final = manifesto v3 assinado.

## (A) Backup automático com rotação

- `backup.py` (servicos): destino = disco com rótulo
  **PROPRIA_BACKUP** via `blkid`, montado sob demanda em
  `/mnt/backup` (ponto próprio) e **desmontado ao fim do ciclo** se
  foi o ciclo que montou. Copia `.config`, `midia`, `arquivos`
  (os que existirem) com `copytree`/`copy2` (≈ `cp -a`) para
  `backup-<AAAA-MM-DD-HHMM>/` (sufixo `-2`, `-3` em repetição no
  mesmo minuto) com `backup-info.txt` (data, origem, tamanhos).
- **Rotação**: mantém as **últimas 4** pastas `backup-*`; apaga as
  antigas **só depois** de a cópia nova concluir.
- **Agendamento**: sem crond dedicado na imagem para isto — um
  starter `local.d` lança um **laço em background** que roda o
  ciclo na subida e a cada **1h**; o ciclo só copia se venceu o
  prazo. Config em `dados/.config/backup.conf`
  (`intervalo_dias=7`, `ativado=sim`; criada com defaults se não
  existir). Estado legível em `dados/.sistema/backup-estado.txt`
  (`ultima/destino/proxima/resultado`), log em
  `dados/.sistema/backup.log`. Sem disco: `resultado=sem-disco`,
  `proxima` = próximo vencimento, sem erro fatal.
- **Shell**: `backup` = status (lê o estado); `backup agora` =
  ciclo manual forçado; sem disco PROPRIA_BACKUP, degrada para o
  tar antigo de `.config` em `dados/` (documentado no ajuda).
- Truque do aceite: 5× `backup agora` seguidos (o forçado ignora o
  vencimento) → rotação deixa exatamente 4 pastas.

## (B) Saúde do NAS

- `sistema/saude.py` (shell): discos inteiros de `/proc/partitions`
  (sd/vd/nvme/mmc), para cada um roda `smartctl -H -A -i` uma vez e
  extrai modelo, saúde (PASSED/FAILED) e temperatura
  (Temperature_Celsius / Current Drive Temperature / Temperature
  NVMe). Sem resposta: `SMART indisponivel` — nunca inventa.
  Também emite o espaço do disco de dados (já formatado em GiB
  pelo Python) e o estado da corrente de eventos.
- `discos` (shell): mantém a listagem antiga + seção "Saude dos
  discos" com **uma linha de SMART por disco** (modo `texto`).
- App `apps/saude.propria` (apps) + item **Saúde** no menu
  (desktop): uma linha por disco, linha de dados, linha da
  corrente de eventos, `ALERTA: disco X nao passou no SMART` em
  destaque (texto) quando FAILED, botão **Atualizar** remonta a
  janela relendo tudo.
- No QEMU deste ambiente o smartctl respondeu de verdade:
  `sda/sdb: SMART PASSED, 31C (QEMU HARDDISK)` — visto no
  screenshot lido `saude-app.png`.

## (C) Vigilância de segurança (SÓ AVISA)

- `sistema/seguranca.py` (shell), chamado no fim de TODA checagem
  do `atualizar` (com ou sem componentes novos). Fonte real:
  **secdb do Alpine v3.21** (`main.json` + `community.json` de
  `https://secdb.alpinelinux.org/v3.21/`), formato conferido ao
  vivo: `{"packages":[{"pkg":{"name":N,"secfixes":
  {"<versão-corrigida>":["CVE-...", ...]}}}]}`.
- Instalados lidos de `/lib/apk/db/installed` (P:/V:). Comparação
  de versões com **`apk version -t`** (regra oficial; fallback
  interno só fora do guest). Instalado < corrigida ⇒ aviso com
  nome, instalada, corrigida e CVEs da maior correção pendente.
- **Cache**: última cópia boa em `dados/.sistema/secdb/` +
  `secdb-data.txt`. Cópia com **< 24h** é usada direto (é o que
  torna o aceite reproduzível com fixture semeado); velha/ausente
  ⇒ baixa do oficial; rede falhou ⇒ usa o cache e diz
  (`SECDB-FONTE cache-fallback <data>`).
- **Nenhum caminho instala nada**: o script só lê e imprime; o
  shell só mostra. Não existe rotina automática separada na
  imagem — a vigilância vive dentro do `atualizar`, que só roda
  por ordem do usuário (desenho da Etapa 1 mantido).
- Aceite com fixture: secdb-fixture marcando `busybox` corrigido
  em `99.0-r0` (CVE-2099-0001/0002) ⇒ aviso listado; fixture vazio
  ⇒ "nenhum aviso de seguranca", sem falso positivo.

## (D) Correntes de hash (sha256 de verdade)

### D1 — Manifesto encadeado
- Manifesto ganha `"anterior"` (sha256 hex do manifesto anterior
  publicado; o v2 ancora no manifesto da Etapa 5/build94).
- No `atualizar` (shell), após a assinatura Ed25519 e **antes de
  baixar/aplicar qualquer coisa**: confere os guardados em
  `dados/.sistema/manifestos/` — cada `<versao>.json` tem de
  conferir com o `indice.txt` (nome=sha256, gravado na aceitação)
  e encadear no anterior guardado; o `"anterior"` do manifesto
  novo tem de ser o sha256 do último guardado. Falhou ⇒
  **"ERRO: historico de atualizacoes NAO confere - nada foi
  aplicado"** e nada é gravado/aplicado.
- **Âncora**: disco sem manifestos guardados ⇒ o primeiro
  manifesto assinado vira o início da corrente local (mensagem
  "este manifesto ancora o historico local") e o encadeamento é
  exigido a partir dele. Re-rodar com o mesmo manifesto é
  idempotente (sha igual ao último guardado ⇒ aceito, sem
  duplicar).
- `atualizar historico`: lista os manifestos guardados (versão +
  componentes) e o veredito "corrente integra (OK)" ou o ponto da
  quebra.

### D2 — Eventos encadeados
- `dados/.sistema/eventos.log`: `seq|instante|evento|hash_anterior|hash_linha`,
  `hash_linha = sha256("seq|instante|evento|hash_anterior")`,
  genesis = 64 zeros. Gravador único `sistema/evento.py`
  (Python + hashlib, com trava por diretório).
- Quem grava: `atualizar` (atualizacao-baixada), o starter
  `96-eventos` espelhando o `ota.log` (atualizacao-aplicada e
  rollback, com offset — o aplicador é núcleo da imagem e não é
  componente, por isso o espelho), `aplicar-senha.sh`
  (senha-definida — **só o evento, nunca a senha**) e o ciclo de
  backup (backup-ok/erro/sem-disco).
- Verificação: comando `eventos` no shell (e `evento.py
  verificar`) recalcula tudo e diz "corrente integra (N eventos)"
  ou **aponta a seq/linha exata** da quebra. O app Saúde mostra o
  mesmo estado numa linha.

## DEFEITO REAL achado por inspeção visual (e corrigido neste ciclo)

O screenshot do primeiro aceite (`saude-app.png`, manifesto v2)
mostrava a linha de espaço do app Saúde QUEBRADA:

```
Disco de dados: livre 1.201274872.2.012748718 GiB | usado 0.002433776855.0.0243377685
```

Causa: a função `gib()` do `saude.propria` montava o número com
aritmética sobre o valor devolvido por `numero()` — a divisão e o
resto saíam como floats e o `texto()` colava as duas representações
("1.201274872" + "." + "2.012748718"). Os drivers NÃO pegaram: eles
conferiam presença de linhas, não a forma do número — quem pegou
foi a leitura humana do screenshot.

Correção (publicada no manifesto **v3**, shell 9.2.1 + apps
9.3.1): a formatação saiu do Propria e foi para a origem dos dados
— `saude.py` emite a linha já formatada pelo Python
(`livre=%.1f GiB`) e o app só exibe a string. Auditoria do mesmo
defeito nos outros lugares: `grep` por `1073741824/GiB` em todos
os componentes só encontra o `saude.py`; o `discos` (modo texto)
não emite GiB, o status do `backup` não formata tamanhos e o
`backup-info.txt` usa bytes inteiros — nenhum outro uso existia.

Reprova: screenshot NOVO lido, `saude-app-corrigido.png`:
**"Disco de dados: livre 1.2 GiB | usado 0.0 GiB | total 1.3 GiB"**
(número único, 1 casa), com SMART PASSED/31C nos dois discos e
"Eventos: corrente integra (9 eventos)" intactos.

## Aceite QEMU (9.1 pristine + disco PROPRIA_BACKUP de 512MB)

Drivers: `testar_ota95.py` (ciclo principal, repo v2, **43/51** —
as falhas foram 3 artefatos de timing de captura do driver, 1 bug
do próprio teste de adulteração, o espelho de eventos e o login do
painel via hostfwd), `testar_fix95.py` (OTA v3 + diagnósticos
diretos) e `testar_saude_png95.py` (screenshot corrigido + painel
pelo guest). Logs em `logs/`.

Resultados objetivos:

- OTA v2: 5 componentes baixados/aplicados (motor 9.4, apps 9.3,
  desktop 9.2.2, servicos 9.1.0, shell 9.2.0); OTA v3 encadeou no
  v2 ("encadeamento conferido") e `atualizar historico` mostrou
  **2 manifestos, corrente integra**.
- Backup: 5× `backup agora` → **exatamente 4 pastas** no disco
  PROPRIA_BACKUP, a mais nova com `.config`+`midia`+`arquivos`+
  `backup-info.txt`; `backup` (status) com ultima/destino/proxima
  e `resultado=ok`.
- Saúde: `saude.py` no guest → `sda/sdb SMART PASSED 31C (QEMU
  HARDDISK)`; `discos` com a seção de saúde; app em screenshot.
- Vigilância: `seguranca.py` direto e via shell `atualizar` →
  **AVISO busybox + CVE-2099-0001** com fixture vulnerável; fixture
  vazio → "nenhum aviso de seguranca" (sem falso positivo); fonte
  declarada "cache".
- Correntes: `eventos` íntegro (6→9 eventos: senha-definida,
  backup-ok ×5, atualizacao-baixada, atualizacao-aplicada via
  espelho do 96-eventos, verificada no boot seguinte); adulterar a
  linha 2 → `QUEBRADA seq=2` apontada pelo verificar e pelo shell;
  adulterar `manifestos/2.json` → `atualizar` aborta com
  "historico de atualizacoes NAO confere" e nada aplica (restaurado
  depois; histórico íntegro de novo).
- Regressões: shell (versao/ajuda/discos), componentes sombreados,
  painel — o login via **hostfwd falhou nos drivers tardios**, mas
  o login **pelo próprio guest** (127.0.0.1:8082) devolveu JWT nas
  duas verificações: o serviço está são; o hostfwd deste ambiente
  é o gargalo (na Etapa 5 o mesmo sintoma foi timing).

## Limitações honestas

- SMART no QEMU: respondeu PASSED/31C para os discos virtio/sata
  emulados; em hardware real vale o que o smartctl do disco der
  (USB bridges podem devolver "indisponivel").
- Vigilância ao vivo depende de rede para secdb fresco; sem rede
  usa cache (avisando). O aceite usa fixture semeado no cache —
  o caminho de download foi exercitado no host (secdb real baixado
  e processado).
- O laço do backup verifica de hora em hora: um vencimento pode
  atrasar até ~1h além do prazo configurado.
- `eventos`/`historico` dependem dos arquivos em
  `dados/.sistema/`; apagar o `indice.txt` enfraquece a D1 para a
  conferência de elos apenas (o índice é recriado na próxima
  aceitação — apagar índice + manifesto juntos é apagar o
  histórico, o que a corrente detecta como histórico vazio/âncora,
  não como adulteração).
