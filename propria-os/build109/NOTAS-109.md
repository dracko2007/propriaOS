# NOTAS-109 — build109: três checagens de borda pré-9.1.3 (+ adendo do dono)

Rodada sobre cópias das árvores do build108 (build108 **intocado** — hashes
dos tarballs dele conferidos ao final: shell `113db80c…`, servicos
`9a8874a8…`, apps `a6967ade…`, idênticos às NOTAS-108).
**Repo OTA congelado no manifesto v9; nenhuma ISO nesta rodada.**

Componentes tocados (só eles foram copiados para `build109/`):

| componente | build108 | build109 | tarball (build109/pacotes/) | sha256 | tamanho | entradas |
|---|---|---|---|---|---|---|
| shell | 9.5.6 | **9.5.7** | shell-9.5.7.tar.gz | `3d6b5cce2cfa5baa13fcff66bb6094c6d0852613f9d8a6a606beda4e348728b9` | 1.091.193 B | 31 |
| servicos | 9.4.4 | **9.4.5** | servicos-9.4.5.tar.gz | `6c371f4bc21029d6d1f68a1b18fe068c57f47999c5a88f9b495e840460e03391` | 258.907.257 B | 1.120 |

Apps **não** foi tocado (9.3.5 do build108 vale): nenhum defeito caiu em
arquivo dos apps — o `configuracoes.propria` já apaga o `.wifi-conectar.tmp`
logo após a chamada ao rede.sh, e os tmps do instalador são consumidos pelo
`instalar.py` (servicos), onde a correção foi feita.

Diff completo build108 × build109 (árvore inteira, `diff -rq` + listas de
arquivos e de symlinks idênticas): **7 arquivos** —
shell: `rede.sh`, `aplicar-senha.sh`, `propria_os.propria`, `versao.txt`;
servicos: `instalar.py` (instalador), `backup.py`, `versao.txt`.
`expandir.py` **não** mudou (ver adendo 1).

---

## ITEM 1 — Ciclo de vida dos .tmp de senha

### Registro por consumidor (mecanismo de remoção de cada um)

| arquivo tmp | quem escreve / quem consome | mecanismo de remoção (após esta rodada) |
|---|---|---|
| `.senha-novo-usuario.tmp` (em `dados/.sistema`) | shell (`propria_os.propria`, `usuarios adicionar`) → `usuarios.py criar()` | `usuarios.py` já apagava em `finally:` (cobre todos os retornos/exceções) — **já correto**; **+ reforço**: o shell faz `rm -f` logo após a chamada ao `usuarios.py` (cobre o caso "o consumidor nem chegou a rodar") |
| `.wifi-conectar.tmp` (em `dados/.sistema`) | shell `wifi conectar` e apps `configuracoes.propria` → `rede.sh conectar` | o `rede.sh` apaga **imediatamente após a leitura**, antes de qualquer tentativa de conexão (todos os caminhos internos); os **dois** chamadores também fazem `rm -f` após a chamada — **já correto**; **+ trap** no ramo `conectar` do rede.sh (ver adendo 3) |
| `instalador-senha.tmp` / `instalador-wifi.tmp` (em RAM, `/opt/propria`) | `instalador.propria` → `instalar.py` | cada um era apagado logo após a sua leitura, **mas** uma exceção na leitura de um deixava o outro (e o plano) para trás — **DEFEITO REAL, corrigido**: as leituras no `main()` foram reestruturadas em `try/finally` que apaga `arq_senha`, `arq_wifi` **e** o plano (`sys.argv[1]`) em todos os caminhos |
| `instalador-wifi-teste.tmp` | `instalador.propria` → `rede.sh conectar` | consumido pelo rede.sh (apaga após a leitura) — **já correto** |
| `usuarios.shadow.tmp` (em `dados/.config`, contém os HASHES de todos os usuários) | `aplicar-senha.sh` (shell) | a cadeia `{…} > tmp && chmod 600 && mv` só removia no caminho feliz — **DEFEITO REAL, corrigido**: `trap` de saída (ver adendo 3) |
| `/tmp/rede-wpa.conf` | `rede.sh` | **não é tmp de trânsito**: nasce 0600, só em RAM, reescrito a cada conexão e necessário enquanto o wpa_supplicant roda — registrado, sem mudança |
| demais tmps encontrados (sem segredo) | `publicar.py` (`.canon.tmp`/`.lista.tmp`/`.pub.tmp` — dados públicos/canonizados, rename atômico), `backup.py` (`ESTADO.tmp` — estado, renomeado), download do modelo da IA (`.tmp`) | registrados como não-secretos; sem mudança |

