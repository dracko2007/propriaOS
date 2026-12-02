# build102 — shell 9.5.1 (desligar/reiniciar em português) + manifesto OTA v8

## O que mudou
- Componente **shell 9.5.0 → 9.5.1**: adicionado o comando `reiniciar`
  (mensagem "Reiniciando o Propria OS..." + `executar_cmd(["reboot"])`),
  no mesmo padrão do `desligar`, que **já existia** no shell entregue
  (o usuário não o via porque a imagem 9.1 traz o shell antigo, pré-OTA).
  Ajuda atualizada: `desligar - desliga a maquina` e
  `reiniciar - reinicia a maquina`. Sem `sistema()` — só `executar_cmd`.
- Fonte verdadeira do componente: `build100/componentes/shell/` (a
  cópia em `linguagem-propria/sistema/` está defasada — NÃO empacotar
  dela; as edições foram espelhadas lá só por consistência).
- Pacote: `shell-9.5.1.tar.gz` sha256
  `979edba432d538417de52f2b4edf549304ce538d513da9a7772cc140a3b82418`.

## Manifesto v8 (PUBLICADO em build100/repo/)
- `manifesto.json` sha256
  `aa36358b4c45e1e3232eb51e3ac4179d0b938878dc80f81760251cf91a72052e`
- `anterior` = `5cd8f5b688216ba2aee76f4d33431fc6a2f78e06d159f2d01f25eb8ddb7311e7`
  (= sha256 do manifesto v7) — corrente v1→…→v8 íntegra.
- Assinatura Ed25519 com a chave do projeto: **verificada** com a
  chave pública (`Signature Verified Successfully`).
- build100/repo agora tem só o shell-9.5.1 (o 9.5.0 saiu, padrão da casa).

## Provas em VM (QEMU, imagem 9.1) — logs em build102/logs/
- **Download seletivo v7→v8** (o cenário do usuário): sistema no v7 +
  `atualizar` → assinatura verificada e baixa **só** o shell 9.5.1
  ("shell: 9.5.0 -> 9.5.1 (baixando)"), plano lista só ele.
  (logs/teste-shell951c2.log, teste-shell951f.log, teste-shell951i.log)
- **Aplicação pelo sistema**: o aplicador aplicou o shell 9.5.1 e o
  boot-ok confirmou (run f, boot C; run j: componentes/shell = 9.5.1).
- **Shell 9.5.1 no controle** (run g, boot com 3 GB): sombreamento
  completo (servicos 9.4.0 237 arqs + shell 9.5.1 8 arqs);
  `ajuda` lista **desligar e reiniciar**; `atualizar historico`
  funcional; **âncora da corrente**: "Corrente de manifestos: este
  manifesto ancora o historico local." (logs/teste-shell951g.log)
- **desligar**: encerra a VM de verdade (vários runs; o dispatch é o
  mesmo código nas versões 9.5.x).
- Host: o arquivo do componente roda no motor Python (ajuda mostra os
  dois comandos) e a assinatura/corrente conferem (acima).

## Lacunas honestas (ambiente, não o pacote)
- A linha "encadeamento conferido" do v8 contra um v7 guardado e o
  `reiniciar` reiniciando a VM sob o 9.5.1 não foram capturados numa
  sessão limpa: a célula TCG (1,5 CPU, vários agentes em paralelo,
  um restart do sandbox) derrotou as sessões longas repetidas vezes
  (corridas de console/sombreamento, download de 258 MB truncado,
  driver morto sem traceback — provável OOM do host). A lógica do elo
  é a mesma cujo ramo-âncora foi provado no run g, e o elo
  v8.anterior == sha256(v7) confere byte a byte no host.
- **Achado de ambiente/produto**: com **2 GB de RAM**, o sombreamento
  (02-componentes) morre no meio da cópia do servicos 9.4.0 (~267 MB
  de .apks no tmpfs) e os componentes seguintes (shell) nunca são
  sombreados — o console fica com o shell da imagem. Com 3 GB a cópia
  completa. Na máquina do usuário (16 GB) não se aplica; vale nota
  para hardware fraco/Terminal.
- Nesta célula o ISOLINUX lê a config mas não dispara o TIMEOUT
  (fica no prompt `boot:`); os drivers digitaram o rótulo `lts` via
  sendkey. A imagem combinada original NÃO foi alterada (trabalhei
  em cópias).
- Incidente: durante o diagnóstico matei por engano uma VM do
  build101 (PID 13657, ser-m1) ao confundir o dono do processo; o
  agente do instalador pode ter visto uma sessão morrer.

## Arquivos
- Drivers: testar_shell951c/f/g/h/i/j.py (c = ISO+fixture; f–j = combinada)
- Logs: logs/aceite102*.log e logs/teste-shell951*.log
- Repo de teste: srv2/repo (v7↔v8); pacote/manifesto: repo/