Resíduo honesto: se o processo chamador for morto com SIGKILL exatamente na
janela de sub-segundo entre a criação do `.wifi-conectar.tmp` e a leitura
pelo rede.sh, o arquivo pode restar — mas ele vive em `dados/.sistema`,
que o `backup.py` **não** copia (ver segunda camada abaixo), e nasce 0600.

### Segunda camada — alcance do backup.py

- ORIGENS do backup = `[".config", "midia", "arquivos"]` (cópia por atacado
  via `copytree`); `.sistema` **não** é copiado — logo, mesmo um
  `.wifi-conectar.tmp`/`.senha-novo-usuario.tmp` esquecido **jamais**
  entraria no backup.
- **Mas** `.config` **é** copiada, e um `usuarios.shadow.tmp` esquecido
  entraria — **corrigido**: novo ignore `ignorar_tmp_config` aplicado
  **só** à origem `.config` (nomes terminados em `.tmp` são pulados);
  `midia`/`arquivos` seguem sem filtro, porque `*.tmp` lá pode ser arquivo
  legítimo do usuário.

### Provas (bancada `provas/item1.sh`, código real das árvores)

- (a) `usuarios.py`: tmp apagado no retorno por nome inválido (antes da
  leitura) e no retorno por senha inválida (depois da leitura) — OK.
- (b) **diferencial** `instalar.py` com exceção na leitura da senha
  (arquivo_senha = um diretório): build108 → `wifi.tmp` **e** plano
  **ficaram**; build109 → **ambos apagados**. Caminho de validação
  (confirmação errada): tmps apagados nas duas versões.
- (c) **diferencial** `aplicar-senha.sh` com `mv` stubado falhando:
  build108 → `usuarios.shadow.tmp` **ficou** esquecido em `.config`;
  build109 → **não ficou** (trap). Caminho feliz do 109: shadow gravado
  com a linha do `nas`, nenhum tmp restante.
- (d) `backup.py` ciclo real (blkid/mount/umount stubados): backup criado;
  `rede.conf` ✓ e `usuarios.shadow` ✓ copiados;
  `usuarios.shadow.tmp` ✗ **excluído**; `midia/rascunho.tmp` ✓ copiado
  (exclusão escopada a `.config`); `backup-info.txt` ✓.

Vereditos: `provas/vereditos-item1.txt`.

---

## ITEM 2 — Rede aberta e validação no PBKDF2 (rede.sh, shell)

### Estado encontrado

- (a) **Rede aberta já estava correta** no build108: senha vazia desvia do
  PBKDF2 e o bloco sai com `key_mgmt=NONE`, sem nenhum `psk=` — provado,
  não só lido (caso A nas duas versões).
- (b) **Validação de comprimento NÃO existia — DEFEITO REAL**: qualquer
  senha não-vazia gerava um PSK formalmente válido que jamais associaria
  (falha calada na associação). Diferencial abaixo mostra o build108
  "conectando" com senha de 5 caracteres e com 64 caracteres.

### O que mudou (protocolo de 3 linhas do bloco Python do `conectar_wifi`)

Os valores chegam via ambiente (`os.environb`, nunca argv — herança do
build108/H), portanto `len(senha)` **é** a contagem em bytes UTF-8. O bloco
emite: linha 1 = ssid em hex; linha 2 = MODO ∈ {"", `PBKDF2`, `BRUTO`,
`INVALIDA`}; linha 3 = psk em hex.

- senha vazia → MODO "" → bloco com `key_mgmt=NONE`, sem `psk=`;
- **64 bytes todos hex → MODO `BRUTO`: gravado verbatim como `psk=<hex>`,
  SEM PBKDF2** (decisão do dono — ver "Decisões registradas");
- < 8 bytes ou > 63 bytes → MODO `INVALIDA`: o shell aborta **antes** de
  escrever o conf, com o erro explícito
  `senha fora do padrao WPA2 (use de 8 a 63 caracteres, ou a chave crua de 64 hex)`,
  e o udhcpc nem é chamado;
- 8–63 bytes → MODO `PBKDF2` (PBKDF2-HMAC-SHA1 sobre os bytes UTF-8).

### Provas (bancada `provas/rede109.sh` — rede.sh real no chroot Alpine com
stubs; 34 verificações OK, nenhuma falha; vereditos em
`provas/vereditos-rede-build109.txt`)

| caso | entrada | resultado (build109) |
|---|---|---|
| A | senha "" (rede aberta) | WIFIOK; conf com `key_mgmt=NONE`; **nenhum** `psk=` |
| B | "curta" (5) | erro explícito; **nenhum conf gerado**; udhcpc não chamado |
| C | 64 hex (`0123456789abcdef`×4) | WIFIOK; `psk=` = a chave crua verbatim; ≠ PBKDF2 da string |
| C2 | 64× "g" (não-hex) | erro explícito; nenhum conf |
| D | 63× "b" | WIFIOK; `psk=` = PBKDF2 de referência (host) |
| E | "12345678" (8, mínimo) | WIFIOK; `psk=` = PBKDF2 de referência |
| F | ssid vazio | `WIFIERR: rede nao escolhida` |
| G | 55 caracteres acentuados = **75 bytes** | erro explícito (prova que a validação é em **bytes**: por caracteres passaria) |
| H | "senhão123" (9 carac., 10 bytes) | WIFIOK; PBKDF2 sobre os bytes UTF-8 confere com a referência |

Em **todos** os casos o arquivo de entrada (`.wifi-conectar.tmp`) foi
apagado após o consumo (evidência do item 1).

**Diferencial contra o build108** (`provas/vereditos-rede-build108-dif.txt`):
B, C, C2 e G **falham** no build108 exatamente como o defeito prevê
(conecta com senha curta; PBKDF2 sobre a string de 64; conecta com 75
bytes); A, D, E, F, H passam nas duas — a mudança é cirúrgica.

---

## ITEM 3 — Descritores da fase 2 do udhcpc (rede.sh, shell)

### Estado encontrado

A linha da fase 2 era `udhcpc -i "$IFACE" -b -p "$PIDF" >/dev/null 2>&1` —
stdout/stderr redirecionados, **stdin NÃO**. Como os chamadores
(`propria_os.propria`, `configuracoes.propria`) executam o rede.sh pelo
`executar_cmd` do motor C — que lê o pipe do stdout até EOF — um descritor
herdado aberto pelo residente é exatamente o padrão que segura o EOF.

### O que mudou

Fase 2 agora lança com os **três** redirecionamentos:
`udhcpc -i "$IFACE" -b -p "$PIDF" </dev/null >/dev/null 2>&1`
(+ comentário explicativo no código). A fase 1 permanece
`timeout 45 udhcpc -n -q -t 6 -T 3 -p …` (forma em duas fases do build108/G).

### Prova (`provas/fds109.py` — leitor estilo popen: `subprocess`
stdout=PIPE lendo até EOF, rede.sh real no chroot, stub da fase 2
residente sem escrever nada)

- EOF recebido em **~1,1–1,2 s** com a fase 2 **viva**;
- fd 0/1/2 do residente → todos `/dev/null`;
- `timeout` invocado **exatamente 1 vez** (só a fase 1); o residente
  **não** foi morto pelo timeout da fase 1 e seguiu rodando após o EOF;
- saída lida pelo pipe: `WIFIOK:192.168.99.10`.

Vereditos: `provas/vereditos-fds.txt`. (Nota de bancada: a primeira versão
do stub fazia `exec sleep` em primeiro plano e travava a bancada — o stub
foi corrigido para destacar como o `udhcpc -b` real, herdando os fds sem
alterá-los, de modo que a medição é dos redirecionamentos do rede.sh.)

---

## ADENDO 1 — Teto do loop em TODO boot (expandir.py, servicos)

**Veredito: a ordem atual JÁ garante — nenhuma mudança de código.**

Leitura do fluxo de `expandir()`: o build107 trocou o retorno de
idempotência pela flag `ja_no_tamanho`, que pula **apenas** a escrita da
GPT. O fluxo segue sempre para o bloco de aviso ao kernel, onde o ramo
loop chama **incondicionalmente**
`aplicar_sizelimit_loop(fd, tamanho_fs * 512)` (LOOP_SET_STATUS64 com
`lo_sizelimit` = extensão alvo da partição; com a partição já expandida,
`alvo_ultimo = ultimo`, ou seja, o teto é reaplicado com a extensão atual)
+ LOOP_SET_CAPACITY, e depois o `resize2fs` com tamanho explícito em
setores. Os únicos `return` anteriores são de **inaplicabilidade** (dados
não montados, partição não localizada, disco sem GPT, geometria
inesperada, entrada GPT vazia, PROPRIA_DADOS não é a última partição) —
nenhum é retorno de idempotência.

**Prova dinâmica** (`provas/expandir109.py` — importa o expandir.py real
com `ota_comum`/`achar_particao`/`tamanho_disco` stubados, ioctls e
`resize2fs` gravadores, disco = arquivo com GPT montada à mão;
vereditos em `provas/vereditos-expandir.txt`):

- Cenário A (partição **já expandida**): GPT **byte-idêntica** (nenhuma
  escrita) **e** LOOP_SET_STATUS64 executado 1× com
  sizelimit = 101.334.528 B (extensão exata da partição), GET antes do
  SET, SET_CAPACITY chamado, SET_STATUS64 **antes** do resize2fs, e
  resize2fs com `197919s` explícito.
- Cenário B (ainda não expandida): GPT reescrita (entrada esticada até o
  setor 199966, cabeçalho de backup íntegro no fim do disco) + os mesmos
  ioctls e o mesmo resize explícito.

## ADENDO 2 — Validação em bytes + PSK bruto

Tratado no item 2 acima: validação sobre os bytes UTF-8 (caso G: 55
caracteres / 75 bytes recusado; caso H: PBKDF2 sobre os bytes confere) e
PSK bruto de 64 hex aceito verbatim (caso C), com 64 não-hex recusado
(caso C2).

## ADENDO 3 — Remoção garantida sob interrupção (trap / try-finally)

Mecanismos por consumidor (complementa a tabela do item 1):

- `aplicar-senha.sh` (shell): `trap 'rm -f "$DADOS/.config/usuarios.shadow.tmp"' EXIT`
  + `trap 'exit 1' INT TERM` — o sinal desvia para a saída, que dispara o
  EXIT; juntos equivalem a um `rm -f` em EXIT INT TERM, sem retomar a
  execução após o sinal. Após o `mv` o caminho não existe e o `rm -f` é
  inócuo.
- `rede.sh` ramo `conectar`: `trap 'rm -f "$ARQ"' EXIT` +
  `trap 'exit 1' INT TERM`, instalados **antes** do teste de existência do
  arquivo — cobrem a interrupção entre o início e a leitura (depois da
  leitura o arquivo já não existe e o trap é inócuo).
- Python: `usuarios.py` já tinha `finally:`; `instalar.py` ganhou
  `try/finally` nesta rodada (item 1b).
- Segunda camada: exclusão de `*.tmp` na cópia de `.config` do
  `backup.py` (item 1d).

**Provas** (`provas/traps109.sh`; vereditos em `provas/vereditos-traps.txt`):

- (1) TERM com `usuarios.shadow.tmp` aberto (janela forçada com `chmod`
  stubado dormindo): build108 → tmp **ficou**; build109 → tmp **apagado**.
- (2) TERM na janela trap→leitura do `rede.sh conectar`, numa cópia
  **instrumentada** (sleep de 5 s injetado — só na cópia de teste,
  identificada no próprio harness): build108 → arquivo de conexão
  **ficou**; build109 → **apagado**.
- (3) Evidência de leitura: as linhas de `trap` nos arquivos entregues
  estão registradas no fim do arquivo de vereditos.

## Regressões após todos os ajustes

- `rede109.sh` (A–H): 34 OK, 0 falhas (build109); diferencial 108 acima.
- `fds109.py` (item 3): EOF ~1,2 s, residente vivo, fds em /dev/null.
- `item1.sh` (a–d): tudo OK, com os diferenciais 108×109 esperados.
- `sh -n` em rede.sh e aplicar-senha.sh: OK. `py_compile` em instalar.py
  e backup.py: OK. Smoke A/B do `propria_os.propria` no motor C real
  (108 × 109): comportamento idêntico (o erro "módulo não encontrado" na
  linha 12 é propriedade da árvore de componente isolada — `modulos/`
  mora em outra parte da imagem; o parse não foi afetado pela edição).
- Árvores build109 **sem** `__pycache__`/`.pyc` (a contaminação da
  primeira embalagem foi removida; servicos voltou a 1.120 entradas).

## Decisões registradas

1. **PSK bruto de 64 caracteres hex é ACEITO** e gravado direto como
   `psk=<hex>`, sem PBKDF2 — semântica nativa do wpa_supplicant
   (decisão do dono, 2026-12-02). Qualquer outra senha fora de
   **8–63 bytes** → erro explícito, sem escrever conf.
2. A validação WPA2 é em **bytes UTF-8**, não em caracteres.
3. `auditoria` como chave-geral do acesso remoto (build108) e demais
   decisões anteriores permanecem como registradas nas NOTAS-107/108.

## Linha final do conjunto da 9.1.3

| componente | versão | origem |
|---|---|---|
| motor | **9.6** | build106 |
| desktop | **9.4.0** | build106 |
| shell | **9.5.7** | build109 |
| servicos | **9.4.5** | build109 |
| apps | **9.3.5** | build108 |

Bancada completa em `build109/provas/` (`dentro.sh`, `rede109.sh`,
`fds109.py`, `item1.sh`, `traps109.sh`, `expandir109.py`, `stubs/`,
`stubs-fds/`, `vereditos-*.txt`). Provas que só fecham no aceite em guest
da 9.1.3 (herdadas das NOTAS-108): smoke do BLKPG em device real e
`nft -c` da lista branca — inalteradas por esta rodada.
